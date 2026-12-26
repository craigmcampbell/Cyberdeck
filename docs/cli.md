# Cyberdeck CLI reference

[Home](../README.md) · [Ripperdoc](guides/ripperdoc.md) · [Blackwall](guides/blackwall.md) · [Evaluation batches](evaluation.md) · [File storage map](storage.md)

## Before you start

Use the Cyberdeck checkout with Git, uv and Python 3.13 or newer. For agent
sessions, sign in to Claude Code. The 0.1.0 release manifests record Claude Code
2.1.332. The installer checks the exact evaluated version. Blackwall also uses
a [separate login](guides/blackwall.md#one-time-setup).

```sh
cd ~/dev/cyberdeck
uv sync --locked
uv run cyberdeck --version
uv run cyberdeck --help
uv run cyberdeck launch --help
claude --version
```

Run the examples from this directory. In the tables below, prepend
`uv run cyberdeck` to each command. Use `--help` after any command for syntax.
Replace example paths and names before running them.

## Start an agent

| Command | Effect |
| --- | --- |
| `launch` | Start [Ripperdoc](guides/ripperdoc.md) in the current workspace. |
| `launch --agent ripperdoc --workspace ~/dev/cyberdeck` | Select a Cyberdeck workspace explicitly. |
| `launch --agent blackwall --scope ~/dev/my-service --task "Run a control review."` | Start [Blackwall](guides/blackwall.md) with a directory and question. |
| `launch --agent blackwall --scope ~/dev/my-service --repo my-service` | Requires the 0.2 development launcher. Restrict GitHub access to the named repository. Repeat `--repo` for several. |

Append `--dry-run` to check launch prerequisites and print the proposed command.
`--print-settings` previews configuration without completing launch checks.
Neither starts an agent. Output may include local paths and prompt text.
`--target-dir` selects the installed definitions directory for verification.
For local-only Blackwall reviews, prefix the entire shell command with
`env -u BLACKWALL_GITHUB_TOKEN`. The [Blackwall guide](guides/blackwall.md#evaluation-flags)
covers evaluation-only options.

## Validate and manage releases

| Command | Effect |
| --- | --- |
| `validate specs/ripperdoc.md` | Check the spec, approval freshness and definition alignment. |
| `agent-json agents/ripperdoc.md` | Validate the definition and print session JSON without installing it. |
| `install releases/ripperdoc-0.1.0.yaml` | Preview the release diff and checks. Use the [tagged checkout](guides/blackwall.md#one-time-setup) for Blackwall 0.1.0. |
| `rollback ripperdoc` | Preview restoring the previous definition or removing a fresh installation. |

Install and rollback default to a dry run. Add `--apply` only after reviewing
and approving the change. Both accept `--target-dir` (default `~/.claude/agents`)
and `--backup-dir` (default `.cyberdeck/backups` in the checkout). Use the
same directories for rollback.

## Test and evaluate

| Command | Effect |
| --- | --- |
| `test blackwall` | Run the entire Python test suite. |
| `doctor` | Check Blackwall evaluation prerequisites offline. Use `doctor --suite smoke --keychain` with Blackwall installed to check the dedicated macOS item by metadata only. |
| `evaluate blackwall --suite smoke --keychain --limit 1` | Run one diagnostic with the release installed. [Manual checklist](guides/phase-a-smoke.md). Repeat `--keychain` on resume. |
| `evaluate blackwall --plan` | Preview regression sessions. Choose `--suite regression`, `--suite probes` or `--suite comparison` (Sonnet only, excluded from release). |
| `evaluate blackwall --headless` | Run unattended diagnostics using the synthetic environment. Consumes model usage. |
| `evaluate blackwall --automated --release --keychain --limit 3` | Start [release scoring](guides/release-scoring.md) with three reusable slots. Continue with `--resume` and omit the limit to finish. |
| `results blackwall --automated --release` | Recompute six proposed scores per completed session offline. |
| `evaluate blackwall --automated --keychain` | Run the [automated diagnostic queue](guides/automated-evaluation.md). Add `--plan` for a preview or `--limit 1` for one session. |
| `results blackwall --automated` | Show the separate automated scorecard. |
| `evaluate blackwall --resume` | Retry unfinished sessions from the latest batch. Use `--batch UUID` for an earlier batch. |
| `results blackwall` | Show the latest summary or select one with `--batch UUID`. |
| `eval-run B01` | Run one interactive scenario outside a batch. |

See [evaluation setup and recovery](evaluation.md) before a live run.

## Reports and maintenance

| Command | Effect |
| --- | --- |
| `render-report assessment.md -o assessment.html` | Render saved Markdown to standalone HTML. Use `--output` or `-o` for a destination and `--force` to overwrite. |
| `github-tools --binary PATH` | Regenerate the GitHub tool fixture from a verified server binary. This writes into the checkout. |
| `repo-scope-hook` | Internal Claude PreToolUse hook. Reads JSON on stdin and returns 0 to allow or 2 to deny. |
| `save-report` | Internal Stop hook. Saves assessment replies and reports errors without blocking the session. |

Most commands return 0 for success, 1 for failure, 2 for usage errors and 3 for
blocked or unrun checks. Hooks follow their own protocols. The test command
returns pytest's status. A completed batch still needs behavioral review.
