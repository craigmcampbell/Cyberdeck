# Cyberdeck
Personal agent engineering platform and hands-on learning project for Claude Code. Ripperdoc is its first agent.

## Status
- Design baseline confirmed by the owner on 2026-12-05 (revision 29e5a79). Ripperdoc lifecycle stage: **specified**.
- Milestone M1 (Foundation) complete pending owner review. See IMPLEMENTATION.md for the backlog.
- Nothing is implemented, installed or deployed. No agent definition, scripts or Python tooling exist yet; no evaluations have run.

## Start here
1. CLAUDE.md: development rules for working in this repo.
2. CYBERDECK-SPEC.md, specs/ripperdoc.md: platform and agent contracts.
3. GLOSSARY.md and docs/adr/: shared language and consequential decisions.
4. IMPLEMENTATION.md: milestones; work on the current one only.
5. dependencies.yaml: pinned upstream skills and observed runtime versions.
6. docs/learning/: one note per milestone.

## Design workflow
Run `/grill-with-docs` (recommended), or `/grilling` then `/domain-modeling`, from this workspace. Skills come from mattpocock/skills at the revision pinned in dependencies.yaml; they are not vendored or edited here.
