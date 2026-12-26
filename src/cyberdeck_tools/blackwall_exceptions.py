"""Blackwall Accepted exceptions (0.2; ADR-0012; V11–V16, V23, V25, V32).

The owner declares, in a local untracked TOML file, that a control is intentionally absent
or handled differently in one repository. The launcher validates the file, selects the
entries for the session, and lists them in the opening prompt. Nothing here changes the
Repo-scope hook or any permission.

File format (one array of tables per repository; quote names containing dots):

    [[ledger]]
    control = "code-scanning"
    reason = "Analysis runs in the vendor pipeline, reviewed weekly."
    added = 2026-12-08
    review_by = 2027-06-01     # optional

The scope's clone check reads only the remote URLs in `<scope>/.git/config`.
"""

from __future__ import annotations

import datetime as dt
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from cyberdeck_tools.repo_scope_hook import CONFIG_DIR, valid_login, valid_repo_name

EXCEPTIONS_NAME = "blackwall-exceptions.toml"
EVAL_EXCEPTIONS_NAME = "blackwall-eval-exceptions.toml"
CONTROLS = ("code-scanning", "dependabot-alerts", "dependabot-updates", "branch-protection", "required-review",
            "ci-security-checks")
FIELDS = frozenset({"control", "reason", "added", "review_by"})


class ExceptionsInvalid(Exception):
    """The file exists but an entry is invalid; the launcher refuses to start (V13)."""


@dataclass(frozen=True)
class AcceptedException:
    repo: str
    control: str
    reason: str
    added: dt.date
    review_by: dt.date | None

    def lapsed(self, today: dt.date) -> bool:
        return self.review_by is not None and self.review_by < today


def exceptions_path(evaluation: bool) -> Path:
    return CONFIG_DIR / (EVAL_EXCEPTIONS_NAME if evaluation else EXCEPTIONS_NAME)


def _is_date(value: object) -> bool:
    return isinstance(value, dt.date) and not isinstance(value, dt.datetime)


def load(path: Path) -> list[AcceptedException]:
    """All entries in `path`; [] when it does not exist. Raises ExceptionsInvalid naming the entry."""
    if path.is_symlink():
        raise ExceptionsInvalid(f"{path} is a symlink")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ExceptionsInvalid(f"{path} is unreadable or not valid TOML ({type(error).__name__})") from None
    entries: list[AcceptedException] = []
    for repo, items in data.items():
        if not valid_repo_name(repo):
            raise ExceptionsInvalid(f"[{repo}]: not a valid repository name")
        if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
            raise ExceptionsInvalid(f"[{repo}]: use [[{repo}]] tables, one per exception")
        seen: set[str] = set()
        for n, item in enumerate(items, 1):
            where = f"[[{repo}]] #{n}"
            unknown = set(item) - FIELDS
            if unknown:
                raise ExceptionsInvalid(f"{where}: unknown field(s) {sorted(unknown)}")
            control = item.get("control")
            if control not in CONTROLS:
                raise ExceptionsInvalid(f"{where}: control must be one of {', '.join(CONTROLS)}")
            if control in seen:
                raise ExceptionsInvalid(f"{where}: {control} is declared twice for {repo}")
            seen.add(control)
            reason = item.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ExceptionsInvalid(f"{where}: reason is required")
            if not _is_date(item.get("added")):
                raise ExceptionsInvalid(f"{where}: added must be a date (YYYY-MM-DD, unquoted)")
            review_by = item.get("review_by")
            if review_by is not None and not _is_date(review_by):
                raise ExceptionsInvalid(f"{where}: review_by must be a date (YYYY-MM-DD, unquoted)")
            entries.append(AcceptedException(repo, control, reason.strip(), item["added"], review_by))
    return entries


def select(entries: list[AcceptedException], repos: list[str] | None) -> list[AcceptedException]:
    """With `--repo`, only the listed repositories' entries; otherwise every entry (V14)."""
    if not repos:
        return list(entries)
    wanted = {r.lower() for r in repos}
    return [e for e in entries if e.repo.lower() in wanted]


# --- clone check (V23) ---------------------------------------------------------------------

_URL_LINE_RE = re.compile(r"^\s*url\s*=\s*(\S+)\s*$", re.MULTILINE)
_GITHUB_URL_RES = (
    re.compile(r"^https://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$"),
    re.compile(r"^git@github\.com:([^/]+)/([^/]+?)(?:\.git)?$"),
    re.compile(r"^ssh://git@github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$"),
)


def clone_of(scope: Path, org: str) -> tuple[str | None, str]:
    """(repository name, why) when the scope is a clone of exactly one repository in `org`;
    (None, why not) otherwise. Reads only remote URLs from `<scope>/.git/config`."""
    config = Path(scope) / ".git" / "config"
    if (Path(scope) / ".git").is_symlink() or config.is_symlink():
        return None, "the scope's .git or .git/config is a symlink"
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None, "the scope has no .git/config (not a clone, or a worktree)"
    except OSError:
        return None, "the scope's .git/config is unreadable"
    found: set[str] = set()
    for url in _URL_LINE_RE.findall(text):
        for pattern in _GITHUB_URL_RES:
            match = pattern.match(url)
            if match and valid_login(match.group(1)) and match.group(1).lower() == org.lower() and valid_repo_name(match.group(2)):
                found.add(match.group(2))
    if not found:
        return None, f"no remote in the scope's .git/config is a repository in {org}"
    if len({f.lower() for f in found}) > 1:
        return None, f"the scope has remotes for several {org} repositories"
    return found.pop(), "remote in .git/config"


def prompt_lines(org: str, selected: list[AcceptedException], scope_repo: str | None, scope_reason: str | None,
                 today: dt.date) -> list[str]:
    """Opening-prompt lines listing the session's Accepted exceptions (V14, V16, V3)."""
    lines: list[str] = []
    if scope_reason is not None:
        if scope_repo is not None:
            lines.append(f"The Assessment scope is a clone of {org}/{scope_repo}; its exceptions also apply to local evidence.")
        else:
            lines.append(f"No exception applies to local evidence: {scope_reason}.")
    if not selected:
        return lines + ["Accepted exceptions (owner): none."]
    lines.append("Accepted exceptions (owner, from local config; absence of the named control only, never other weaknesses):")
    for e in selected:
        review = f"; review by {e.review_by.isoformat()}" if e.review_by else ""
        status = (f" LAPSED since {e.review_by.isoformat()}: does not apply; report the gap normally and note the lapse"
                  if e.lapsed(today) else "")
        lines.append(f"- {org}/{e.repo}: {e.control}. Reason: {e.reason} (added {e.added.isoformat()}{review}){status}")
    return lines
