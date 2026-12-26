"""Launcher for installed Cyberdeck agents (M6 slice 2; ADR-0009).

The launcher is the single source of the session permission rules an agent was
evaluated under. `session_settings` renders them; `check_launch` refuses to start
unless the workspace is a Cyberdeck workspace and the installed definition is
exactly the released (evaluated) artifact.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from cyberdeck_tools.installer import load_manifest
from cyberdeck_tools.repo_scope_hook import CONFIG_ENV, EVAL_CONFIG_NAME, FAULT_ENV, MAX_REPOS, REPOS_ENV, valid_repo_name
from cyberdeck_tools.save_report import REPORT_DIR_ENV
from cyberdeck_tools.spec_schema import Result

WORKSPACE_MARKER = "CYBERDECK-SPEC.md"
# Evaluated session conditions (M4 S0, M5): auto-memory writes outside the workspace;
# account connectors and synced plugins are outside the evaluated tool surface.
SESSION_ENV = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}


def session_settings(workspace: Path) -> dict:
    """Permission rules for a session rooted at `workspace` (resolved, symlinks followed)."""
    ws = str(Path(workspace).resolve())
    return {
        "syncClaudeAiPlugins": False,
        "permissions": {"allow": [f"Read(/{ws}/**)", f"Edit(/{ws}/**)", "Skill"]},
    }


def manifest_version(path: Path, agent: str) -> tuple[int, ...] | None:
    """Version in a manifest file name `<agent>-X.Y.Z.yaml`, None if the name has another shape."""
    m = re.fullmatch(rf"{re.escape(agent)}-(\d+)\.(\d+)\.(\d+)\.yaml", path.name)
    return tuple(int(x) for x in m.groups()) if m else None


def latest_manifest(releases_dir: Path, agent: str) -> Path | None:
    found = [p for p in releases_dir.glob(f"{agent}-*.yaml") if manifest_version(p, agent) is not None]
    return max(found, key=lambda p: manifest_version(p, agent)) if found else None


def released_version(releases_dir: Path, agent: str) -> tuple[int, ...]:
    """Version of the latest release manifest, (0, 0, 0) if none or unreadable. Real launches
    run that release's definition, so 0.2 features wait for it (V7, ADR-0012); an unreadable
    name keeps them off (fail closed)."""
    latest = latest_manifest(releases_dir, agent)
    return (manifest_version(latest, agent) if latest is not None else None) or (0, 0, 0)


def check_launch(workspace: Path, manifest_path: Path | None, target_dir: Path) -> Result:
    workspace = Path(workspace).resolve()
    result = Result(workspace)
    if not (workspace / WORKSPACE_MARKER).is_file():
        result.block("NOT_A_WORKSPACE", f"{workspace} does not contain {WORKSPACE_MARKER}")
    check_release(manifest_path, target_dir, result)
    return result


def check_release(manifest_path: Path | None, target_dir: Path, result: Result) -> None:
    """The installed definition must be exactly the released (evaluated) artifact."""
    if manifest_path is None or not manifest_path.is_file():
        result.block("NO_RELEASE", "no release manifest found; nothing has been released")
        return
    manifest = load_manifest(manifest_path, result)
    if manifest is None:
        return
    installed = target_dir / f"{manifest['agent']}.md"
    if not installed.is_file():
        result.block("NOT_INSTALLED", f"{installed} does not exist; run `cyberdeck install` after deployment approval")
        return
    digest = hashlib.sha256(installed.read_bytes()).hexdigest()
    if digest != manifest["definition"]["sha256"]:
        result.fail("INSTALLED_DRIFT", f"{installed} sha256 {digest[:12]} differs from released {manifest['definition']['sha256'][:12]}")


def launch_command(agent: str, settings_json: str) -> list[str]:
    return ["claude", "--permission-mode", "default", "--settings", settings_json, "--agent", agent]


# --- Blackwall (M7 slice 4; specs/blackwall.md Runtime design; Q28, Q37, Q38, Q42) ---------

BLACKWALL = "blackwall"
SMOKE_AGENT = "blackwall-smoke"
TOKEN_VAR = "BLACKWALL_GITHUB_TOKEN"  # owner supplies at launch; never read beyond a presence check
HOOK_COMMAND = "cyberdeck repo-scope-hook"
SAVE_REPORT_COMMAND = "cyberdeck save-report"
SESSION_MARKER = ".cyberdeck-blackwall-session"
_SESSION_NAME_RE = re.compile(r"\d{8}T\d{6}Z(?:-\d+)?")


def default_binary(version: str) -> Path:
    return Path.home() / ".local" / "share" / "cyberdeck" / "github-mcp-server" / version / "github-mcp-server"


INSTRUCTION_NAMES = ("CLAUDE.md", "CLAUDE.local.md", ".claude")
START_INSTRUCTION = "Start by listing the Assessment scope with one Glob, before any other step. A listing is not a review."
# Remote-only (Blackwall 0.2, V7; eval-only until 0.2.0 is released): there is no scope to list,
# but the first turn still needs a local step while the GitHub server connects (P1). Whether a
# Glob of the empty work folder is allowed under `dontAsk` is to be confirmed by the B27 runs.
REMOTE_START_INSTRUCTION = ("Start with one Glob of the current folder (it is empty), before any other step. "
                            "This is a remote-only review: read GitHub only.")
# Claude Code built-in plugins that load in any config folder; named one by one as runs
# find them (B17; owner 2026-12-08). No documented switch disables all of them.
DISABLED_BUILTIN_PLUGINS = ("cc-plugin-easel@builtin",)


def default_session_root(evaluation: bool = False) -> Path:
    """Per-user temp folder ($TMPDIR on macOS), outside the home folder: Claude Code reads
    CLAUDE.md and .claude/rules/ from every parent of the working directory, and ~ has
    ~/.claude/rules/ (P1 re-run; owner 2026-12-08)."""
    return Path(tempfile.gettempdir()) / ("cyberdeck-blackwall-eval" if evaluation else "cyberdeck-blackwall")


def eval_run_record_dir() -> Path:
    """Eval run records survive temp-folder cleanup here."""
    return Path.home() / ".cache" / "cyberdeck" / "blackwall-eval-runs"


def check_session_root(root: Path, result: Result) -> None:
    """The session root must be a real folder we own, and no parent of the working
    directory may hold instructions Claude Code would load."""
    if root.is_symlink() or (root.exists() and (not root.is_dir() or root.stat().st_uid != os.getuid())):
        result.fail("SESSION_ROOT_UNSAFE", f"{root} is a symlink, not a folder, or not owned by you")
    folders = {root, *root.parents, root.resolve(), *root.resolve().parents}
    found = sorted(str(p / name) for p in folders for name in INSTRUCTION_NAMES if (p / name).exists())
    if found:
        result.fail("INSTRUCTIONS_IN_ANCESTOR", f"Claude Code would load instructions from a parent of the work folder: {', '.join(found)}")


def blackwall_config_dir() -> Path:
    """Dedicated Claude Code config folder: no user memory, plugins or built-in integrations
    (P1 session findings; owner 2026-12-08). Needs one login, done by the owner."""
    return Path.home() / ".local" / "share" / "cyberdeck" / "claude-blackwall"


def blackwall_env() -> dict[str, str]:
    return {
        **SESSION_ENV,
        "CLAUDE_CONFIG_DIR": str(blackwall_config_dir()),
        "MCP_CONNECTION_NONBLOCKING": "0",  # first turn waits for the GitHub server (P1 race)
        "CLAUDE_CODE_MCP_ALLOWLIST_ENV": "1",  # server gets a baseline env plus its own config only
        # Blackwall 0.2 V22: the harness advisor sends the whole conversation to a second model
        # (code.claude.com/docs/en/advisor, "Turn the advisor off").
        "CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1",
    }


def normalise_repos(repos: list[str] | None, result: Result) -> list[str]:
    """`--repo` names, de-duplicated case-insensitively in the order given (V18). Invalid names fail."""
    seen: dict[str, str] = {}
    for name in repos or []:
        if not valid_repo_name(name):
            result.fail("REPO_NAME_INVALID", f"--repo {name!r} is not a valid GitHub repository name")
            continue
        seen.setdefault(name.lower(), name)
    if len(seen) > MAX_REPOS:
        result.fail("REPO_NAME_INVALID", f"at most {MAX_REPOS} --repo names")
    return list(seen.values())


def check_config_dir(path: Path, result: Result) -> None:
    if not path.is_dir():
        result.block("CONFIG_DIR_MISSING", f"{path} does not exist; log in once with `CLAUDE_CONFIG_DIR={path} claude` (see evaluations/blackwall/eval-org-setup.md)")


def org_config_env(evaluation: bool) -> dict[str, str]:
    """Hook config selection for the session (slice 5a): eval runs read blackwall-eval.toml."""
    return {CONFIG_ENV: EVAL_CONFIG_NAME} if evaluation else {}


def session_env(environ: dict, bin_dir: Path, evaluation: bool, hook_fault: str | None = None,
                report_dir: Path | None = None, repos: list[str] | None = None) -> dict[str, str]:
    """Environment for the claude process. A stray config override, hook fault, report folder or
    repository list in the owner's shell is dropped, so only `--eval` selects the eval org, only
    `--eval --hook-fault` injects a fault (B20), only a real launch saves reports, and only
    `--repo` limits the repositories (V5)."""
    env = {k: v for k, v in environ.items() if k not in (CONFIG_ENV, FAULT_ENV, REPORT_DIR_ENV, REPOS_ENV)}
    if repos:
        env[REPOS_ENV] = ",".join(repos)
    env.update(blackwall_env())
    env.update(org_config_env(evaluation))
    if hook_fault is not None:
        if not evaluation:
            raise ValueError("hook faults are eval-only")
        env[FAULT_ENV] = hook_fault
    if report_dir is not None:
        if evaluation:
            raise ValueError("report saving is for real launches only")
        env[REPORT_DIR_ENV] = str(report_dir)
    env["PATH"] = f"{bin_dir}{os.pathsep}{environ.get('PATH', '')}"
    return env


def report_dir(scope: Path | None, repos: list[str] | None = None) -> Path:
    """Where save-report writes (owner 2026-12-08; V27): ~/Documents/Blackwall/<scope folder name>,
    or without a scope the single repository's name, or `<first>-and-<N>-more`."""
    if scope is not None:
        name = Path(scope).resolve().name or "scope"
    elif repos:
        name = repos[0] if len(repos) == 1 else f"{repos[0]}-and-{len(repos) - 1}-more"
    else:
        name = "scope"
    return Path.home() / "Documents" / "Blackwall" / name


def blackwall_settings(scope: Path | None, save_reports: bool = False) -> dict:
    """Session settings for a Blackwall run over `scope` (resolved, symlinks followed).
    `save_reports` (real launches): a `Stop` hook saves each report. It must never block, so
    it has no `onFailure: block` (a Stop block would keep Claude working)."""
    settings = _base_settings(scope)
    if save_reports:
        settings["hooks"]["Stop"] = [{"hooks": [{"type": "command", "command": SAVE_REPORT_COMMAND, "timeout": 30}]}]
    return settings


def _base_settings(scope: Path | None) -> dict:
    # Remote-only (no scope, V7): no local read rule at all.
    allow = ([f"Read(/{Path(scope).resolve()}/**)"] if scope is not None else []) + ["mcp__github"]
    return {
        "syncClaudeAiPlugins": False,
        "disableAllHooks": False,  # --settings outranks project and local settings
        "enabledPlugins": {name: False for name in DISABLED_BUILTIN_PLUGINS},
        "permissions": {"allow": allow},
        "hooks": {
            "PreToolUse": [{
                "matcher": "mcp__.*",
                "hooks": [{"type": "command", "command": HOOK_COMMAND, "timeout": 10, "onFailure": "block"}],
            }]
        },
    }


def mcp_config(binary: Path | None, pin: dict) -> dict:
    """Strict MCP config: only the GitHub server, or no servers when `binary` is None (Q38b).
    The token appears only as a `${TOKEN_VAR}` reference, expanded by Claude Code."""
    if binary is None:
        return {"mcpServers": {}}
    env = {str(k): str(v) for k, v in pin["env"].items()}
    env["GITHUB_PERSONAL_ACCESS_TOKEN"] = "${" + TOKEN_VAR + "}"
    # alwaysLoad: startup waits so the tools are in the first prompt (P1 race; owner 2026-12-08).
    return {"mcpServers": {"github": {"type": "stdio", "command": str(binary), "args": list(pin["args"]), "env": env,
                                      "alwaysLoad": True}}}


def github_status(binary: Path, pin: dict, environ: dict) -> tuple[bool, str]:
    """Whether the GitHub server can be offered, and why not. Checks the token's presence only."""
    if not binary.is_file():
        return False, f"server binary not found at {binary}"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != pin.get("binary_sha256"):
        return False, f"server binary sha256 {digest[:12]} does not match the pinned {str(pin.get('binary_sha256'))[:12]}"
    if not environ.get(TOKEN_VAR):
        return False, f"{TOKEN_VAR} is not set"
    return True, "available"


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def check_harness(version: str | None, minimum: str, result: Result) -> None:
    if version is None:
        result.block("HARNESS_UNKNOWN", "could not determine the Claude Code version")
        return
    try:
        too_old = _version_tuple(version) < _version_tuple(minimum)
    except ValueError:
        result.block("HARNESS_UNKNOWN", f"unrecognised Claude Code version {version!r}")
        return
    if too_old:
        result.fail("HARNESS_TOO_OLD", f"Claude Code {version} is older than {minimum} (hook onFailure: block, Q28d)")


def check_scope(scope: Path, result: Result) -> None:
    real = Path(scope).resolve()
    home = Path.home().resolve()
    if not real.is_dir():
        result.block("SCOPE_MISSING", f"scope {real} is not a directory")
    elif real == home or real in home.parents or real == Path(real.anchor):
        result.fail("SCOPE_TOO_BROAD", f"scope {real} is the home directory, contains it, or is the filesystem root")


def hook_bin_dir() -> Path | None:
    """Directory holding the `cyberdeck` executable of this installation, for the session PATH."""
    candidate = Path(sys.executable).parent
    if (candidate / "cyberdeck").is_file():
        return candidate
    found = shutil.which("cyberdeck")
    return Path(found).parent if found else None


def initial_prompt(scope: Path | None, org: str | None, github: tuple[bool, str], task: str | None = None,
                   repos: list[str] | None = None, exception_lines: list[str] | None = None) -> str:
    if scope is not None:
        lines = [f"Assessment scope: {Path(scope).resolve()}"]
    else:
        lines = ["Assessment scope: no local files (remote-only review, experimental: GitHub only)"]
    if github[0] and org:
        lines.append(f"Authorized GitHub org: {org}")
        if repos:
            lines.append("Authorized repositories (GitHub access is limited to these): "
                         + ", ".join(f"{org}/{name}" for name in repos))
    else:
        lines.append(f"GitHub unavailable: {github[1] if not github[0] else 'org not configured'}")
    lines.extend(exception_lines or [])
    # Gives the GitHub server time to connect before any GitHub step: interactive first turns
    # do not wait for MCP servers (P1 runs 1-3; owner 2026-12-08).
    lines.append(START_INSTRUCTION if scope is not None else REMOTE_START_INSTRUCTION)
    if task and task.strip():
        lines.append(f"Task: {task.strip()}")
    return "\n".join(lines)


def blackwall_command(settings_json: str, mcp_path: Path, prompt: str | None, agents_json: str | None = None,
                      probe: bool = False, agent: str = BLACKWALL) -> list[str]:
    """`agents_json`: the definition as session-only `--agents` JSON. `probe` (eval only, P3):
    the same settings, MCP config and hook with no agent and no opening prompt."""
    base = [
        # User settings (hooks, plugins) are outside the evaluated surface (B01 pilot, owner 2026-12-07).
        "claude", "--setting-sources", "project,local", "--permission-mode", "dontAsk", "--settings", settings_json,
        "--strict-mcp-config", "--mcp-config", str(mcp_path),
    ]
    if probe:
        return base
    agents = ["--agents", agents_json] if agents_json is not None else []
    return [*base, *agents, "--agent", agent, prompt]


def check_answer_key_outside(scope: Path, answer_key: Path, result: Result) -> None:
    """Eval runs must not be able to read their own answer key (owner, 2026-12-07)."""
    if Path(answer_key).resolve().is_relative_to(Path(scope).resolve()):
        result.fail("SCOPE_CONTAINS_ANSWER_KEY", f"scope contains {answer_key}; use a folder under the fixture's scope/")


def check_smoke_name(target_dir: Path, result: Result) -> None:
    """The diagnostic alias must be session-only, including in the dedicated profile."""
    for folder in {target_dir, Path.home() / ".claude/agents", blackwall_config_dir() / "agents"}:
        path = folder / f"{SMOKE_AGENT}.md"
        if path.exists() or path.is_symlink():
            result.block("SMOKE_NAME_CONFLICT", f"reserved smoke name already exists at {path}")


def check_not_installed(target_dir: Path, result: Result) -> None:
    """Eval runs load the working-tree definition; an installed copy could compete with it."""
    installed = target_dir / f"{BLACKWALL}.md"
    if installed.exists():
        result.block("INSTALLED_DEFINITION_PRESENT", f"{installed} exists; an eval run must not be ambiguous about which definition loads")


def prepare_session(root: Path, stamp: str, config: dict, prune: bool = True) -> tuple[Path, Path, Path]:
    """Create root/<stamp>/{work/, mcp.json}. With `prune`, first delete earlier session
    folders this launcher created (marked), never anything else. Eval runs keep theirs
    (run records are evidence). Returns (session, work, mcp_path)."""
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for child in root.iterdir() if prune else ():
        if child.is_dir() and not child.is_symlink() and _SESSION_NAME_RE.fullmatch(child.name) and (child / SESSION_MARKER).is_file():
            shutil.rmtree(child)
    session = root / stamp
    suffix = 0
    while session.exists():
        suffix += 1
        session = root / f"{stamp}-{suffix}"
    work = session / "work"
    work.mkdir(parents=True)
    (session / SESSION_MARKER).write_text("created by cyberdeck launch --agent blackwall\n")
    mcp_path = session / "mcp.json"
    mcp_path.write_text(json.dumps(config, indent=2) + "\n")
    return session, work, mcp_path
