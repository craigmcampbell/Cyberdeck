# Cyberdeck — Platform Specification
Version: 0.1.0 (design baseline) | 2026-12-05
Status: proposed for final owner confirmation; implementation not started.

## Purpose
A personal, Git-versioned agent engineering platform for Claude Code. Ripperdoc is its first agent; Blackwall is the first pilot. Reduce engineering leadership cognitive load across security, SOC 2 technical readiness, DevOps, observability, automation and delivery. This is also a hands-on learning project.

## Architecture and boundaries
Canonical source: ~/dev/cyberdeck. Runtime deployment: ~/.claude/agents/ (note leading dot). Source definitions, specifications, ADRs, tests and templates are independent of installed copies. An explicitly configured workspace path is passed as trusted local configuration or supplied by the operator; do not scan the home directory. If unavailable, return a clear diagnostic; a delegated audit can still operate on explicitly supplied inputs without claiming repository standards were loaded.
Claude Code is the sole initial runtime. Agents remain independent of Ripperdoc at runtime. No new harness, UI, database, external ticket writes, production access, automated security testing or multi-agent orchestration platform in v0.1.
Use a lean core agent, on-demand standards/templates and documented, version-tracked upstream skills. Keep personal and employer contexts separate; no credentials or company-specific data in global definitions, shared logs, tests or source repo.

## Technology
Markdown and YAML for human-readable artifacts; proposed Python 3.12+, uv, PyYAML and pytest for deterministic tooling; shell wrappers optional. No dependency or tool is installed automatically. Finalize exact versions and lockfile during milestone 1. Avoid TypeScript unless a concrete future requirement warrants it.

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
Use functional labels L0 advisory, L1 investigator, L2 contributor, L3 operator, L4 integrator, L5 administrator. These are non-cumulative design labels, not runtime privileges or a security enforcement engine. Optional thematic aliases are presentation only. Each agent lists actual allowed actions, data scope, side effects, prohibited operations and approvals.
Lifecycle: concept → specified → implemented → validated → evaluated → released. A failed check or material change invalidates downstream readiness until reverified. Metadata belongs in the specification, not unsupported runtime fields.
Separate design approval (before executable implementation) and deployment approval (after validation and evaluation and reviewing the exact diff). Documentation drafts and agreed ADRs may be prepared during discovery.

## Skill strategy
Upstream: https://github.com/mattpocock/skills
- grilling + domain-modeling: required for documented design workflow; research discoverable facts, ask only unresolved decisions, group independent choices, await confirmation.
- grill-with-docs: user-invoked wrapper for the above; default interactive design entry point.
- wayfinder: optional user-invoked planning for complex multi-session designs; use local Markdown tracking initially. Decision tickets are not implementation tasks.
- writing-for-agents and to-spec: evaluate for later adoption; research, prototype and handoff optional later.
Do not duplicate upstream prompt text or silently edit upstream dependencies. Pin tested revision, record source, exact skill IDs and transitive dependencies, and retest after updates. No revision has been tested yet. If required skill is missing, surface it, block the affected workflow or obtain explicit approval for a documented equivalent manual process. Never claim a skill ran without evidence. Optional skills may be omitted with notice.
References: https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md ; https://github.com/mattpocock/skills/blob/main/skills/engineering/grill-with-docs/SKILL.md ; https://github.com/mattpocock/skills/blob/main/skills/engineering/wayfinder/SKILL.md ; https://code.claude.com/docs/en/sub-agents ; https://code.claude.com/docs/en/permissions

## Roadmap
v0.1 design/build/static audit/validation/manual tests; v0.2 execution-based evaluation, regression and refactor; v0.3 inventory, coverage and compatibility analysis; v0.4 multi-agent workflow design and cost/latency evaluation. Future: Blackwall, Fixer, Overwatch, Delamain, Alt. Do not implement them until Ripperdoc is evaluated; Blackwall starts as a separate read-only design assignment.
See specs/ripperdoc.md and IMPLEMENTATION.md for exact scope.
