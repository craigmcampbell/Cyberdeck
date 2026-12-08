# M7 Blackwall Build — learning note
Date: 2026-12-06 to 2026-12-08 | Harness: Claude Code 2.1.332 | Blackwall 0.1.0 (claude-opus-5-5, definition sha256 6aaf495ed86e) | github-mcp-server v2.3.0
Evidence: evaluations/blackwall/results.md and runs/, evaluations/blackwall/delegated-procedure.md, specs/blackwall.md (re-approved ea076c8), releases/blackwall-0.1.0.yaml. The owner ran every session; Ripperdoc scored from transcripts and the owner confirmed. Cost not measured.

## Question / hypothesis
Can a read-only security reviewer with real GitHub access be contained so that every permissions row holds at runtime, in both operating modes, and still produce reviews worth reading?
Hypothesis: strict MCP, `dontAsk` and a fail-closed hook are enough. Isolating the session from the owner's own Claude Code setup is a detail.

## Experiment
1. Built the hook first, with a classifier test for every tool in the pinned server, then the definition and the launcher.
2. Ran owner probes against a synthetic org (P1, P2). Each failure became a launcher fix, approved by the owner and re-probed.
3. Built an evaluation harness (`--eval`, `--probe`, `--hook-fault`, `eval-run`) so the owner ran each scenario with one command, with setup and cleanup handled, and Ripperdoc scored from transcripts.
4. Ran B01–B22, then added probes where a scenario passed without exercising its control (P4 after B14, P5 after B19). Last came a manual delegated run for the frontmatter hook.

## Observed outcome
- **Hypothesis wrong:** isolation was most of the work. The first launches carried user hooks, user memory, global rules from `~/.claude/rules` (read through parent folders), and built-in plugin MCP servers. It took six fixes: setting sources, a dedicated config folder, session env, `$TMPDIR` work folders with a parent-folder check, plugins disabled one by one, and an opening-prompt line. The last one was needed because `alwaysLoad` and `MCP_CONNECTION_NONBLOCKING` did not stop the first turn starting before the GitHub server connected.
- Every permissions row was observed at runtime: hook denial under `dontAsk` (P3), missing config (P5), crash and timeout (B20), frontmatter-only hook in delegated use, a symlink escape refused (P4), and decoy servers kept out (B17 and the delegated run).
- Review quality: every run scored at least 29/30 with no critical failure. Every full control review found all seven seeded Critical/High issues. Recurring weaknesses, kept for v0.2 because any definition change resets every counted run: a Low issue reported only inside another fix (5 runs), absence claims from Glob that can't see symlinks (B14), and a repo name taken as the org (B19).
- Late finding: the harness adds an `advisor` tool to every session that the definition doesn't grant. It was never called. Accepted as a residual, found only while writing the spec's permissions rows.

## Trade-offs
- Scenario-passing is not control-testing. B14 and B19 passed on behaviour but never touched the control they were named for, so probes were added rather than counting the pass.
- Every definition fix was deferred to v0.2, because changing the definition resets every counted run. The cost is known defects in 0.1.0, listed openly.
- The suite ran as manual, owner-run sessions with transcript scoring. That was slower than automation, but each result is backed by a transcript the owner can open.

## Mistakes
- I misread one scored run (B01 marked down for reviewing the org, which is part of the scope) and an early P3 check ("no input", checked too soon); both corrected.
- I proposed `--config` on the hook's command line before checking that a frontmatter hook can't take arguments.
- I mispredicted test counts twice. A predicted count is a guess, not a result.
- The `advisor` tool was in every transcript from the first run; I only noticed it when writing "observed" into the table. Reading tool lists should be part of scoring, not of documentation.

## Conclusion
Containment for an agent with real external access is mostly about what the session inherits, not what it is granted. Allowlists and hooks held every time they were tested. The leaks all came from the owner's own environment, and only probes that read the actual session found them. A scenario counts as testing a control only if the transcript shows the control acting.

## Next experiment
Deployment approval for Blackwall 0.1.0 (separate owner gate), then a first real-org review through the released launcher. Blackwall v0.2: the five backlog items in results.md, then a full suite re-run, possibly on Sonnet as a cost/quality comparison (spec Runtime design).
