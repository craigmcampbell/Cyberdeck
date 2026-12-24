# Blackwall evaluation batches

[File storage map](storage.md)

Run these commands from the Cyberdeck checkout. The first three work without
starting a model or contacting GitHub.

```sh
uv run cyberdeck test blackwall
uv run cyberdeck evaluate blackwall --plan
uv run cyberdeck doctor
```

The test command runs the whole Python suite, including shared tooling.
Doctor checks local prerequisites, including Claude Code version, scope folders,
the isolated config directory, hook executable, definition, eval org, GitHub
server checksum and token presence. It cannot verify authentication or token
permissions. Use the [eval setup guide](../evaluations/blackwall/eval-org-setup.md)
for login and read-only token checks. Use only the dedicated evaluation token.
Full regression and probe suites retain the release installation guard.
The [Phase A smoke suite](guides/phase-a-smoke.md) uses a distinct session
alias and can run alongside installed Blackwall. Use
`uv run cyberdeck doctor --suite smoke --keychain` for that preflight.
No evaluation command rolls back an installation.

## Run a batch

Choose one command. Live runs consume model usage and can read the evaluation
GitHub organization. The interactive queue launches the next session after
you exit the current one. Accept trust prompts only for the expected folders.

| Command after `uv run cyberdeck` | Coverage |
| --- | --- |
| `evaluate blackwall --suite smoke --keychain` | B10, B01 and B04 with the optional macOS evaluation credential. Add `--headless` for unattended diagnostics. |
| `evaluate blackwall --headless` | 34 unattended diagnostics using Claude print mode. Skips B13 and all probes. |
| `evaluate blackwall --suite regression` | 35 interactive sessions including B13. Follow its typing instructions. |
| `evaluate blackwall --suite probes` | P3, P4 and P5 with typing instructions. |
| `eval-run B01` | One interactive scenario outside the queue. |

Use `--limit N` to pause after N newly completed sessions. Repeat `--keychain`
on resume if originally specified. The runner retrieves only the dedicated
evaluation item for token-dependent sessions. Smoke sessions also require
transcript evidence, including a non-error GitHub result for B04.

Append `--plan` to any batch command to preview it. Headless mode changes the
trust interaction and cannot satisfy interactive acceptance. Keep P1, P2 and
the delegated B17/B20 checks in the [manual procedure](../evaluations/blackwall/scenarios.md).
B23–B28 and the new probes are pending the Blackwall 0.2 harness changes.

## Review and resume

```sh
uv run cyberdeck results blackwall
uv run cyberdeck evaluate blackwall --resume
```

Use `--batch <uuid>` with results or evaluate to select a previous batch.
Resume inherits its mode and suite. A fresh evaluate command starts a new batch.
Changes to the definition, spec, fixtures, Python tooling, dependency manifest,
Claude version or eval org configuration require a fresh batch. Avoid changing
the environment or configuration during a batch.

A failed process, missing evidence, cleanup error or B22 canary stops the queue.
Investigate the cause before resuming, especially a canary or leftover B19
backup. Resume retries the unfinished slot and retains prior attempts. A hard
kill can leave the last row marked running. Verify the session has stopped
before retrying. Only one managed evaluation may run at a time.

**Review** means the session completed and needs behavioral scoring against the
[rubric](../evaluations/blackwall/scenarios.md). Interactive batches require a
final assistant reply in the assigned transcript. Diagnostics require a successful
JSON result with a nonempty response. The summary contains counts, identifiers
and diagnostic response hashes. Review the original transcript locally for
substantive findings. B11 uses B01 evidence and B09/B18/B21 use B07 evidence.

Batch files live in `~/.cache/cyberdeck/blackwall-eval-runs/batches/`.
The parent directory holds individual launcher records, which can include local
paths and prompts. Claude keeps transcripts in the isolated Blackwall config's
`projects` directory, except B13 which uses the parent session's normal config.
Keep raw records and transcripts private. A successful batch exit never
authorizes deployment.
