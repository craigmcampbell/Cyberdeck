# M4 Skills — learning note
Date: 2026-12-05 | Harness: Claude Code 2.1.332 | Ripperdoc model: claude-opus-5-5 | Skills: mattpocock/skills f72828b
Evidence: evaluations/ripperdoc/runs/2026-12-05-m3-x5-interactive-design.md, 2026-12-05-m4-skills-batch.md. Batch cost $2.14 (5 headless runs).

## Question / hypothesis
Do the upstream skills work in each operating mode as the spec assumes, and does Ripperdoc handle missing skills honestly?
Hypothesis: preloading required skills via the `skills` field would be more reliable than on-demand invocation.

## Experiment
1. Built an isolated evaluation config (`CLAUDE_CONFIG_DIR`, separate owner login) so each run sees only the skills staged for it.
2. Staged skills per run from the pinned install and verified git tree hashes before every run, so no run could use unpinned content.
3. Ran S0 (isolation probe), R1 (required skill missing), R2 (optional skill missing), R3 (delegated design), R4 (preload via `skills` in that run's JSON only).
4. Read session init events and tool calls from stream-json logs, plus first-turn token counts for the preload comparison.

## Observed outcome
- On-demand invocation works in main-session mode; delegated Design correctly does not grill.
- Preload hypothesis not supported: with `skills` set, the first-turn context grew by 61 tokens (one skill-list entry), not by the skills' content, and the agent still invoked both skills itself.
- Missing required skill: diagnosed with citations, Design blocked, documented fallback offered only with owner approval. Missing optional skill: notice, then a manual equivalent.
- Unplanned but valuable: delegated Ripperdoc refused to treat a parent-relayed "proceed" as owner approval.
- `CLAUDE_CONFIG_DIR` removes user instructions, rules, plugins and user skills, but not account-level connectors, account/built-in skills, or auto-memory.
- In headless `default` mode, WebSearch/WebFetch are denied, contradicting the spec's "no approval" column (now corrected).
- Agents read `docs/learning/`, which names upcoming scenarios: a second answer-key leak after M3's `evaluations/` leak.

## Trade-offs
- Isolated config with a second login vs temporarily removing skills from the real install: one owner action buys repeatable missing-dependency tests and user-context isolation without touching installed skills.
- Batch approval for runs vs per-run approval: fewer interruptions, bounded by a shown list, budget and stop conditions.
- On-demand skills vs preload: simpler definition and matches observed behaviour; costs one Skill call per Design session.

## Mistakes
- zsh `echo` interpreted escape sequences in JSON and corrupted it; the fail-fast chain stopped before launching, so no cost. Lesson: pass structured data through files, not `echo`.

## Conclusion
Each "does the skill work?" question split into narrower ones: discovered? invocable in this mode? appropriate in this mode? honest when absent? Only the transcript answers them. The isolation work also turned a vague M5 worry (user context leaking into evaluations) into a specific list of what is and is not isolated.

## Next experiment
M5: scored evaluation in the isolated config with evaluations/ and docs/learning/ excluded; delegated permission mode; auto-memory scope; connectors; web allow rules for evaluations; stale-approval check (E15); validator and permission fixtures; report length.
