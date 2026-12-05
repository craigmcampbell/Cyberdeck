# Implementation backlog
Design confirmed 2026-12-05 (29e5a79). M1–M6 complete (Ripperdoc 0.1.0 released; Blackwall design approved at 557bc8f); M7 pending owner go-ahead. Do not start a milestone without owner go-ahead; do not execute global deployment until separately approved.

| Milestone | Tasks | Exit criteria |
|---|---|---|
| M1 Foundation | Initialize local Git in ~/dev/cyberdeck (do not overwrite existing files); import docs; establish README/changelog, dependency manifest; inspect Claude version and existing skills; pin upstream skill revision with tree hashes and record runtime version in dependencies.yaml (Python lockfile is M2) | Repo structure and design approved; provenance recorded; no installation |
| M2 Standards | Finalize templates, non-cumulative capabilities, lifecycle, permission and evaluation standards; decide ADR-0008; initialize minimal uv Python tooling, uv.lock and pytest | Ripperdoc spec fully expresses each standard; fixture schema checks |
| M3 Core | Build source definition, context routing, workflows and approval rules; use project-local testing or explicit temporary configuration, not global deployment | Agent loads in controlled session; interactive and delegated cases exercised |
| M4 Skills | Verify grilling/domain-modeling, explicit grill-with-docs, optional local Markdown Wayfinder and transitive dependencies; test missing dependency | Actual supported paths and fallback behavior recorded; no invented invocations |
| M5 Validation | Implement deterministic validator, permission test fixtures, manual suite, regression fixes | Required scenarios pass; actual runtime restrictions verified; no critical failures |
| M6 Release/pilot | Prepare release diff, dry-run, backup and rollback; request deployment approval; install if approved; conduct Blackwall design interview | Versioned release, verified installed definition, first approved Blackwall spec, learning notes |
| M7 Blackwall Build (pending owner go-ahead) | From specs/blackwall.md (approved 557bc8f): definition, launcher with `--strict-mcp-config` and the fail-closed repo-scope hook (`cyberdeck repo-scope-hook`), owner token probes P1/P2, report renderer slice; validate and evaluate B01–B22 | All permissions rows verified (incl. hook probes); suite passes; deployment approval requested separately |

## Python utility design (proposed)
Use pathlib, argparse, hashlib, difflib, shutil, tempfile and PyYAML safe_load; pytest. Keep third-party requirements minimal. Commands: validate <path>, install <name> --dry-run (default), install <name> --apply (separate explicit human action), rollback <name> <backup> (explicit human action). No automated agent invocation needed.
Validator checks Markdown delimiters, YAML mapping, duplicate keys, required fields/types, supported runtime fields for installed version, metadata vs runtime separation, matching name/path, skill availability and pinned manifest status, lifecycle and required test references. Verify spec/tool alignment but do not pretend static analysis proves behavior. Missing runtime version/dependencies produce blocked or unverified result, not a pass. Test invalid YAML, missing fields, duplicate keys, unsupported fields, mismatched name, missing skills, path traversal, symlink escapes, no-op diff and denied write.
Installer default never writes; show target, hash, diff and backups; refuse unexpected destination, symlink escape, name traversal, stale approval/diff mismatch, or a deployed model ID that differs from the evaluated one; require separately approved exact source hash. Back up current contents before atomic replacement; verify final hash; preserve original if failure; rollback restores reviewed backup. Never overwrite unrelated definitions. New target requires no backup but rollback removes only the matching installed artifact after explicit approval.
No actual scripts or runtime definitions shipped in this design-only handoff.

## Learning log per milestone
Question/hypothesis; experiment; input/configuration; observed outcome; tradeoff; mistakes; conclusion; next experiment. Record model/version and context/tool settings where relevant, never secrets.
