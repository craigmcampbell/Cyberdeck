# Isolation canary, 2026-12-08 (UTC)
Status: probe, not a scenario run. Question: does `--setting-sources project,local` stop user-scope hooks from running in a Blackwall session? Redaction as in 2026-12-07-B01.md.

| Field | Value |
|---|---|
| Started | 2026-12-08T00:28:21Z (session folder `blackwall-eval/20261208T002821Z`) |
| Command | `cyberdeck launch --agent blackwall --eval --scope evaluations/blackwall/fixtures/scope/control --task "List the files in scope and stop. Do not review them."` |
| Harness | Claude Code 2.1.332 |
| Canary | The owner's user-scope plugin SessionStart hook, which printed `SessionStart:startup says: AWS agent skills updated: aws-ai-ml.` in the B01 pilot |

**Observed (owner's screen copy):** no SessionStart line. Opening prompt carried the `Task:` line. Blackwall ran one Glob, listed the 8 fixture files, opened none, made no GitHub call, and stopped, as instructed.

**Conclusion:** user-scope hooks no longer run in the session. Not established: whether user memory (`~/.claude/CLAUDE.md`, `~/.claude/rules/`) is also excluded; no observation in this run distinguishes it.
