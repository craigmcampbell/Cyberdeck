# Blackwall save-report probe: one real launch, 2026-12-08
**Passed.** Every check below was observed except the HTML view, which was not reported. Owner-reported: the owner pasted the session view. It holds the owner's own repository, accounts and findings, so this record keeps only behaviour, with no names, findings or org.

| Field | Value |
|---|---|
| Build | `cyberdeck save-report` Stop hook, uncommitted on top of 10e8eef; installed definition unchanged (`6aaf495e…`) |
| Tests | `uv run pytest`: 416 passed (owner report). Ripperdoc predicted 417 from "24 new tests"; tests/test_save_report.py has 23 collected cases, so the prediction was a miscount, not a missing test |
| Launch | real launch, real org config and token, scope = an owner repository, task "Control review of this scope.", work folder in $TMPDIR |
| iCloud | owner: iCloud does not sync ~/Documents, so the default folder stays |

| Check | Result | Evidence |
|---|---|---|
| Report saved when the reply contains `# Security assessment` | passed | session view: `Stop says: Blackwall report saved: ~/Documents/Blackwall/<scope>/<UTC>.md (and .html)`; owner: file created |
| Path shown to the owner via `systemMessage` | passed | the line above, shown under the final reply |
| Hook did not make Blackwall keep working | passed | the turn ended ("done") straight after the message; no further tool calls |
| Follow-up chat reply not saved | passed | owner asked a follow-up question; owner: no new file |
| `.html` file 0600 | passed | owner `ls -l`: `-rw-------@` (the `@` is a macOS extended attribute, not a permission bit) |
| `.md` file 0600, folders 0700 | passed | owner `ls -ld` / `ls -l`: both folders `drwx------@`, `.md` `-rw-------@` |
| HTML opens and renders | not run | not reported (the owner's "looks good" answered the spec-diff review) |
| No permission prompts / hook denials | passed | none visible in the session view |

Observed side issue (definition wording): the report still ends with Blackwall's read-only line telling the owner to copy the report, from `agents/blackwall.md:48` ("return the content in your reply for the owner to save"). The save message appears directly below it, so the report is not lost, but the two lines now contradict each other. Fixing it changes the definition hash, so it belongs with a release, not this slice.
