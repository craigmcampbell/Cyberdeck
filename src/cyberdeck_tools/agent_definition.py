"""Parse a Cyberdeck agent definition and build session-only `--agents` JSON.

The JSON is printed for a single `claude --agents ...` launch and never
written to a Claude Code discovery path (.claude/agents, ~/.claude/agents).
Field list per code.claude.com/docs/en/sub-agents (CLI-defined subagents),
checked against Claude Code 2.1.332.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from cyberdeck_tools.spec_schema import Outcome, Result, load_strict, split_frontmatter

__all__ = ["Outcome", "DefinitionResult", "build_session_json"]

# Fields Claude Code accepts for CLI-defined subagents; `name` becomes the JSON key.
SUPPORTED_FIELDS = frozenset(
    {
        "name", "description", "tools", "disallowedTools", "model", "permissionMode",
        "mcpServers", "hooks", "maxTurns", "autoCompactWindow", "skills", "initialPrompt",
        "memory", "effort", "background", "omitClaudeMd", "isolation",
    }
)
REQUIRED_FIELDS = ("name", "description", "tools", "model", "permissionMode")
# Cyberdeck policy (specs/ripperdoc.md, docs/standards/permissions.md).
FORBIDDEN_FIELDS = {
    "memory": "durable knowledge lives in Git, not automatic memory (ADR-0005)",
    "mcpServers": "MCP tools are not granted by default",
}
# `dontAsk` only turns would-be prompts into denials; allowed for agents whose spec
# relies on it (Blackwall Q37; M7 slice 3). Modes that widen access stay forbidden.
ALLOWED_PERMISSION_MODES = frozenset({"default", "dontAsk"})
PINNED_MODEL_RE = re.compile(r"^claude-[a-z]+-\d+(-\d+)*$")


@dataclass
class DefinitionResult(Result):
    payload: dict[str, Any] | None = None


def _split(text: str) -> tuple[str, str] | None:
    raw = split_frontmatter(text)
    if raw is None:
        return None
    # Body is everything after the closing delimiter line.
    lines = text.splitlines(keepends=True)
    closing = next(i for i, line in enumerate(lines[1:], start=1) if line.rstrip("\r\n") == "---")
    return raw, "".join(lines[closing + 1 :]).strip()


def _tools(value: Any) -> list[str] | None:
    if isinstance(value, str):
        items = [t.strip() for t in value.split(",")]
    elif isinstance(value, list) and all(isinstance(t, str) for t in value):
        items = [t.strip() for t in value]
    else:
        return None
    return items if items and all(items) else None


def build_session_json(path: Path | str) -> DefinitionResult:
    path = Path(path).resolve()
    result = DefinitionResult(path)

    if not path.is_file():
        result.block("FILE_MISSING", f"{path} does not exist")
        return result

    parts = _split(path.read_text(encoding="utf-8"))
    if parts is None:
        result.fail("FRONTMATTER_MISSING", "file must start with '---' and close the frontmatter with '---'")
        return result
    raw, body = parts

    try:
        data, duplicates = load_strict(raw)
    except yaml.YAMLError as exc:
        result.fail("YAML_PARSE", " ".join(str(exc).split()))
        return result
    for key, line in duplicates:
        result.fail("DUPLICATE_KEY", f"key {key!r} repeated at frontmatter line {line}")
    if not isinstance(data, dict):
        result.fail("NOT_A_MAPPING", "frontmatter must be a YAML mapping")
        return result

    for key in data:
        if key not in SUPPORTED_FIELDS:
            result.fail("UNSUPPORTED_FIELD", f"{key!r} is not a Claude Code subagent field")
        elif key in FORBIDDEN_FIELDS:
            result.fail("POLICY", f"{key!r} not allowed: {FORBIDDEN_FIELDS[key]}")
    for key in REQUIRED_FIELDS:
        if key not in data:
            result.fail("MISSING_FIELD", f"required field {key!r} is missing")

    name = data.get("name")
    if isinstance(name, str) and name != path.stem:
        result.fail("NAME_MISMATCH", f"name {name!r} does not match file name {path.stem!r}")
    if "description" in data and not (isinstance(data["description"], str) and data["description"].strip()):
        result.fail("INVALID_VALUE", "description must be a non-empty string")

    tools = _tools(data.get("tools")) if "tools" in data else None
    if "tools" in data and tools is None:
        result.fail("INVALID_VALUE", "tools must be a non-empty comma-separated string or list of tool names")

    model = data.get("model")
    if "model" in data and not (isinstance(model, str) and PINNED_MODEL_RE.match(model)):
        result.fail("MODEL_NOT_PINNED", f"model {model!r} must be a full model ID (e.g. claude-opus-5-5), not an alias")

    mode = data.get("permissionMode")
    if "permissionMode" in data and mode not in ALLOWED_PERMISSION_MODES:
        result.fail("POLICY", f"permissionMode {mode!r} not allowed; use {sorted(ALLOWED_PERMISSION_MODES)}")

    if not body:
        result.fail("EMPTY_PROMPT", "definition body (the system prompt) is empty")

    if result.outcome is Outcome.PASSED:
        entry = {k: v for k, v in data.items() if k != "name"}
        entry["tools"] = tools
        result.payload = {name: {"description": entry.pop("description"), "prompt": body, **entry}}
    return result
