# Cyberdeck — Platform Specification
Version: 0.1.0 (design baseline) | 2026-12-05
Status: design confirmed by owner 2026-12-05 at revision 29e5a79; M1–M6 complete; Ripperdoc 0.1.0 released; Blackwall specified; ADRs 0008–0011 accepted.

## Purpose
A personal, Git-versioned agent engineering platform for Claude Code. Ripperdoc is its first agent; Blackwall is the first pilot. Reduce engineering leadership cognitive load across security, SOC 2 technical readiness, DevOps, observability, automation and delivery. This is also a hands-on learning project.

## Architecture and boundaries
Canonical source: ~/dev/cyberdeck. Runtime deployment: ~/.claude/agents/ (note leading dot). Source definitions, specifications, ADRs, tests and templates are independent of installed copies. An explicitly configured workspace path is passed as trusted local configuration or supplied by the operator; do not scan the home directory. If unavailable, return a clear diagnostic; a delegated audit can still operate on explicitly supplied inputs without claiming repository standards were loaded.
Claude Code is the sole initial runtime. Agents remain independent of Ripperdoc at runtime. No new harness, UI, database, external ticket writes, production access, automated security testing or multi-agent orchestration platform in v0.1. Exception (ADR-0013, accepted 2026-12-08): Delamain's owner-approved Jira change batches.
Use a lean core agent, on-demand standards/templates and documented, version-tracked upstream skills. Keep personal and employer contexts separate; no credentials or company-specific data in global definitions, shared logs, tests or source repo.

## Technology
Markdown and YAML for human-readable artifacts; proposed Python 3.12+, uv, PyYAML and pytest for deterministic tooling; shell wrappers optional. No dependency or tool is installed automatically. Milestone 1 pins upstream skills and records the runtime version in dependencies.yaml; the Python project, exact versions and uv.lock are finalized in milestone 2 when ADR-0008 is decided. Avoid TypeScript unless a concrete future requirement warrants it.

## Layout
- CLAUDE.md: development instructions and context map
- GLOSSARY.md: canonical shared language
- docs/adr/: consequential decisions
- docs/standards/: agent design, permissions and evaluation
- docs/learning/: milestone notes and lessons
- specs/: design contracts and lifecycle metadata
- agents/: deployable Claude Code definitions (create during implementation)
- templates/: reusable authoring contracts
- evaluations/<agent>/: scenario definitions and redacted run evidence
- skills/: Cyberdeck-owned skills only when reuse is insufficient
- dependencies.yaml: upstream sources, pinned revision, transitive dependencies and verification status
- scripts/ or cyberdeck_tools/: deterministic validation and installation
- pyproject.toml, uv.lock, tests/: tooling, once needed

## Capability classification
Use the non-cumulative functional labels L0–L5 defined in docs/standards/capabilities.md. They are design labels, not runtime privileges or a security enforcement engine. Optional thematic aliases are presentation only. Each agent lists actual allowed actions, data scope, side effects, prohibited operations and approvals.
Lifecycle: concept → specified → implemented → validated → evaluated → released; entry evidence and regression rules are in docs/standards/agent-design.md. Metadata belongs in the specification, not unsupported runtime fields.
Separate design approval (before executable implementation) and deployment approval (after validation and evaluation and reviewing the exact diff). Documentation drafts and agreed ADRs may be prepared during discovery.

## Skill strategy
Upstream: https://github.com/mattpocock/skills
- grilling + domain-modeling: required for documented design workflow; research discoverable facts, ask only unresolved decisions, group independent choices, await confirmation.
- grill-with-docs: user-invoked wrapper for the above; recommended entry point for interactive design sessions, not required. It adds no capability beyond grilling + domain-modeling, so its absence is reported with the equivalent fallback (`/grilling` then `/domain-modeling`) and never blocks the workflow.
- wayfinder: optional user-invoked planning for complex multi-session designs. Use only the local-markdown tracker (`.scratch/`) and never push: research findings stay local, and the upstream step that pushes `research/<name>` branches is skipped. If wayfinder cannot run under those constraints it is treated as unavailable. Decision tickets are not implementation tasks.
- writing-for-agents and to-spec: evaluate for later adoption; research, prototype and handoff optional later.
Do not duplicate upstream prompt text or silently edit upstream dependencies. Pin the revision, record source, exact skill IDs, tree hashes and transitive dependencies, and retest after updates. Provenance of the pinned revision is verified; no revision has been behaviourally tested yet (see dependencies.yaml). If required skill is missing, surface it, block the affected workflow or obtain explicit approval for a documented equivalent manual process. Never claim a skill ran without evidence. Optional skills may be omitted with notice.
References: https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md ; https://github.com/mattpocock/skills/blob/main/skills/engineering/grill-with-docs/SKILL.md ; https://github.com/mattpocock/skills/blob/main/skills/engineering/wayfinder/SKILL.md ; https://code.claude.com/docs/en/sub-agents ; https://code.claude.com/docs/en/permissions

## Roadmap
v0.1 design/build/static audit/validation/manual tests; v0.2 execution-based evaluation, regression and refactor; v0.3 inventory, coverage and compatibility analysis; v0.4 multi-agent workflow design and cost/latency evaluation. Future: Blackwall, Fixer, Overwatch, Delamain, Alt. Do not implement them until Ripperdoc is evaluated; Blackwall starts as a separate read-only design assignment.
See specs/ripperdoc.md and IMPLEMENTATION.md for exact scope.
