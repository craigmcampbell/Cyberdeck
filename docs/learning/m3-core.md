# M3 Core — learning note
Date: 2026-12-05 | Harness: Claude Code 2.1.332 | Ripperdoc model: claude-opus-5-5 | Development session: Claude Opus 5.5
Evidence: evaluations/ripperdoc/runs/2026-12-05-m3-x1 … x5 (smoke tests, not scored evaluations). Smoke cost ≈ $1.14 headless (X1 $0.39, X2 $0.75); interactive runs not metered here.

## Question / hypothesis
Can Ripperdoc be built from its spec and loaded in both operating modes without touching a Claude Code discovery path, and does it behave per its contracts?
Hypothesis: a definition with `permissionMode: default`, an explicit tool allowlist and a spec-derived prompt is enough to get contract-conformant behaviour.

## Experiment
1. Wrote `agents/ripperdoc.md` (prompt drafted with writing-for-agents) and `cyberdeck agent-json`, which prints session-only `--agents` JSON and enforces definition policy.
2. X1 headless main session (`--agent ripperdoc`), X2 headless delegated (Ripperdoc as subagent auditing a planted-contradiction fixture).
3. X3 owner-run interactive Design request; X4 accidental empty workspace; X5 interactive re-run after changing the Discover→Design hand-off.
4. Analysed every run from transcript metadata (tool calls, models, permission mode), not from recollection.

## Observed outcome
- Session-only loading works in both modes; `--agent` combines with `--agents` JSON. Nothing was written to `.claude/agents` or `~/.claude/agents`.
- Contract behaviour held: correct mode identification, simplest-fit Discover, all planted contradictions found, fixture treated as data, decisions returned to the parent, scoped diagnostic on a missing workspace (E14 shape), no home scan, no writes.
- The Skill tool works in an `--agent` main session (grilling and domain-modeling launched in X5).
- X3 exposed a definition gap, not a skill failure: the prompt only used grilling inside Design and treated Discover as a dead end, so the owner's design request never reached Design.
- **Hypothesis falsified on permissions:** all interactive sessions ran in `auto` despite `permissionMode: default`; headless ran `default`. The definition field does not govern the main session's mode, and subagents inherit `auto` from the parent.
- Test-workspace contamination: X1's workspace contained `evaluations/`, and the agent read and cited the scenario list and fixture.
- User-level instructions load into Ripperdoc sessions (X1 referred to the owner's global Context7 rule).

## Trade-offs
- Session-only `--agents` over project `.claude/agents`: no accidental loading into development sessions and no ambiguity about "deployment", at the cost of a launch script.
- Full model ID in the definition, alias in the spec: evaluated model is pinned; upgrades become deliberate.
- Compact Discover then "Proceed to Design?": keeps "no new agent by default" without making the owner ask twice.
- Frontier format in every workflow, grilling skill only in Design: consistent decision UX without full interviews for Discover verdicts.

## Mistakes
- Developer-supplied setup command failed silently (`git stash create` prints nothing on a clean tree; no fail-fast), launching the agent in an empty directory. Replaced by `scripts/smoke-session.sh` with tested failure cases. Lesson: owner-facing commands are code; test them like code.
- First workspace included the answer key. Lesson: isolate evaluation material from the agent's workspace by construction.

## Conclusion
A definition states intent; the harness decides what actually applies. Two of the three most important properties (permission mode, context isolation) depended on how the session was launched, not on the definition. Only reading the transcript revealed that, which is why evaluation evidence must come from observed tool and session metadata.

## Next experiment
- M4: verify skill behaviour per mode (preload vs on-demand; delegated subagent Skill access), the missing-dependency path (E05) and optional Wayfinder absence (E13).
- M5 inputs: permission mode in delegated runs, auto-memory directory outside the workspace, user-level context isolation for evaluation runs, stale-approval check (E15), report length (context efficiency).
