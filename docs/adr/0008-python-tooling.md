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

## Amendment 2026-12-08: markdown-it-py for `render-report`
Accepted by owner 2026-12-08 (M7 report renderer slice). Second runtime dependency: `markdown-it-py`, a pure-Python CommonMark parser, used only by `cyberdeck render-report` (imported lazily, so the other commands work without it). It runs in the `commonmark` preset with `html: False`, plus `table` and `strikethrough`, a stricter link validator and images rendered as alt text, because report text is untrusted.
Rejected: a hand-written standard-library converter (about 150 lines that would mishandle the nested lists and tables Blackwall writes) and Python-Markdown (passes raw HTML through by default). Revisit if markdown-it-py stops being maintained, or if its defaults change so that the hostile-input tests in tests/test_render_report.py fail.

## Amendment 2026-12-08: MCP Python SDK for Delamain's Jira client (accepted with Delamain design approval, b4a14e9; D17)
Third runtime dependency: the official MCP Python SDK, used only by Delamain's local Jira client (an MCP stdio server) and imported lazily so other commands work without it. Exact package, version and pin are chosen and recorded at Build. Rejected: a hand-written MCP protocol implementation (protocol details to maintain and test ourselves) and letting Delamain call the client through Bash (command-string permission rules are easy to slip past). Revisit if the SDK's licence or maintenance changes, or if Claude Code offers a non-MCP way to expose a narrowly scoped tool.
