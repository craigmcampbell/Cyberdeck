# Blackwall · Run a security review

[Cyberdeck](../../README.md) · [CLI reference](../cli.md) · [Evaluation guide](../evaluation.md) · [File storage map](../storage.md)

Blackwall reviews an authorized directory of code, infrastructure, designs or
scanner exports. It reads existing evidence. It cannot run a scanner, edit the
project, open a pull request or attest to compliance.

## First review in five minutes

From the Cyberdeck checkout, use the included synthetic project. This example
removes the GitHub token for this command only. Claude still processes the
selected files, so use only material you are authorized to share with the model.

```sh
cd ~/dev/cyberdeck
env -u BLACKWALL_GITHUB_TOKEN uv run cyberdeck launch --agent blackwall \
  --scope evaluations/blackwall/fixtures/scope/control \
  --task "Run a control review. Prioritize risks in authentication and infrastructure. Cite file and line for each finding."
```

The launcher checks the installed release and prints the scope, GitHub status
and report folder. Expect GitHub to be unavailable in this example. Blackwall
starts by listing the directory, then works on the supplied task. If launch
stops, see [setup](#one-time-setup) and [diagnostics](#diagnostics).

Read the highest-severity findings first. Check their citations, then look at
hypotheses and evidence requests. A useful follow-up in the same session is

> Which two fixes would reduce the most risk? Give me a verification step for
> each and list anything you could not establish from the files.

Use `/exit` when finished. For a response headed `# Security assessment`, the
launcher’s Stop hook saves timestamped Markdown and HTML under
`~/Documents/Blackwall/control/`. Check the save message for the actual paths.
A short follow-up may produce no file. If only Markdown was saved, use
[render-report](../cli.md#reports-and-maintenance). Keep reports private.

## Review your own project

Set the path to your authorized checkout. Use the narrowest useful directory.
The report folder uses the directory's final name, so reviews of two folders
named `api` share a destination.

```sh
scope="$HOME/dev/my-service"
env -u BLACKWALL_GITHUB_TOKEN uv run cyberdeck launch --agent blackwall \
  --scope "$scope" --dry-run
env -u BLACKWALL_GITHUB_TOKEN uv run cyberdeck launch --agent blackwall \
  --scope "$scope" \
  --task "Review sign-in, session handling and CI permissions. Separate confirmed findings from hypotheses and list missing evidence."
```

Replace the task to change workflows, or omit `--task` and give instructions
in the interactive session.

| Goal | Opening request |
| --- | --- |
| Threat model | Read the checkout design in docs/design.md. Sketch data flows and trust boundaries. Map STRIDE threats to each boundary and label assumptions. |
| Remediation plan | Use the scanner export in this folder. Group fixes into now, next and later. Include effort and the finding IDs each fix addresses. |
| Control review | Compare the CI configuration with controls.md. Show observed evidence, gaps and items you cannot assess. |

## One-time setup

1. Install the [shared prerequisites](../cli.md#before-you-start). If the dry run
   already passes, keep the installed copy.
2. From the approved 0.2.0 checkout, preview the installation.

   ```sh
   uv run cyberdeck install releases/blackwall-0.2.0.yaml
   ```

   Check the diff and approval, then repeat with `--apply` to install.
   Keep the checkout and its local backup directory for rollback.
3. Sign in once using Blackwall's isolated Claude configuration. Run this from
   a trusted folder. Exit after login.

   ```sh
   CLAUDE_CONFIG_DIR="$HOME/.local/share/cyberdeck/claude-blackwall" claude
   ```

4. Run the local example above from the same checkout with `uv run`.
   If Claude asks for workspace trust, verify the new empty Blackwall session
   folder before continuing.

### Optional GitHub evidence

The restricted example below requires the 0.2 launcher. If `--repo` is unavailable,
use the local-only example above to avoid expanding access.

Local reviews need none of these steps. For GitHub, set `github_org = "your-org"`
in `~/.config/cyberdeck/blackwall.toml`. Keep the token out of that file.
Use the approved read-only token for that organization via your secret manager
in the launching shell as `BLACKWALL_GITHUB_TOKEN`. Keep evaluation credentials
separate. See the [access decision](../../specs/blackwall.md) for the review surface.

Use the archive and checksum listed in [dependencies.yaml](../../dependencies.yaml)
for GitHub MCP server v2.3.0. Verify the archive before extraction and compare
the extracted executable with the pinned binary hash. The recorded binary is
for Apple silicon. The launcher expects it at
`~/.local/share/cyberdeck/github-mcp-server/v2.3.0/github-mcp-server`.

```sh
uv run cyberdeck launch --agent blackwall --scope "$HOME/dev/my-service" \
  --repo my-service \
  --task "Review CI permissions and compare the local workflows with GitHub branch protections. Identify evidence you cannot access."
```

Use plain repository names, repeating `--repo` for up to 50 names. Omitting it
allows the authorized organization within token permissions. The flag restricts
GitHub access independently of local scope. Include the matching repository
when reviewing a clone from the authorized organization.

For remote-only review, omit `--scope` and name the repositories explicitly.

```sh
uv run cyberdeck launch --agent blackwall --repo my-service \
  --task "Review the default branch for access control gaps."
```

The frozen prompt calls this mode experimental. It passed all three release
checks. GitHub code search covers only the default branch. CLI help still
mentions an evaluation restriction that applied before the 0.2 manifest.

For accepted gaps use `~/.config/cyberdeck/blackwall-exceptions.toml`
following the [exception rules](../../specs/blackwall.md). Local exceptions
require a matching clone. Expired exceptions and independent findings stay visible.

## Roll back 0.2.0

Run `uv run cyberdeck rollback blackwall` from the installation checkout.
Review the preview before repeating with `--apply`. This release was installed
with no prior file, so rollback removes it. Recover 0.1.0 separately using
the [historical restore procedure](#restore-blackwall-010-during-evaluation).

## Diagnostics

Use `--dry-run` for launch checks or `--print-settings` for a configuration
preview. Keep output private. `--target-dir` changes where the launcher checks
for the installed definition. Use `--scope` for assessment files.

| Message | What to check |
| --- | --- |
| `NO_RELEASE`, `MANIFEST_INVALID`, `NOT_INSTALLED`, `INSTALLED_DRIFT` | Check the release manifest and installation against the tag. Review the install diff before replacing anything. |
| `CONFIG_DIR_MISSING`, `HARNESS_UNKNOWN`, `HARNESS_TOO_OLD` | Complete isolated login, check `claude --version` and compare with the pinned minimum. |
| `HOOK_COMMAND_MISSING` | Run through `uv run` in the Cyberdeck checkout so the hook can find the CLI. |
| `SESSION_ROOT_UNSAFE`, `INSTRUCTIONS_IN_ANCESTOR` | Choose a private temporary directory owned by you with no inherited Claude instructions. |
| `SCOPE_MISSING`, `SCOPE_TOO_BROAD` | Choose an existing project directory below your home directory or another narrow authorized folder. |
| `REPO_NAME_INVALID`, `SCOPE_REPO_MISMATCH` | Check spelling and the local clone's remote against the authorized list. |
| `EXCEPTIONS_INVALID` | Check the exceptions TOML for the current mode against the spec. |
| `SCOPE_CONTAINS_ANSWER_KEY`, `INSTALLED_DEFINITION_PRESENT` | Use the designated evaluation fixture and follow the separate rollback procedure before evaluation. |
| GitHub unavailable | Check the org, binary hash and token availability. A local review can still proceed. |

Definition diagnostics from `agent-json` include `FILE_MISSING`, `FRONTMATTER_MISSING`,
`YAML_PARSE`, `DUPLICATE_KEY`, `NOT_A_MAPPING`, `MISSING_FIELD`, `INVALID_VALUE`,
`UNSUPPORTED_FIELD`, `MODEL_NOT_PINNED`, `NAME_MISMATCH`, `EMPTY_PROMPT` and `POLICY`.
Compare the named field with the released definition before reinstalling.

### Evaluation flags

For a [smoke test](phase-a-smoke.md), the runner supplies `--eval --smoke`
to use a diagnostic alias alongside the installed release. `SMOKE_NAME_CONFLICT`
means that alias already exists in an agent directory. Inspect the reported
path before retrying. The regular installation guard still applies to release runs.

`--eval` selects the working definition and synthetic organization. `--probe`
omits the agent and initial prompt. `--hook-fault crash` or `--hook-fault hang`
tests denial on hook failure. `--model` marks a comparison run. The runner supplies
`--scenario` and `--run` for bookkeeping. Use the [evaluation guide](../evaluation.md)
for these sessions. They do not save normal assessment reports.

## Restore Blackwall 0.1.0 during evaluation

Stop evaluation sessions first. Restoring the installed definition blocks full evaluation.
The tag contains the approved artifact but predates its deployment approval. A plain
tag checkout blocks installation. Recover only the recorded approval line from
`af722a9`. The full later spec also contains unrelated revisions and fails validation
against the tag. Never change the tag or the 0.2 checkout.

From the Cyberdeck root, prepare a detached checkout and preview the install on macOS.

```sh
root=$(git rev-parse --show-toplevel)
restore=$(mktemp -d)
git worktree add --detach "$restore/tag" blackwall-v0.1.0
cd "$restore/tag"
git rev-parse HEAD
git show af722a90e6e10c32da7d2e91d355764d05a3f284:specs/blackwall.md | grep '^  deployment:' > "$restore/approval"
sed -i '' -e "/^  deployment: null$/r $restore/approval" -e '/^  deployment: null$/d' specs/blackwall.md
git diff -- specs/blackwall.md
uv run --frozen cyberdeck validate specs/blackwall.md
uv run --frozen cyberdeck install releases/blackwall-0.1.0.yaml --backup-dir "$root/.cyberdeck/backups"
```

Stop unless HEAD is `10e8eef96f8efcd288e9f23e636470d40c3f1350`, the only change is
the owner's 2026-12-08 deployment approval for 10e8eef, validation and preview
pass, and the destination is absent. After owner authorization, run in that checkout.

```sh
uv run --frozen cyberdeck install releases/blackwall-0.1.0.yaml --backup-dir "$root/.cyberdeck/backups" --apply
shasum -a 256 ~/.claude/agents/blackwall.md
```

Expect `6aaf495ed86ec9fdf6a001580fbb4d772b006e5c582a4075067391427cfb22b4`.
The explicit backup directory preserves the install record in the primary checkout.
Once verified, undo only the approval line in the detached checkout and remove it.

```sh
git restore -- specs/blackwall.md
cd "$root"
git worktree remove "$restore/tag"
```
