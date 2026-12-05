# M2 Standards — learning note
Date: 2026-12-05 | Harness: Claude Code 2.1.332 | Model: Claude Opus 5.5 (development session, not Ripperdoc) | Python 3.15.2 and 3.13.5, uv 0.12.2, PyYAML 6.0.4, pytest 9.2.0

## Question / hypothesis
Can the standards be made concrete enough that a deterministic tool enforces part of them, and does the Ripperdoc spec then express every standard?
Hypothesis: the standards were already decided; M2 is mostly transcription plus a validator.

## Experiment
1. Accepted ADR-0008 and hand-wrote a minimal uv project; tested on the two oldest/newest installed Pythons.
2. Ran a standards decision round (grilling format): capability level definitions and home, lifecycle regression, repeat runs, permissions table, approval records.
3. Wrote schema tests first, then the validator; confirmed red before green.
4. Deliberately broke six rules in the validator to check the tests can fail.
5. Compared the Ripperdoc spec's sections against the template and the agent-design standard.

## Observed outcome
- 37 tests pass on Python 3.15.2 and 3.13.5; 6/6 mutations caught. `cyberdeck validate specs/ripperdoc.md` PASSED (frontmatter only).
- The hypothesis was wrong: the standards were labels, not rules. L0–L5 had names but no definitions; lifecycle had stages but no entry evidence or regression rule; evaluation had no answer to model nondeterminism.
- The new regression rule fired twice inside the same milestone: adding the permissions table and restructuring the spec (with the Opus decision) each changed the contract and required design re-approval.
- Docs were ahead of the installed tool: uv docs showed `uv_build>=0.13.9,<0.14` while uv 0.12.2 is installed. Pinned to the installed minor instead of upgrading globally.
- PyYAML parses `2026-12-05` as a `date`, and silently keeps the last duplicate key. Both shaped the validator.
- The spec still failed the "fully expresses each standard" exit criterion after step 3 (no non-goals, provenance or ADR sections, no model rationale). Caught by checking the exit criterion literally rather than assuming.

## Trade-offs
- Python floor 3.13 instead of 3.12: a declared but untested floor is an unverified claim.
- Capability levels in their own standard, not permissions.md: keeps "capability ≠ permission" visible in the file layout.
- Repeat-3 only for permission/approval scenarios: confidence where a lucky pass is dangerous, without tripling all manual evaluation.
- Opus over Sonnet for Ripperdoc (owner decision): planning quality over cost; Sonnet comparison deferred to v0.2.
- Model alias in the spec, full ID pinned at deployment: aliases move silently, which would bypass the regression rule.

## Mistakes
- Assumed standards were settled before reading them as rules; would have encoded guesses into the validator without the step-2 round.
- Tests passing on first run were not evidence on their own; mutation checks were needed to show they could fail.

## Conclusion
A standard is only enforceable once it states entry evidence and consequences. Writing the validator forced that precision, and the regression rule immediately proved its worth by catching two contract changes that would otherwise have ridden on an older approval.

## Next experiment
- The approval record points at the revision *before* the commit that records it; the recording commit changes only the `approvals` line. A stale-approval check (E15) should verify that the spec at the approved revision matches the current spec except for `approvals`. Candidate for M5.
- M3: build the Ripperdoc source agent definition and load it in a controlled, project-local session in both operating modes.
