"""Launcher for installed Cyberdeck agents (M6 slice 2; ADR-0009).

The launcher is the single source of the session permission rules an agent was
evaluated under. `session_settings` renders them; `check_launch` refuses to start
unless the workspace is a Cyberdeck workspace and the installed definition is
exactly the released (evaluated) artifact.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from cyberdeck_tools.installer import load_manifest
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


def latest_manifest(releases_dir: Path, agent: str) -> Path | None:
    def version(p: Path) -> tuple[int, ...]:
        m = re.fullmatch(rf"{re.escape(agent)}-(\d+)\.(\d+)\.(\d+)\.yaml", p.name)
        return tuple(int(x) for x in m.groups()) if m else (-1,)

    found = [p for p in releases_dir.glob(f"{agent}-*.yaml") if version(p) != (-1,)]
    return max(found, key=version) if found else None


def check_launch(workspace: Path, manifest_path: Path | None, target_dir: Path) -> Result:
    workspace = Path(workspace).resolve()
    result = Result(workspace)
    if not (workspace / WORKSPACE_MARKER).is_file():
        result.block("NOT_A_WORKSPACE", f"{workspace} does not contain {WORKSPACE_MARKER}")
    if manifest_path is None or not manifest_path.is_file():
        result.block("NO_RELEASE", "no release manifest found; nothing has been released")
        return result
    manifest = load_manifest(manifest_path, result)
    if manifest is None:
        return result
    installed = target_dir / f"{manifest['agent']}.md"
    if not installed.is_file():
        result.block("NOT_INSTALLED", f"{installed} does not exist; run `cyberdeck install` after deployment approval")
        return result
    digest = hashlib.sha256(installed.read_bytes()).hexdigest()
    if digest != manifest["definition"]["sha256"]:
        result.fail("INSTALLED_DRIFT", f"{installed} sha256 {digest[:12]} differs from released {manifest['definition']['sha256'][:12]}")
    return result


def launch_command(agent: str, settings_json: str) -> list[str]:
    return ["claude", "--permission-mode", "default", "--settings", settings_json, "--agent", agent]
