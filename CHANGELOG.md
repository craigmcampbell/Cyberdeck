# Changelog

## Unreleased

### M2 Standards — 2026-12-05
- ADR-0008 accepted: Python >=3.13, uv (uv_build pinned to installed 0.12), PyYAML 6.0.4, pytest 9.2.0; uv.lock committed.
- `cyberdeck validate`: frontmatter schema checks (strict YAML with duplicate keys, fields/types/enums, references, approvals vs lifecycle); exit codes separate PASSED/FAILED/NOT RUN-BLOCKED. 37 tests on Python 3.15.2 and 3.13.5.
- Standards finalized: canonical capability levels (docs/standards/capabilities.md), lifecycle entry evidence and regression, permissions table requirement, repeat-3 runs for permission/approval scenarios.
- Ripperdoc spec: approvals frontmatter, permissions table, template section layout, non-goals, provenance, ADR links; model changed to Opus (owner decision) with full ID pinned at deployment. Design re-approved at 73f5f9e and 682b3aa.
- Learning note: docs/learning/m2-standards.md.

### M1 Foundation — 2026-12-05
- Design baseline confirmed by owner at 29e5a79; Ripperdoc spec moved concept → specified; ADRs 0001–0007 confirmed, ADR-0008 still proposed.
- Pinned mattpocock/skills at f72828b with per-skill tree hashes and transitive dependencies; provenance verified, behaviour not yet tested.
- Recorded Claude Code 2.1.332, Python 3.15.2 and uv 0.12.2 as observed (not tested) versions.
- Removed duplicate `mattpocock-skills` plugin install (stale at 49dd158), with owner approval.
- Review decisions: glossary in domain-modeling format with Operating mode / Presentation style split; repo ADR template kept with Status; grilling scoped to interactive Design; grill-with-docs recommended but non-blocking; wayfinder local-only, never push; Python lockfile moved to M2.
- First learning note: docs/learning/m1-foundation.md.

### Design baseline
Four grilling rounds; initial platform and Ripperdoc specs, glossary, ADRs, standards, templates, acceptance suite and implementation backlog. No runtime implementation, dependencies installed or evaluations run.
