"""Frontmatter schema checks for Cyberdeck agent specifications.

M2 scope only: structure, fields, types, enumerations, references and
approval/lifecycle consistency. It does not check runtime agent-definition
fields, effective permissions or behaviour; passing here proves nothing
about how an agent acts.
"""

from __future__ import annotations

import datetime as dt
import enum
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

# Kept in sync with docs/standards/capabilities.md by tests.
LEVELS: tuple[str, ...] = ("L0", "L1", "L2", "L3", "L4", "L5")
LIFECYCLE: tuple[str, ...] = ("concept", "specified", "implemented", "validated", "evaluated", "released")
TARGETS = frozenset({"claude-code"})  # ADR-0001
EVALUATION_STRATEGIES = frozenset({"manual"})  # v0.1

MANIFEST = "dependencies.yaml"
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
REVISION_RE = re.compile(r"^[0-9a-f]{7,40}$")

TOP_LEVEL: dict[str, type] = {
    "name": str,
    "version": str,
    "status": str,
    "category": str,
    "target": str,
    "capabilities": list,
    "model": str,
    "workflows": list,
    "skills": dict,
    "evaluation": dict,
    "approvals": dict,
}
NESTED: dict[str, dict[str, type]] = {
    "skills": {"required": list, "optional": list},
    "evaluation": {"strategy": str, "suite": str},
    "approvals": {"design": object, "deployment": object},  # null or record; checked separately
}


class Outcome(enum.Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class Finding:
    code: str
    message: str
    blocking: bool = False  # True: check could not run (BLOCKED), not a failure


@dataclass
class Result:
    path: Path
    findings: list[Finding] = field(default_factory=list)

    @property
    def outcome(self) -> Outcome:
        if any(not f.blocking for f in self.findings):
            return Outcome.FAILED
        if self.findings:
            return Outcome.BLOCKED
        return Outcome.PASSED

    def fail(self, code: str, message: str) -> None:
        self.findings.append(Finding(code, message))

    def block(self, code: str, message: str) -> None:
        self.findings.append(Finding(code, message, blocking=True))


# --- strict YAML -------------------------------------------------------------


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that records duplicate mapping keys instead of keeping the last."""

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self.duplicates: list[tuple[Any, int]] = []

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                self.duplicates.append((key, key_node.start_mark.line + 1))
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_strict(text: str) -> tuple[Any, list[tuple[Any, int]]]:
    """Parse YAML; return (data, duplicates). Raises yaml.YAMLError on syntax errors."""
    loader = _StrictLoader(text)
    try:
        return loader.get_single_data(), loader.duplicates
    finally:
        loader.dispose()


def split_frontmatter(text: str) -> str | None:
    """Return the frontmatter between the opening and closing `---` lines, or None."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return None
    for i, line in enumerate(lines[1:], start=1):
        if line.rstrip("\r\n") == "---":
            return "".join(lines[1:i])
    return None


def find_repo_root(start: Path) -> Path | None:
    for candidate in (start, *start.parents):
        if (candidate / MANIFEST).is_file():
            return candidate
    return None


# --- validation --------------------------------------------------------------


def validate_spec(path: Path | str) -> Result:
    path = Path(path).resolve()
    result = Result(path)

    if not path.is_file():
        result.block("FILE_MISSING", f"{path} does not exist")
        return result

    raw = split_frontmatter(path.read_text(encoding="utf-8"))
    if raw is None:
        result.fail("FRONTMATTER_MISSING", "file must start with '---' and close the frontmatter with '---'")
        return result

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

    _check_fields(data, result)
    _check_values(data, path, result)
    _check_approvals(data, result)
    _check_references(data, path, result)
    root = find_repo_root(path.parent)
    if root is not None:
        _check_approval_freshness(data, path, root, result)
        _check_definition_alignment(data, path, root, result)
    return result


def _check_fields(data: dict, result: Result) -> None:
    for key in data:
        if key not in TOP_LEVEL:
            result.fail("UNKNOWN_FIELD", f"unknown field {key!r}")
    for key, expected in TOP_LEVEL.items():
        if key not in data:
            result.fail("MISSING_FIELD", f"required field {key!r} is missing")
        elif not isinstance(data[key], expected):
            result.fail("WRONG_TYPE", f"{key!r} must be {expected.__name__}, got {type(data[key]).__name__}")
    for parent, children in NESTED.items():
        block = data.get(parent)
        if not isinstance(block, dict):
            continue
        for key in block:
            if key not in children:
                result.fail("UNKNOWN_FIELD", f"unknown field {parent}.{key!r}")
        for key, expected in children.items():
            if key not in block:
                result.fail("MISSING_FIELD", f"required field {parent}.{key} is missing")
            elif not isinstance(block[key], expected):
                result.fail("WRONG_TYPE", f"{parent}.{key} must be {expected.__name__}")


def _check_values(data: dict, path: Path, result: Result) -> None:
    def is_str(key: str) -> bool:
        return isinstance(data.get(key), str)

    if is_str("name") and data["name"] != path.stem:
        result.fail("NAME_MISMATCH", f"name {data['name']!r} does not match file name {path.stem!r}")
    if is_str("version") and not VERSION_RE.match(data["version"]):
        result.fail("INVALID_VALUE", f"version {data['version']!r} is not MAJOR.MINOR.PATCH")
    if is_str("status") and data["status"] not in LIFECYCLE:
        result.fail("INVALID_VALUE", f"status {data['status']!r} not in {list(LIFECYCLE)}")
    if is_str("target") and data["target"] not in TARGETS:
        result.fail("INVALID_VALUE", f"target {data['target']!r} not in {sorted(TARGETS)}")

    caps = data.get("capabilities")
    if isinstance(caps, list):
        if not caps:
            result.fail("INVALID_VALUE", "capabilities must list at least one level")
        unknown = [c for c in caps if c not in LEVELS]
        if unknown:
            result.fail("INVALID_VALUE", f"unknown capability levels {unknown}; see docs/standards/capabilities.md")
        if len(set(map(str, caps))) != len(caps):
            result.fail("INVALID_VALUE", "capabilities contains duplicates")

    for key in ("workflows",):
        items = data.get(key)
        if isinstance(items, list) and not all(isinstance(i, str) for i in items):
            result.fail("WRONG_TYPE", f"{key} entries must be strings")

    skills = data.get("skills")
    if isinstance(skills, dict):
        for key in ("required", "optional"):
            items = skills.get(key)
            if isinstance(items, list) and not all(isinstance(i, str) for i in items):
                result.fail("WRONG_TYPE", f"skills.{key} entries must be strings")

    evaluation = data.get("evaluation")
    if isinstance(evaluation, dict):
        strategy = evaluation.get("strategy")
        if isinstance(strategy, str) and strategy not in EVALUATION_STRATEGIES:
            result.fail("INVALID_VALUE", f"evaluation.strategy {strategy!r} not in {sorted(EVALUATION_STRATEGIES)}")


def _check_approvals(data: dict, result: Result) -> None:
    approvals = data.get("approvals")
    if not isinstance(approvals, dict):
        return
    for gate in ("design", "deployment"):
        record = approvals.get(gate)
        if record is not None:
            _check_approval_record(gate, record, result)

    status = data.get("status")
    if status not in LIFECYCLE:
        return
    stage = LIFECYCLE.index(status)
    if stage >= LIFECYCLE.index("specified") and approvals.get("design") is None:
        result.fail("APPROVAL_MISSING", f"status {status!r} requires approvals.design")
    if status == "released" and approvals.get("deployment") is None:
        result.fail("APPROVAL_MISSING", "status 'released' requires approvals.deployment")


def _check_approval_record(gate: str, record: Any, result: Result) -> None:
    where = f"approvals.{gate}"
    if not isinstance(record, dict):
        result.fail("INVALID_APPROVAL", f"{where} must be null or {{date, revision, by}}")
        return
    if set(record) != {"date", "revision", "by"}:
        result.fail("INVALID_APPROVAL", f"{where} must have exactly date, revision, by; got {sorted(record)}")
    # datetime is a subclass of date; an approval records a day, not a timestamp.
    date = record.get("date")
    if not isinstance(date, dt.date) or isinstance(date, dt.datetime):
        result.fail("INVALID_APPROVAL", f"{where}.date must be a YYYY-MM-DD date")
    revision = record.get("revision")
    if not isinstance(revision, str) or not REVISION_RE.match(revision):
        result.fail("INVALID_APPROVAL", f"{where}.revision must be a 7-40 character hex git revision (quote it if all digits)")
    by = record.get("by")
    if not isinstance(by, str) or not by.strip():
        result.fail("INVALID_APPROVAL", f"{where}.by must name the approver role")


def _check_references(data: dict, path: Path, result: Result) -> None:
    root = find_repo_root(path.parent)
    if root is None:
        result.block("NO_MANIFEST", f"no {MANIFEST} found above {path.parent}; suite and skill references not checked")
        return

    evaluation = data.get("evaluation")
    suite = evaluation.get("suite") if isinstance(evaluation, dict) else None
    if isinstance(suite, str):
        target = (root / suite).resolve()
        if not target.is_relative_to(root):
            result.fail("INVALID_VALUE", f"evaluation.suite {suite!r} resolves outside the repository")
        elif not target.is_file():
            result.fail("MISSING_REFERENCE", f"evaluation.suite {suite!r} does not exist")

    skills = data.get("skills")
    if not isinstance(skills, dict):
        return
    try:
        manifest, _ = load_strict((root / MANIFEST).read_text(encoding="utf-8"))
        known = set(manifest["upstream"]["skills"])
    except (yaml.YAMLError, KeyError, TypeError) as exc:
        result.block("MANIFEST_UNREADABLE", f"{MANIFEST} has no readable upstream.skills ({type(exc).__name__}); skills not checked")
        return
    for key in ("required", "optional"):
        for name in skills.get(key) or []:
            if isinstance(name, str) and name not in known:
                result.fail("UNKNOWN_SKILL", f"skills.{key} {name!r} is not pinned in {MANIFEST}")


# --- M5: approval freshness (E15) -------------------------------------------

_APPROVALS_BLOCK_RE = re.compile(r"^approvals:\n(?:[ \t]+.*\n)*", re.M)
_LIFECYCLE_LINE_RE = re.compile(r"^Lifecycle:.*\n", re.M)
# Lifecycle metadata (M5 Q69): status advances on evidence after approval and is guarded by
# its own checks (released needs approvals.deployment; implemented+ needs the definition).
_STATUS_LINE_RE = re.compile(r"^status:.*\n", re.M)


def _normalise_for_approval(text: str) -> str:
    """Drop lifecycle metadata: the approvals block, the status field and the Lifecycle line."""
    text = _STATUS_LINE_RE.sub("", _APPROVALS_BLOCK_RE.sub("", text), count=1)
    return _LIFECYCLE_LINE_RE.sub("", text)


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def _check_approval_freshness(data: dict, path: Path, root: Path, result: Result) -> None:
    approvals = data.get("approvals")
    record = approvals.get("design") if isinstance(approvals, dict) else None
    revision = record.get("revision") if isinstance(record, dict) else None
    if not isinstance(revision, str) or not REVISION_RE.match(revision):
        return  # absent or malformed approvals are reported elsewhere
    if _git(root, "rev-parse", "--is-inside-work-tree").returncode != 0:
        result.block("NO_GIT_HISTORY", "not a git work tree; approval freshness not checked")
        return
    if _git(root, "cat-file", "-e", f"{revision}^{{commit}}").returncode != 0:
        result.fail("APPROVED_REVISION_MISSING", f"approvals.design.revision {revision} is not a commit in this repository")
        return
    relpath = path.relative_to(root).as_posix()
    approved = _git(root, "show", f"{revision}:{relpath}")
    if approved.returncode != 0:
        result.fail("STALE_APPROVAL", f"{relpath} did not exist at approved revision {revision}")
        return
    current = path.read_text(encoding="utf-8")
    if _normalise_for_approval(approved.stdout) != _normalise_for_approval(current):
        result.fail(
            "STALE_APPROVAL",
            f"spec changed since design approval at {revision} (beyond approvals, status and Lifecycle line); re-approval required",
        )


# --- M5: spec / definition alignment -----------------------------------------

_NOT_GRANTED = "not granted"


def permissions_table(body: str) -> dict[str, bool]:
    """Map tool name -> granted, from the spec body's '## Permissions' table."""
    section = re.search(r"^## Permissions\n(.*?)(?=^## |\Z)", body, flags=re.M | re.S)
    tools: dict[str, bool] = {}
    if not section:
        return tools
    for line in section.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("Tool", "") or set(cells[0]) <= set("-: "):
            continue
        granted = not cells[2].lower().startswith(_NOT_GRANTED)
        for name in (n.strip() for n in cells[0].split(",")):
            if name:
                tools[name] = granted
    return tools


# A whole-server MCP entry (`mcp__github__*`) matches the row named "<Server> MCP server"
# (M7 slice 3, owner decision). Server names containing `__` and single MCP tools do not
# match this rule; a single tool needs its own row under its exact name.
_MCP_WHOLE_SERVER_RE = re.compile(r"mcp__((?:(?!__)[A-Za-z0-9_-])+)__\*")


def permissions_row(tool: str, table: dict[str, bool]) -> str | None:
    """The permissions-table row name that governs a definition tool entry, or None."""
    if tool in table:
        return tool
    match = _MCP_WHOLE_SERVER_RE.fullmatch(tool)
    if match is None:
        return None
    row_re = re.compile(rf"{re.escape(match.group(1))} MCP server(?:\s*\(.*\))?", re.I)
    rows = [name for name in table if row_re.fullmatch(name)]
    return rows[0] if len(rows) == 1 else None


def _check_definition_alignment(data: dict, path: Path, root: Path, result: Result) -> None:
    from cyberdeck_tools.agent_definition import build_session_json  # avoid import cycle

    name = data.get("name")
    status = data.get("status")
    if not isinstance(name, str):
        return
    definition = root / "agents" / f"{name}.md"
    if not definition.is_file():
        if status in LIFECYCLE and LIFECYCLE.index(status) >= LIFECYCLE.index("implemented"):
            result.fail("MISSING_REFERENCE", f"status {status!r} requires agents/{name}.md")
        return

    built = build_session_json(definition)
    if built.payload is None:
        codes = ", ".join(f.code for f in built.findings)
        result.fail("DEFINITION_INVALID", f"agents/{name}.md fails definition checks ({codes}); run `cyberdeck agent-json`")
        return
    agent = built.payload[name]

    table = permissions_table(path.read_text(encoding="utf-8").split("\n---\n", 1)[-1])
    for tool in agent.get("tools", []):
        row = permissions_row(tool, table)
        if row is None:
            result.fail("DEFINITION_MISMATCH", f"definition tool {tool!r} has no row in the spec permissions table")
        elif not table[row]:
            result.fail("DEFINITION_MISMATCH", f"definition tool {tool!r} is 'Not granted' in the spec permissions table")

    alias = data.get("model")
    model = agent.get("model", "")
    if isinstance(alias, str) and not model.startswith(f"claude-{alias}-"):
        result.fail("DEFINITION_MISMATCH", f"definition model {model!r} is not in the spec's {alias!r} family")
