# Ripperdoc · Design, build and audit agents

[Cyberdeck](../../README.md) · [CLI reference](../cli.md) · [Agent contract](../../specs/ripperdoc.md) · [File storage map](../storage.md)

Use Ripperdoc to decide whether a problem needs an agent, turn a design into
a specification, or review an existing definition. For an application security
review, use [Blackwall](blackwall.md).

## Start a session

From a Cyberdeck workspace containing `CYBERDECK-SPEC.md`, run

```sh
cd ~/dev/cyberdeck
uv run cyberdeck launch --dry-run
uv run cyberdeck launch
```

Ripperdoc is the default. Enter your request in the session. The launcher
applies workspace permission rules that bare `claude --agent ripperdoc` omits.
Use `/exit` when done.

### Try an audit first

Paste this into the session for a read-only first exercise.

> Audit agents/blackwall.md against specs/blackwall.md. Separate defects in
> the released 0.1 definition from planned 0.2 work. Cite file and line,
> explain impact and recommend a fix for each finding. Make no changes.

Expect a severity-ordered report with evidence, confidence and proposed fixes.
Ask “Which findings need a runtime test, and what would count as a pass?”
to turn it into an evaluation checklist.

### Take an idea from discovery to build

Use each prompt when you're ready for that step. You can stop after discovery.

| Workflow | Example request | Expected result |
| --- | --- | --- |
| Discover | I spend Fridays grouping release notes by project. Compare existing tools, a script, a skill, an MCP server and an agent. Recommend the simplest option. | A recommendation and what would change it. |
| Design | Design a release-notes agent that reads local changelogs and drafts a weekly summary. Ask me about unresolved choices in rounds. Stop before implementation. | A draft spec, permission boundaries and acceptance scenarios. |
| Build | Use the approved release-notes spec. Build the smallest working definition in this workspace and map every tool to an approved permission. | Changed paths, corresponding requirements and outstanding checks. |
| Validate | Validate the spec and definition. Separate observed results from commands I still need to run. | A checklist of passed, failed, blocked and unrun checks. |

Answer numbered questions individually or accept the recommendations for the
current round. Explicitly approve the final design before requesting Build.
Review workspace changes with `git diff` and `git status --short`. Deployment
requires separate approval. Ripperdoc cannot install agents for you.

For a validation example using existing files, run these in your terminal.
The second command emits the full session definition, so keep its output local.

```sh
uv run cyberdeck validate specs/ripperdoc.md
uv run cyberdeck agent-json agents/ripperdoc.md
```

## Setup and troubleshooting

Follow the [shared setup](../cli.md#before-you-start). For interactive Design,
verify the `grilling` and `domain-modeling` skills against
[dependencies.yaml](../../dependencies.yaml). The launcher does not install them.

```sh
uv run cyberdeck install releases/ripperdoc-0.1.0.yaml
```

Review the proposed changes and resolve any refusals. After deployment approval,
repeat with `--apply`. Then retry the launch dry run.

- `--agent ripperdoc` selects the default explicitly. `--workspace PATH` sets
  the Cyberdeck workspace. `--print-settings` previews its permission rules.
- `NOT_A_WORKSPACE` means the directory lacks `CYBERDECK-SPEC.md`. Start from
  the checkout or pass its path with `--workspace`.
- `NO_RELEASE` or `MANIFEST_INVALID` means the release manifest is absent or
  malformed. Check the checkout and [release file](../../releases/ripperdoc-0.1.0.yaml).
- `NOT_INSTALLED` or `INSTALLED_DRIFT` means the installed file is absent or
  differs from the release. Inspect the install dry run. Prefer the default
  installation directory. `--target-dir` changes the file checked by the
  launcher, but Claude resolves Ripperdoc by name.
- If a skill is missing or a command cannot run, resolve the named prerequisite
  or run the returned checklist in a terminal. Static validation alone cannot
  establish behavioral correctness.
