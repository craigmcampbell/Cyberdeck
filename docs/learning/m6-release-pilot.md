# M6 Release and pilot — learning note
Date: 2026-12-05 | Harness: Claude Code 2.1.332 | Ripperdoc 0.1.0 (claude-opus-5-5, definition sha256 e99ab7565f82)
Evidence: releases/ripperdoc-0.1.0.yaml, evaluations/ripperdoc/runs/2026-12-05-m6-release.md, specs/blackwall.md (approved 557bc8f), docs/backlog/ripperdoc-0.2.md. Pilot sessions were interactive under the owner's account; cost not measured.

## Question / hypothesis
Can Ripperdoc be released so that the installed artifact is provably the evaluated one, and is it useful on a real design task?
Hypothesis: installing the definition file is the release.

## Experiment
1. Recorded the launcher decision (ADR-0009) and glossary terms before building.
2. Built `cyberdeck install` / `rollback` (dry run by default; refuse on hash, model, spec, harness or approval mismatch) and `cyberdeck launch` (single source of the evaluated session rules), all tested against temporary repos and targets.
3. Wrote the release manifest, requested deployment approval with the exact diff, installed, verified the hash, and had the owner run one launch check.
4. Pilot: the owner designed Blackwall with Ripperdoc over two sessions (Rounds 1–8); I reviewed transcripts and files before the owner's design gate.

## Observed outcome
- Hypothesis wrong: the release is the definition **plus its launcher**, because the definition cannot carry permission rules. The manifest pins the definition; the launcher checks the installed copy against it before every start.
- Install verified (sha256 matches); post-install check passed with no prompts.
- Pilot: owner rated the questions good, ~33 minutes felt right, every web call prompted, smooth. Ripperdoc pushed back usefully (fine-grained "All repositories" token instead of a broad credential), found a real gap in its own launcher (all MCP servers load), and improved the repo-scope hook design (`onFailure: "block"`, hooks fail open by default).
- Ripperdoc's main miss: it presented the design gate while Q38 was still open; the owner closed it in a follow-up session.
- A flaky test (unquoted short hashes parsed as numbers by YAML) had been latent since M5; found while reviewing the pilot, fixed (12/12 runs pass).

## Trade-offs
- Deployment approval kept in the spec (existing field, single source) rather than the manifest; it names a commit, and the installer checks the manifest and definition at that commit.
- Backups outside the agents directory: a backup copy inside `~/.claude/agents/` could load as a second agent.
- Reopening a settled decision (Q28) through Ripperdoc instead of editing files myself: slower, but keeps the pilot evidence honest and tested recovery.

## Mistakes
- Initial test helper used the commit that recorded an approval instead of the approved revision; caught by the first test run.
- I proposed the hook without the fail-open caveat; Ripperdoc caught it. Review is not a substitute for checking the docs on load-bearing behaviour.

## Conclusion
Release engineering here is mostly about identity: every gate (evaluation, design approval, deployment approval, launch) points at the same hash, and every tool refuses when they diverge. The pilot showed Ripperdoc is useful as a design partner and honest about what it did not run; its weak spot is declaring done before the frontier is truly empty.

## Next experiment
M7 (pending owner go-ahead): Blackwall Build from the approved spec, starting with the repo-scope hook and its probes, since that is the control the permissions standard depends on. Ripperdoc 0.2 items stay in docs/backlog/ripperdoc-0.2.md until a Discover/Design pass.
