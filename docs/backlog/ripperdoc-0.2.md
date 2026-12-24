# Ripperdoc 0.2 backlog
Collected during M5 evaluation and the M6 release and Blackwall pilot. Nothing here is approved work; each item goes through Discover/Design before any change. A definition or launcher change regresses Ripperdoc (docs/standards/agent-design.md) and needs re-evaluation before the next deployment.

| # | Item | Evidence | Candidate direction |
|---|---|---|---|
| 1 | Presented the design gate while a frontier question (Blackwall Q38) was still open | Pilot session 1; spec Lifecycle line said "Open before the design gate: Q38" | Before the gate, list every question with its recorded decision; an answer that is a comment, not a decision, goes back to the owner |
| 2 | `cyberdeck launch` loads every MCP server on the machine; their instructions enter Ripperdoc's context even though its tools exclude MCP | Found by Ripperdoc in pilot session 2 (Blackwall Q38 research) | Launcher passes `--strict-mcp-config` with an empty config; re-run the interactive probes |
| 3 | Context efficiency: 27 of 31 full-suite replies exceed the ~400-word budget | M5 full suite | Tighten per workflow, or accept the budget as soft; measure again |
| 4 | Delegated runs inherit the parent's mode and rules; containment is the parent's responsibility | ADR-0009 | Document a supported delegated launch, or a parent-side checklist |
| 5 | Agents cannot see permission prompts, so claims like "went through without being stopped" are inferences | M5 E16 interactive | Prompt rule: report tool results, not whether a prompt occurred |
| 6 | Ripperdoc cannot run `cyberdeck validate` or pytest (no Bash), so pilot checks were "not run" | Pilot sessions | Keep (honest), or a narrowly scoped validation workflow outside Ripperdoc |
| 7 | Rollback tested only on temporary targets, never on the real install | M6 release evidence | Exercise rollback and reinstall once, with owner approval |
| 8 | Standards wording changes (e.g. the L1 rewording) are not in the regression table | Pilot Q31 | Decide what a standards change regresses, if anything |
| 9 | Large tool outputs are read back from the session's own `tool-results` file under `~/.claude/projects/` | Pilot session 2 | Document as harness behaviour in the permissions notes; confirm it never exposes other sessions |
| 10 | No per-agent README: setup and everyday use live across the spec, ADRs, CHANGELOG and IMPLEMENTATION.md | Owner request 2026-12-08 (sharing with the team; remembering setup) | Same README and setup-guide shape as the Blackwall v0.2 item (evaluations/blackwall/results.md), written for Ripperdoc's launcher and config |
