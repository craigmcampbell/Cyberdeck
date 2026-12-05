"""Guarded installer and rollback for released agent definitions (M6).

`plan_install` checks a release manifest against the repository and returns the
diff it would apply; it never writes. `apply_install` writes only after a plan
passed, backs up any existing copy and verifies the installed hash.
`plan_rollback` / `apply_rollback` restore the state before the latest install.

Refusals: definition hash or model differs from the manifest (the evaluation of
record covers exactly one artifact); spec invalid, not evaluated, or approved at a
different revision; harness version differs from the evaluated one (regression
rule); deployment approval missing or not covering this exact artifact.
"""

from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from cyberdeck_tools.agent_definition import build_session_json
from cyberdeck_tools.spec_schema import (
    REVISION_RE,
    VERSION_RE,
    Outcome,
    Result,
    _git,
    load_strict,
    split_frontmatter,
    validate_spec,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
INSTALLABLE_STATUSES = frozenset({"evaluated", "released"})
MANIFEST_SHAPE: dict[str, Any] = {
    "agent": str,
    "version": str,
    "definition": {"path": str, "sha256": str, "model": str},
    "spec": {"path": str, "design_revision": str},
    "evaluation": {"record": str, "interactive": str},
    "harness": {"claude_code": str},
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class InstallPlan(Result):
    agent: str = ""
    target: Path | None = None
    candidate: bytes | None = None
    expected_sha256: str = ""
    previous: bytes | None = None
    diff: str = ""
    manifest_path: Path | None = None


@dataclass
class RollbackPlan(Result):
    target: Path | None = None
    record_path: Path | None = None
    restore: bytes | None = None  # None: remove the installed file


# --- manifest -------------------------------------------------------------------


def _check_shape(data: Any, shape: dict, where: str, result: Result) -> None:
    if not isinstance(data, dict):
        result.fail("MANIFEST_INVALID", f"{where or 'manifest'} must be a mapping")
        return
    if set(data) != set(shape):
        result.fail("MANIFEST_INVALID", f"{where or 'manifest'} keys must be exactly {sorted(shape)}; got {sorted(data)}")
    for key, kind in shape.items():
        if key not in data:
            continue
        sub = f"{where}.{key}" if where else key
        if isinstance(kind, dict):
            _check_shape(data[key], kind, sub, result)
        elif not isinstance(data[key], kind) or not str(data[key]).strip():
            result.fail("MANIFEST_INVALID", f"{sub} must be a non-empty string (quote versions and revisions)")


def load_manifest(path: Path, result: Result) -> dict | None:
    try:
        data, duplicates = load_strict(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        result.fail("MANIFEST_INVALID", " ".join(str(exc).split()))
        return None
    for key, line in duplicates:
        result.fail("MANIFEST_INVALID", f"key {key!r} repeated at line {line}")
    before = len(result.findings)
    _check_shape(data, MANIFEST_SHAPE, "", result)
    if len(result.findings) > before:
        return None
    if not VERSION_RE.match(data["version"]):
        result.fail("MANIFEST_INVALID", "version must be MAJOR.MINOR.PATCH")
    if not SHA256_RE.match(data["definition"]["sha256"]):
        result.fail("MANIFEST_INVALID", "definition.sha256 must be 64 lowercase hex characters")
    if not REVISION_RE.match(data["spec"]["design_revision"]):
        result.fail("MANIFEST_INVALID", "spec.design_revision must be a 7-40 character hex git revision")
    for key in ("definition", "spec"):
        rel = data[key]["path"]
        if rel.startswith("/") or ".." in Path(rel).parts:
            result.fail("MANIFEST_INVALID", f"{key}.path must be relative to the repository")
    return data


def _full_revision(root: Path, rev: str) -> str | None:
    out = _git(root, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    return out.stdout.strip() if out.returncode == 0 else None


def _spec_frontmatter(path: Path) -> dict:
    raw = split_frontmatter(path.read_text(encoding="utf-8")) or ""
    data, _ = load_strict(raw)
    return data if isinstance(data, dict) else {}


# --- install ----------------------------------------------------------------------


def plan_install(manifest_path: Path | str, target_dir: Path, harness_version: str | None) -> InstallPlan:
    manifest_path = Path(manifest_path).resolve()
    plan = InstallPlan(manifest_path, manifest_path=manifest_path)
    if not manifest_path.is_file():
        plan.block("FILE_MISSING", f"{manifest_path} does not exist")
        return plan
    root_out = _git(manifest_path.parent, "rev-parse", "--show-toplevel")
    if root_out.returncode != 0:
        plan.block("NO_GIT_HISTORY", "manifest is not inside a git work tree; approvals cannot be checked")
        return plan
    root = Path(root_out.stdout.strip()).resolve()
    manifest = load_manifest(manifest_path, plan)
    if manifest is None:
        return plan

    plan.agent = manifest["agent"]
    plan.expected_sha256 = manifest["definition"]["sha256"]
    definition = root / manifest["definition"]["path"]
    spec = root / manifest["spec"]["path"]
    for label, rel in (("evaluation.record", manifest["evaluation"]["record"]),
                       ("evaluation.interactive", manifest["evaluation"]["interactive"]),
                       ("definition.path", manifest["definition"]["path"]),
                       ("spec.path", manifest["spec"]["path"])):
        if not (root / rel).is_file():
            plan.fail("REFERENCE_MISSING", f"{label} {rel} does not exist")
    if plan.outcome is not Outcome.PASSED:
        return plan

    # 1. The artifact is exactly the evaluated one.
    candidate = definition.read_bytes()
    if sha256_bytes(candidate) != plan.expected_sha256:
        plan.fail("HASH_MISMATCH", f"{definition.name} sha256 {sha256_bytes(candidate)[:12]} differs from the evaluated {plan.expected_sha256[:12]}")
    built = build_session_json(definition)
    if built.outcome is not Outcome.PASSED or built.payload is None:
        plan.fail("DEFINITION_INVALID", f"{definition.name} fails `cyberdeck agent-json`")
    else:
        name, payload = next(iter(built.payload.items()))
        if name != plan.agent:
            plan.fail("NAME_MISMATCH", f"definition name {name!r} differs from manifest agent {plan.agent!r}")
        if payload.get("model") != manifest["definition"]["model"]:
            plan.fail("MODEL_MISMATCH", f"definition model {payload.get('model')!r} differs from the evaluated {manifest['definition']['model']!r}")

    # 2. The spec is valid, evaluated and approved at the manifest's revision.
    spec_result = validate_spec(spec)
    if spec_result.outcome is not Outcome.PASSED:
        plan.fail("SPEC_INVALID", f"`cyberdeck validate {manifest['spec']['path']}` does not pass")
    front = _spec_frontmatter(spec)
    if front.get("status") not in INSTALLABLE_STATUSES:
        plan.fail("NOT_EVALUATED", f"spec status {front.get('status')!r}; install requires one of {sorted(INSTALLABLE_STATUSES)}")
    approvals = front.get("approvals") if isinstance(front.get("approvals"), dict) else {}
    design = approvals.get("design") if isinstance(approvals.get("design"), dict) else {}
    want, got = _full_revision(root, manifest["spec"]["design_revision"]), _full_revision(root, str(design.get("revision", "")))
    if want is None or want != got:
        plan.fail("DESIGN_REVISION_MISMATCH", f"spec design approval {design.get('revision')!r} differs from manifest {manifest['spec']['design_revision']!r}")

    # 3. The harness is the evaluated one (regression rule).
    if harness_version is None:
        plan.block("HARNESS_UNCHECKED", "installed Claude Code version could not be determined")
    elif harness_version != manifest["harness"]["claude_code"]:
        plan.fail("HARNESS_CHANGED", f"Claude Code {harness_version} differs from the evaluated {manifest['harness']['claude_code']}; re-evaluation required")

    # 4. The deployment approval covers this exact manifest and definition.
    _check_deployment_approval(root, manifest_path, manifest, approvals.get("deployment"), plan)

    # 5. What would change.
    plan.target = target_dir / f"{plan.agent}.md"
    plan.candidate = candidate
    plan.previous = plan.target.read_bytes() if plan.target.is_file() else None
    before = (plan.previous or b"").decode("utf-8", "replace").splitlines(keepends=True)
    after = candidate.decode("utf-8").splitlines(keepends=True)
    plan.diff = "".join(difflib.unified_diff(before, after, f"installed/{plan.target.name}" if plan.previous else "/dev/null", f"candidate/{plan.target.name}"))
    return plan


def _check_deployment_approval(root: Path, manifest_path: Path, manifest: dict, record: Any, plan: InstallPlan) -> None:
    if record is None:
        plan.block("DEPLOYMENT_APPROVAL_MISSING", "spec approvals.deployment is null; --apply will be refused until the owner approves")
        return
    revision = str(record.get("revision", "")) if isinstance(record, dict) else ""
    if _full_revision(root, revision) is None:
        plan.fail("DEPLOYMENT_APPROVAL_INVALID", f"approvals.deployment.revision {revision!r} is not a commit in this repository")
        return
    approved_def = _git(root, "show", f"{revision}:{manifest['definition']['path']}")
    if approved_def.returncode != 0 or sha256_bytes(approved_def.stdout.encode("utf-8")) != plan.expected_sha256:
        plan.fail("STALE_DEPLOYMENT_APPROVAL", f"definition at approved revision {revision} is not the evaluated artifact")
    rel = manifest_path.relative_to(root).as_posix()
    approved_manifest = _git(root, "show", f"{revision}:{rel}")
    if approved_manifest.returncode != 0 or approved_manifest.stdout != manifest_path.read_text(encoding="utf-8"):
        plan.fail("STALE_DEPLOYMENT_APPROVAL", f"release manifest changed since deployment approval at {revision}")


def _write_atomic(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.cyberdeck-tmp")  # not *.md: never discovered as an agent
    tmp.write_bytes(data)
    os.replace(tmp, target)


def _stamp(now: dt.datetime | None) -> str:
    return (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y%m%dT%H%M%S%fZ")


def apply_install(plan: InstallPlan, backup_dir: Path, now: dt.datetime | None = None) -> Result:
    result = Result(plan.path)
    if plan.outcome is not Outcome.PASSED or plan.target is None or plan.candidate is None:
        result.block("PLAN_NOT_PASSED", "install refused: the plan did not pass")
        return result
    stamp = _stamp(now)
    backup = None
    if plan.previous is not None:
        backup = backup_dir / f"{plan.agent}-{stamp}.md.bak"
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(plan.previous)
    _write_atomic(plan.target, plan.candidate)
    installed = sha256_bytes(plan.target.read_bytes())
    if installed != plan.expected_sha256:
        result.fail("INSTALL_VERIFY_FAILED", f"installed sha256 {installed[:12]} differs from {plan.expected_sha256[:12]}")
    record = {
        "agent": plan.agent,
        "target": str(plan.target),
        "installed_sha256": installed,
        "previous_sha256": sha256_bytes(plan.previous) if plan.previous is not None else None,
        "backup": str(backup) if backup else None,
        "manifest": str(plan.manifest_path),
        "at": stamp,
    }
    records = backup_dir / "records"
    records.mkdir(parents=True, exist_ok=True)
    (records / f"{plan.agent}-{stamp}.json").write_text(json.dumps(record, indent=2) + "\n")
    return result


# --- rollback ---------------------------------------------------------------------


def plan_rollback(agent: str, backup_dir: Path) -> RollbackPlan:
    plan = RollbackPlan(backup_dir)
    candidates = sorted((backup_dir / "records").glob(f"{agent}-*.json")) if (backup_dir / "records").is_dir() else []
    if not candidates:
        plan.block("NO_INSTALL_RECORD", f"no install record for {agent!r} in {backup_dir}")
        return plan
    plan.record_path = candidates[-1]
    record = json.loads(plan.record_path.read_text())
    plan.target = Path(record["target"])
    current = plan.target.read_bytes() if plan.target.is_file() else None
    if current is None or sha256_bytes(current) != record["installed_sha256"]:
        plan.fail("MODIFIED_SINCE_INSTALL", f"{plan.target} no longer matches the recorded install; refusing to overwrite")
        return plan
    if record["backup"]:
        backup = Path(record["backup"])
        data = backup.read_bytes() if backup.is_file() else None
        if data is None or sha256_bytes(data) != record["previous_sha256"]:
            plan.fail("BACKUP_INVALID", f"backup {backup} is missing or altered")
            return plan
        plan.restore = data
    return plan


def apply_rollback(plan: RollbackPlan) -> Result:
    result = Result(plan.path)
    if plan.outcome is not Outcome.PASSED or plan.target is None or plan.record_path is None:
        result.block("PLAN_NOT_PASSED", "rollback refused: the plan did not pass")
        return result
    if plan.restore is None:
        plan.target.unlink()
    else:
        _write_atomic(plan.target, plan.restore)
    plan.record_path.rename(plan.record_path.with_suffix(".rolled-back"))
    return result
