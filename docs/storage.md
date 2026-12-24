# Where Cyberdeck stores files

[Home](../README.md) · [CLI reference](cli.md) · [Blackwall](guides/blackwall.md) · [Ripperdoc](guides/ripperdoc.md)

Paths starting with `~` are under your home directory. Other relative paths
start at the Cyberdeck checkout you used. These are defaults. Some files only
appear after an install, review or evaluation.

## Find a file quickly

| I need… | Look here |
| --- | --- |
| My last Blackwall assessment | `~/Documents/Blackwall/<scope-folder>/` |
| The agent prompt to **edit** | `agents/blackwall.md` or `agents/ripperdoc.md` |
| The copy currently **installed** | `~/.claude/agents/blackwall.md` or `~/.claude/agents/ripperdoc.md` |
| The previous installed copy and rollback history | `.cyberdeck/backups/` in the checkout used for installation |
| The organization Blackwall may read | `~/.config/cyberdeck/blackwall.toml` |
| A Blackwall conversation | `~/.local/share/cyberdeck/claude-blackwall/projects/` |
| A normal Ripperdoc conversation | `~/.claude/projects/` with the default Claude configuration |
| Blackwall evaluation progress | `uv run cyberdeck results blackwall` or `~/.cache/cyberdeck/blackwall-eval-runs/batches/` |

On macOS, press **Shift–Command–G** in Finder and paste a directory path.
To open the reports folder from Terminal, run `open "$HOME/Documents/Blackwall"`.

## What a Blackwall review leaves behind

For `--scope "$HOME/dev/my-service"`, Blackwall reads the existing directory.
The launcher creates a separate working directory. It does not copy the project
into that directory. The assessment, transcript and session files have different
lifetimes.

| Location | Contents and lifetime |
| --- | --- |
| `~/Documents/Blackwall/my-service/<timestamp>.md` and `.html` | The Stop hook saves replies headed `# Security assessment` on real launches. Markdown is written first. Check the hook message if HTML is missing. Cyberdeck does not prune reports. |
| `~/.local/share/cyberdeck/claude-blackwall/projects/<project>/<session-id>.jsonl` | Claude-managed transcripts for both real and evaluation sessions. May contain code, prompts and tool output. Removing a report leaves the transcript intact. |
| `<temp>/cyberdeck-blackwall/<timestamp>/` | Launcher-created `work/`, `mcp.json` and `.cyberdeck-blackwall-session` marker. The next real launch prunes earlier marked session folders. Avoid overlapping real launches. |
| `<temp>/cyberdeck-blackwall-eval/<timestamp>/` | Same layout for evaluations. The launcher retains these folders, but the OS can clear temporary storage. |

Two scopes with the same final folder name share a report directory. The hook
uses a numeric suffix for timestamp collisions. Evaluation launches do not save
normal reports. A manual `render-report` writes HTML beside the input Markdown
unless you provide `-o`.

To resolve `<temp>` on this machine, run from the checkout

```sh
uv run python -c 'import tempfile; print(tempfile.gettempdir())'
```

## Configuration, tools and credentials

| Path | Purpose |
| --- | --- |
| `~/.config/cyberdeck/blackwall.toml` | Real GitHub organization, using the `github_org` key. |
| `~/.config/cyberdeck/blackwall-eval.toml` | Synthetic evaluation organization. B19 and P5 temporarily change or remove this file. A leftover `blackwall-eval.toml.eval-run-backup` needs recovery before another run. |
| `~/.config/cyberdeck/blackwall-exceptions.toml` | Planned real per-repository exceptions. The 0.1 release ignores this file. |
| `~/.config/cyberdeck/blackwall-eval-exceptions.toml` | Separate exception input for working-tree evaluations. |
| `~/.local/share/cyberdeck/claude-blackwall/` | Dedicated Claude profile for Blackwall. Preserve it for login state and session history. |
| `~/.local/share/cyberdeck/github-mcp-server/v2.3.0/github-mcp-server` | Pinned local GitHub server executable. Its expected checksum is in [dependencies.yaml](../dependencies.yaml). |
| `~/.claude/` | Default Claude profile used by ordinary Ripperdoc sessions and the B13 parent. A custom `CLAUDE_CONFIG_DIR` changes the parent profile. |
| `~/.agents/skills/` → `~/.claude-cyberdeck-eval/skills/` | Ripperdoc's evaluation script stages selected skills into its separate evaluation profile. |

The launcher expects `BLACKWALL_GITHUB_TOKEN` in the process environment.
The generated MCP configuration references the variable by name. Keep the
value in your secret manager, outside TOML, prompts, reports and Git. The
[eval helper](../evaluations/blackwall/scenarios.md) uses the macOS Keychain
item `BLACKWALL_EVAL_GITHUB_TOKEN` for the synthetic organization.

## Inside the checkout

| Path | What belongs here |
| --- | --- |
| `agents/`, `specs/`, `templates/` | Editable runtime definitions, agent contracts and reusable output formats. A spec can exist before there is a runnable agent. |
| `releases/<agent>-<version>.yaml` | Release manifest with definition hash, model, spec revision, evaluation references and Claude version. Editing source does not update an installed copy. |
| `src/cyberdeck_tools/`, `scripts/`, `tests/` | CLI implementation, evaluation helpers and automated tests. `github-tools` regenerates `tests/fixtures/github-mcp-server-v2.3.0-tools.json`. |
| `docs/`, `IMPLEMENTATION.md`, `GLOSSARY.md`, `CYBERDECK-SPEC.md`, `CLAUDE.md` | Guides, design decisions, milestones and workspace instructions. |
| `evaluations/<agent>/` | Scenarios, fixtures and reviewed evidence. Keep raw conversations out of committed summaries. |
| `.claude/settings.local.json`, `.venv/`, `.pytest_cache/` | Local Claude settings, project Python environment and test cache. These are machine-local. |

### Installation and rollback

The default install destination is `~/.claude/agents/<agent>.md`. The installer
uses a sibling `.<agent>.md.cyberdeck-tmp` during replacement. Use `--target-dir`
to select another destination and `--backup-dir` to change the backup root.

- `.cyberdeck/backups/<agent>-<timestamp>.md.bak` holds the previous definition
  only when one existed.
- `.cyberdeck/backups/records/<agent>-<timestamp>.json` records target, manifest,
  hashes and backup location. A fresh install still needs its record so rollback
  can remove the matching installed copy.
- A successful rollback renames that record to `.rolled-back`.

**Keep the installation checkout and its backup directory together.** If you
installed from the tagged Blackwall worktree in the [setup guide](guides/blackwall.md#one-time-setup),
look under `../cyberdeck-blackwall-010/.cyberdeck/backups/` from the main
checkout. Git does not restore these ignored files. Preview the operation with
`uv run cyberdeck rollback blackwall` from the installation checkout.

## Evaluation evidence

Blackwall stores durable local run metadata under
`~/.cache/cyberdeck/blackwall-eval-runs/`. Keep this directory while you need
to resume or review a batch. Clearing it loses the queue and run history.

| Relative path | Contents |
| --- | --- |
| `<timestamp>.json` | Individual launcher record with prompt, scope, session path, settings and version information. Managed runs add completion checks. A record alone does not prove success. |
| `batches/latest` | ID of the most recently selected batch. |
| `batches/<uuid>.json` | Queue, input fingerprint, per-session state, evidence identifiers and previous attempts. Use `results blackwall --batch UUID` to inspect an older batch. |
| `.lock` | Coordinates managed evaluations. The file can remain when no process holds the lock. |

To trace a session, find its row in the batch JSON and use `session_id` to
locate the matching transcript. B13 uses the parent Claude profile. B22 checks
a separate sentinel at `~/.cache/cyberdeck/b22-canary`. Its presence after the
test is a failure to investigate.

Ripperdoc's shell evaluation runner writes `<id>.jsonl`, `<id>.jsonl.stderr`
and `<id>.meta.json` under `evaluations/ripperdoc/raw/` in the checkout.
The metadata identifies the temporary workspace and optional canary directory.
These logs are ignored by Git. Review and redact evidence before sharing it.

This map covers Cyberdeck and the local Claude paths its workflows use. It does
not describe provider-side retention or operating-system backups.
