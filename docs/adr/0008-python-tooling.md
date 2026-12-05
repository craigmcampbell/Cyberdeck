# ADR-0008 — Python Tooling
Status: Accepted
Date: 2026-12-05 (proposed); accepted 2026-12-05 by owner at M2 start

## Context
Cyberdeck needs deterministic validation and, later, a guarded installer. Spec YAML must be parsed strictly (including duplicate-key detection, which PyYAML's safe_load does not do by default).

## Decision
Python with uv, PyYAML and pytest, packaged as `src/cyberdeck_tools` with one `cyberdeck` command. `requires-python >=3.13`, `.python-version` 3.15. pyproject.toml is hand-written (not `uv init`) and uv.lock is committed.

## Alternatives
Shell-only is brittle for YAML; TypeScript adds tooling complexity. A 3.12 floor (original proposal) was rejected because no 3.12 interpreter is installed: declaring an untested floor is an unverified claim, and installing one is a user-level change.

## Consequences
Minimal dependencies; no runtime service. Tests run on 3.15 (project venv) and 3.13 (scratch venv). Build backend pinned to the installed uv minor (`uv_build>=0.12,<0.13`); upgrading uv requires a deliberate bump.

## Verification / revisit trigger
Revisit if a second machine or CI needs an older Python, or if uv is upgraded.
