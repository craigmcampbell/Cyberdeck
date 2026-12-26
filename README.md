# Cyberdeck
Personal agents for Claude Code. Run these examples from the Cyberdeck checkout.

| I want to… | Start here |
| --- | --- |
| Review an application's code, design or scanner report | [Blackwall walkthrough](docs/guides/blackwall.md) |
| Design, build or audit an agent | [Ripperdoc walkthrough](docs/guides/ripperdoc.md) |
| Locate reports, transcripts, configuration and backups | [File storage map](docs/storage.md) |
| Find a command, flag or installation step | [CLI reference](docs/cli.md) |
| Test Blackwall or resume a batch | [Evaluation guide](docs/evaluation.md) |

## Quick start

After [setup](docs/cli.md#before-you-start) and installation, launch Ripperdoc
with `uv run cyberdeck launch`. Try asking “Audit agents/blackwall.md against
its spec. Cite each finding and make no changes.”

For a Blackwall review of the included sample without GitHub access, run

```sh
env -u BLACKWALL_GITHUB_TOKEN uv run cyberdeck launch --agent blackwall \
  --scope evaluations/blackwall/fixtures/scope/control \
  --task "Run a control review. Cite the evidence for each finding."
```

## Status
- Design baseline confirmed by the owner on 2026-12-05 (revision 29e5a79).
- Milestones M1–M6 complete; Ripperdoc **0.1.0 released** 2026-12-05 (installed to ~/.claude/agents/; start it with `cyberdeck launch`). Blackwall **0.2.0 released**. See the [review guide](docs/guides/blackwall.md). See IMPLEMENTATION.md.
- Tooling: `uv run cyberdeck validate specs/<agent>.md` (spec schema, approval freshness, definition alignment), `uv run cyberdeck agent-json agents/<agent>.md` (definition syntax and policy), `uv run pytest`.
- Smoke test before installation: `scripts/smoke-session.sh [--canary]` (disposable workspace, session-only agent, launcher rules).

## Blackwall evaluation workflow

Start with the [Phase A manual smoke test](docs/guides/phase-a-smoke.md)
to check interactive sessions, unattended runs and resume with Blackwall installed.

Preview the queue with `uv run cyberdeck evaluate blackwall --plan`. Run the local
test suite with `uv run cyberdeck test blackwall`. Neither command launches a model.
See the [evaluation guide](docs/evaluation.md) for prerequisites, unattended
diagnostics, interactive acceptance, and recovering interrupted runs.

## Install, launch, roll back
Releases are described by `releases/<agent>-<version>.yaml`: the evaluated definition hash and model, the approved spec revision, the evaluation of record and the evaluated Claude Code version.
1. `uv run cyberdeck install releases/ripperdoc-0.1.0.yaml`: dry run; shows the diff and every refusal. It refuses a definition or model other than the evaluated one, a different Claude Code version, or a missing or stale deployment approval (`approvals.deployment` in the spec).
2. `uv run cyberdeck install releases/ripperdoc-0.1.0.yaml --apply`: backs up any existing `~/.claude/agents/ripperdoc.md` to `.cyberdeck/backups/`, installs, verifies the hash.
3. `uv run --project ~/dev/cyberdeck cyberdeck launch` from the Cyberdeck workspace: the supported way to start Ripperdoc (ADR-0009). It checks the installed copy against the release and applies the evaluated permission rules. Bare `claude --agent ripperdoc` is not supported: it runs without those rules.
4. `uv run cyberdeck rollback ripperdoc` (dry run), then `--apply`: restores the previous copy, or removes a fresh install.

Installing also makes Ripperdoc available as a subagent in other projects; outside a Cyberdeck workspace it stops with a diagnostic (scenario E14).

## Developer reading order
1. CLAUDE.md: development rules for working in this repo.
2. CYBERDECK-SPEC.md, specs/ripperdoc.md: platform and agent contracts.
3. GLOSSARY.md and docs/adr/: shared language and consequential decisions.
4. IMPLEMENTATION.md: milestones; work on the current one only.
5. dependencies.yaml: pinned upstream skills and observed runtime versions.
6. docs/learning/: one note per milestone.

## Design workflow
Run `/grill-with-docs` (recommended), or `/grilling` then `/domain-modeling`, from this workspace. Skills come from mattpocock/skills at the revision pinned in dependencies.yaml; they are not vendored or edited here.
