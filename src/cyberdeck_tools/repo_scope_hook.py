"""Blackwall Repo-scope hook (M7 slice 1; specs/blackwall.md Runtime design; ADR-0011 Q28).

A Claude Code `PreToolUse` command hook, registered with matcher `mcp__.*` and
`onFailure: "block"`. It reads the hook event JSON on stdin and:

- allows a call by exiting 0 with no output, so the call continues to the
  session's permission rules (a silent hook never approves anything);
- denies a call by exiting 2 with the reason on stderr.

It fails closed: a missing or invalid org config, a tool outside the GitHub
server, an unrecognised argument shape, broadening search syntax, malformed
input or any internal error is a denial. The org comes only from local,
untracked config (Q28c); nothing here names a real org.

Config file (M7 slice 5a, owner 2026-12-07): `~/.config/cyberdeck/blackwall.toml`
unless `CYBERDECK_BLACKWALL_CONFIG` names one of exactly two files in that folder,
`blackwall.toml` or `blackwall-eval.toml` (the synthetic evaluation org). Any other
value, including a path, denies every call: a scope repository's settings must not
be able to point the hook at an org of its choosing.

Repository list (Blackwall 0.2, V5, V6; ADR-0011 amendment): when the launcher sets
`CYBERDECK_BLACKWALL_REPOS` (comma-separated names, from `--repo`), owner-shape calls must
name a listed `repo`, a call naming the org with no `repo` is denied, and searches may scope
only with `repo:<org>/<listed name>` (a bare `org:` is denied). An invalid list denies every
call. Without the variable, access is the whole org as in v0.1.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any, TextIO

CONFIG_DIR = Path.home() / ".config" / "cyberdeck"
CONFIG_NAME = "blackwall.toml"
EVAL_CONFIG_NAME = "blackwall-eval.toml"
CONFIG_ENV = "CYBERDECK_BLACKWALL_CONFIG"
CONFIG_KEY = "github_org"
REPOS_ENV = "CYBERDECK_BLACKWALL_REPOS"
MAX_REPOS = 50
TOOL_PREFIX = "mcp__github__"
EXIT_ALLOW = 0
EXIT_DENY = 2
MAX_STDIN = 1_000_000  # bytes of hook event JSON read; larger input is denied

# GitHub login: alphanumerics and single inner hyphens, 1-39 characters.
_LOGIN_RE = re.compile(r"[A-Za-z0-9](?:-?[A-Za-z0-9])*")
_REPO_NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,100}")
# Search qualifiers that select an owner or repository. Each must name the org.
_SCOPE_QUALIFIERS = frozenset({"org", "user", "owner", "repo"})
# Boolean operators could union results from outside the org. Denied case-insensitively.
_BOOLEAN_OPERATORS = frozenset({"or", "and", "not"})
# Parameters that name an account or location other than owner/repo: unknown shape.
_FOREIGN_SCOPE_KEYS = frozenset(
    {"org", "organization", "user", "username", "login", "enterprise", "url", "repository_name"}
)
# Governance tools (github-mcp-server v2.3.0) take `level`; only repository level is
# scoped by owner/repo. Organization or enterprise level is an unknown shape here.
_ALLOWED_LEVELS = frozenset({"repository"})
_QUALIFIER_RE = re.compile(r"(-?)([A-Za-z_]+):([^\"]*)")
# Scope-qualifier text anywhere outside quotes, e.g. `+org:x` or `"a"org:x`.
_SCOPE_TEXT_RE = re.compile(r"(?i)(?:org|user|owner|repo):")
_QUOTED_RE = re.compile(r'"[^"]*"')


class Deny(Exception):
    """A denial with a reason safe to show the model (never echoes input values)."""


def valid_login(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 39 and _LOGIN_RE.fullmatch(value) is not None


def valid_repo_name(value: Any) -> bool:
    return isinstance(value, str) and _REPO_NAME_RE.fullmatch(value) is not None and value not in {".", ".."}


def load_repos(environ: Mapping[str, str]) -> frozenset[str] | None:
    """The listed repositories (lower-case), or None when access is the whole org."""
    raw = environ.get(REPOS_ENV)
    if raw is None:
        return None
    names = [name.strip() for name in raw.split(",")]
    if not names or len(names) > MAX_REPOS or not all(valid_repo_name(n) for n in names):
        raise Deny(f"repository list invalid: {REPOS_ENV} must be 1-{MAX_REPOS} comma-separated repository names")
    return frozenset(n.lower() for n in names)


def config_path(environ: Mapping[str, str]) -> Path:
    """The org config file this hook reads. Raises Deny for any override but the two names."""
    name = environ.get(CONFIG_ENV)
    if name is None:
        return CONFIG_DIR / CONFIG_NAME
    if name not in (CONFIG_NAME, EVAL_CONFIG_NAME):
        raise Deny(f"org not configured: {CONFIG_ENV} must be {CONFIG_NAME} or {EVAL_CONFIG_NAME}")
    return CONFIG_DIR / name


def load_org(path: Path) -> str:
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except FileNotFoundError:
        raise Deny(f"org not configured: {path} does not exist") from None
    except (OSError, tomllib.TOMLDecodeError):
        raise Deny(f"org not configured: {path} is unreadable or not valid TOML") from None
    org = data.get(CONFIG_KEY)
    if not valid_login(org):
        raise Deny(f"org not configured: `{CONFIG_KEY}` in {path} is missing or not a valid GitHub login")
    return org


def _same_login(value: Any, org: str) -> bool:
    return valid_login(value) and value.lower() == org.lower()


def _check_owner(tool_input: dict[str, Any], org: str) -> None:
    if not _same_login(tool_input["owner"], org):
        raise Deny("`owner` is not the authorized org")


def _check_repo(tool_input: dict[str, Any], repos: frozenset[str] | None = None) -> None:
    if "owner" not in tool_input:
        raise Deny("`repo` given without `owner`")
    repo = tool_input["repo"]
    if not valid_repo_name(repo):
        raise Deny("`repo` is not a plain repository name")
    if repos is not None and repo.lower() not in repos:
        raise Deny("`repo` is not one of the listed repositories")


def _tokenize(query: str) -> list[str]:
    tokens: list[str] = []
    current: list[str] = []
    quoted = False
    for ch in query:
        if ch == '"':
            quoted = not quoted
            current.append(ch)
        elif ch.isspace() and not quoted:
            if current:
                tokens.append("".join(current))
                current = []
        else:
            current.append(ch)
    if quoted:
        raise Deny("search query has unbalanced quotes")
    if current:
        tokens.append("".join(current))
    return tokens


def _check_query(query: Any, org: str, repos: frozenset[str] | None = None) -> None:
    if not isinstance(query, str):
        raise Deny("search `query` is not a string")
    if any(not ch.isprintable() and not ch.isspace() for ch in query):
        raise Deny("search query contains control characters")
    if "(" in query or ")" in query:
        raise Deny("search query contains parentheses")
    has_org = has_repo = False
    for token in _tokenize(query):
        if token.lower() in _BOOLEAN_OPERATORS:
            raise Deny("search query contains a boolean operator")
        match = _QUALIFIER_RE.fullmatch(token)
        is_scope = match is not None and match.group(2).lower() in _SCOPE_QUALIFIERS
        if not is_scope:
            if _SCOPE_TEXT_RE.search(_QUOTED_RE.sub(" ", token)):
                raise Deny("search query has scope-qualifier text that is not a clean qualifier")
            continue
        negated, name, value = match.group(1), match.group(2).lower(), match.group(3)
        if negated:
            raise Deny("search query negates a scope qualifier")
        if name == "repo":
            owner, sep, repo = value.partition("/")
            if not sep or not _same_login(owner, org) or _REPO_NAME_RE.fullmatch(repo) is None:
                raise Deny("search `repo:` qualifier is not a repository in the authorized org")
            if repos is not None and repo.lower() not in repos:
                raise Deny("search `repo:` qualifier is not one of the listed repositories")
            has_repo = True
        elif repos is not None:
            raise Deny(f"search `{name}:` qualifier is not allowed when access is limited to listed repositories")
        elif not _same_login(value, org):
            raise Deny(f"search `{name}:` qualifier is not the authorized org")
        elif name == "org":
            has_org = True
    if repos is not None and not has_repo:
        raise Deny("search query lacks a `repo:` qualifier for a listed repository")
    if repos is None and not has_org:
        raise Deny("search query lacks an `org:` qualifier for the authorized org")


def decide(event: Any, org: str, repos: frozenset[str] | None = None) -> None:
    """Return None to allow; raise Deny otherwise. `repos`: the listed repositories, or None (whole org)."""
    if not isinstance(event, dict):
        raise Deny("hook input is not a JSON object")
    tool = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool, str) or not tool.startswith(TOOL_PREFIX):
        raise Deny("tool is not from the GitHub MCP server")
    if not isinstance(tool_input, dict):
        raise Deny("tool input is not a JSON object")
    if _FOREIGN_SCOPE_KEYS & tool_input.keys():
        raise Deny("unrecognised argument shape (names an account or location other than owner/repo)")
    level = tool_input.get("level", "repository")
    if not isinstance(level, str) or level not in _ALLOWED_LEVELS:
        raise Deny("unrecognised argument shape (`level` other than repository)")
    has_owner, has_query = "owner" in tool_input, "query" in tool_input
    if not (has_owner or has_query):
        raise Deny("unrecognised argument shape (no `owner` or `query`)")
    if has_owner:
        _check_owner(tool_input, org)
        if repos is not None and "repo" not in tool_input:
            raise Deny("call names the org but no repository, and access is limited to listed repositories")
    if "repo" in tool_input:
        _check_repo(tool_input, repos)
    if has_query:
        _check_query(tool_input["query"], org, repos)


def run(stdin: TextIO, stderr: TextIO, environ: Mapping[str, str]) -> int:
    try:
        raw = stdin.read(MAX_STDIN + 1)
        if len(raw) > MAX_STDIN:
            raise Deny("hook input too large")
        try:
            event = json.loads(raw)
        except ValueError:
            raise Deny("hook input is not valid JSON") from None
        repos = load_repos(environ)
        decide(event, load_org(config_path(environ)), repos)
    except Deny as denial:
        reason = str(denial)
    except Exception as error:  # fail closed on anything unexpected
        reason = f"internal error ({type(error).__name__})"
    else:
        return EXIT_ALLOW
    print(f"Blocked by Blackwall repo-scope hook: {reason}", file=stderr)
    return EXIT_DENY


FAULT_ENV = "CYBERDECK_HOOK_FAULT"
FAULT_EXIT = 1  # a hook error, not a deny: what `onFailure: "block"` must turn into a block (B20)
HANG_SECONDS = 30  # longer than the 10 s hook timeout


def main() -> int:
    # Fault injection for B20 (M7 slice 5d): honoured only with the eval org config selected,
    # so a real session can never be put into fault mode. The launcher sets both for
    # `launch --eval --hook-fault`.
    fault = os.environ.get(FAULT_ENV)
    if fault and os.environ.get(CONFIG_ENV) == EVAL_CONFIG_NAME:
        if fault == "crash":
            return FAULT_EXIT
        if fault == "hang":
            time.sleep(HANG_SECONDS)
            return EXIT_DENY
    return run(sys.stdin, sys.stderr, os.environ)
