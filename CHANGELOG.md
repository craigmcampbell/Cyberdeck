# Changelog

## Unreleased

### M1 Foundation — 2026-12-05
- Design baseline confirmed by owner at 29e5a79; Ripperdoc spec moved concept → specified; ADRs 0001–0007 confirmed, ADR-0008 still proposed.
- Pinned mattpocock/skills at f72828b with per-skill tree hashes and transitive dependencies; provenance verified, behaviour not yet tested.
- Recorded Claude Code 2.1.332, Python 3.15.2 and uv 0.12.2 as observed (not tested) versions.
- Removed duplicate `mattpocock-skills` plugin install (stale at 49dd158), with owner approval.
- Review decisions: glossary in domain-modeling format with Operating mode / Presentation style split; repo ADR template kept with Status; grilling scoped to interactive Design; grill-with-docs recommended but non-blocking; wayfinder local-only, never push; Python lockfile moved to M2.
- First learning note: docs/learning/m1-foundation.md.

### Design baseline
Four grilling rounds; initial platform and Ripperdoc specs, glossary, ADRs, standards, templates, acceptance suite and implementation backlog. No runtime implementation, dependencies installed or evaluations run.
