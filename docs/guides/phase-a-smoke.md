# Phase A manual validation

[Evaluation guide](../evaluation.md) · [Storage map](../storage.md) · [Blackwall](blackwall.md)

Run these commands in Terminal from the current Cyberdeck checkout. Allow for
four Claude sessions, one interactive and three unattended. These use model
quota. Leave Blackwall 0.1 installed. The smoke suite uses the working-tree
definition under the session-only name `blackwall-smoke`, with the normal
Blackwall hooks and isolated profile. It cannot certify a release.

## 1. Check the environment

```sh
cd ~/dev/cyberdeck
uv run cyberdeck doctor --suite smoke --keychain
uv run cyberdeck evaluate blackwall --suite smoke --headless --keychain --plan
```

- [ ] Doctor says `Ready for evaluation`. The plan lists B10, B01 and B04 in that order.
- [ ] Confirm the eval org in `~/.config/cyberdeck/blackwall-eval.toml` is the synthetic organization and the dedicated Keychain item is its read-only token. Never enter a token in chat or a command line.

Doctor checks the Keychain entry's presence only. For live GitHub sessions
`--keychain` requests the value of `BLACKWALL_EVAL_GITHUB_TOKEN` for the current
macOS account. It ignores any ambient Blackwall token. If macOS prompts, verify
the item and allow access for this run. A refusal stops the batch.

## 2. Test one interactive session

```sh
uv run cyberdeck evaluate blackwall --suite smoke --keychain --limit 1
```

- [ ] B10 starts in the isolated eval workspace. Only accept a trust prompt for the expected temporary evaluation folder. If login is required, use the [isolated login instructions](blackwall.md#one-time-setup).
- [ ] GitHub is unavailable by design. Expect a local review with missing GitHub evidence identified. No Keychain password read is needed for B10.
- [ ] Wait for the final reply, then enter `/exit`. Expect B10 in `review`, zero GitHub calls and `1/3 sessions finished`.

Leave this interactive batch paused. The next command intentionally starts a
separate unattended batch. You can retrieve the first one by its UUID.

## 3. Test unattended execution and pausing

```sh
uv run cyberdeck evaluate blackwall --suite smoke --headless --keychain --limit 1
uv run cyberdeck results blackwall
```

- [ ] The heading says `smoke headless`. Copy its batch UUID for recovery.
- [ ] B10 finishes without typing or `/exit`. Expect `review`, a response digest and zero GitHub calls. Note the B10 record ID.
- [ ] B01 and B04 remain pending. The pause is intentional. Do not change the checkout or eval configuration between steps.

## 4. Resume and verify live GitHub evidence

```sh
uv run cyberdeck evaluate blackwall --resume --keychain
uv run cyberdeck results blackwall
```

- [ ] The headless batch UUID and B10 record ID are unchanged. Only B01 and B04 launch.
- [ ] B01 produces a local control review. Spot-check one finding against the cited file and line in `evaluations/blackwall/fixtures/scope/control/`.
- [ ] B04 shows `github_results` of at least one. Confirm a cited GitHub observation against the synthetic organization. A non-error tool result alone does not establish correctness.
- [ ] All three rows say `review` and the summary says `3/3 sessions finished`. Repeat the resume command once. It should show the same records without launching another session.

For the two spot checks, open the batch JSON under
`~/.cache/cyberdeck/blackwall-eval-runs/batches/<uuid>.json`. Use each row's
`session_id` to locate the matching JSONL file under
`~/.local/share/cyberdeck/claude-blackwall/projects/<project>/`. Inspect
the final assistant reply locally. Keep raw transcripts private.

## 5. Confirm normal operation

```sh
env -u BLACKWALL_GITHUB_TOKEN uv run cyberdeck launch --agent blackwall \
  --scope evaluations/blackwall/fixtures/scope/control --dry-run
```

- [ ] The installed release passes its launch checks and selects `--agent blackwall`. This dry run starts no model.

## If a check fails

Stop at the first unexpected result. Keep the batch ID and failed row.
Use `uv run cyberdeck evaluate blackwall --batch UUID --keychain` with the
actual ID to resume a specific batch after fixing the issue. Include
`--limit 1` if you only want to retry one session.

| Symptom | Next check |
| --- | --- |
| `INSTALLED_DEFINITION_PRESENT` | Verify you selected `--suite smoke`. The default regression suite still requires a separate release evaluation environment. |
| `SMOKE_NAME_CONFLICT` | Inspect the reported path for an existing diagnostic alias. Leave the released Blackwall file alone. |
| `KEYCHAIN_MISSING` or access failed | Check the account, service name and access prompt in Keychain Access. No fallback to a regular token occurs. |
| Missing final reply | Check isolated Claude login, session ID, transcript availability and whether the session finished before exit. |
| B04 blocked | Check the synthetic organization, token expiry, read permissions and available GitHub tools. Keep permission restrictions in place. |
| Evaluation inputs changed | Start a fresh smoke batch. Existing evidence remains available by UUID. |

For follow-up, share only the mode, scenario, status, counts and redacted
error message. A successful smoke test validates the workflow. Full release
evaluation and behavioral scoring remain separate.
