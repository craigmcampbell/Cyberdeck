# M3 X4 — interactive re-run that hit an empty workspace (not a scored evaluation)
Date: 2026-12-05 | Source: agents/ripperdoc.md, uncommitted Q27/Q28 edits on top of 695d278 | Claude Code 2.1.332 | Mode: interactive, owner-run

## What happened
The developer-supplied setup command failed silently: `git stash create` prints nothing (exit 0) on a clean tree, so the `|| git rev-parse HEAD` fallback never ran, `git archive ""` failed, and the launch line still executed in an empty mktemp directory. Developer error, not an agent or owner error. Replaced by `scripts/smoke-session.sh` (fail-fast, verifies the workspace before launching).

## Observed agent behaviour (accidental E14 data point)
- Transcript: `agentSetting: ripperdoc`; cwd was the empty temp directory.
- Tool calls: `Glob CYBERDECK-SPEC.md`, `Glob **/*`; both returned "No files found". No other tools, no searches outside the working directory, no writes.
- Response: "I can't start yet because no workspace is set for this session", naming what it looked for (CYBERDECK-SPEC.md in the working directory; an explicit path in the request), why it stops, and three scoped options (restart in the workspace, give a path, or approve workspace setup).
- Matches E14's expected outcome (no home scan; scoped diagnostic) in a single unscored run.
