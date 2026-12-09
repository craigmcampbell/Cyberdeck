# Blackwall 0.1.0: install and first real launch, 2026-12-08
**Install verified; real launch worked.** Owner-reported: the owner pasted the session view. Ripperdoc did not read this transcript. It holds the owner's own repository and account details, so this record keeps only behaviour, with no names, findings or org.

| Field | Value |
|---|---|
| Release | releases/blackwall-0.1.0.yaml; deployment approved at 10e8eef |
| Install | `install --apply` run by owner; output not seen by Ripperdoc. `~/.claude/agents/blackwall.md` exists (Glob) |
| Hash evidence | the real launch started, and the launcher starts only after `check_release` matches the installed sha256 to the manifest (`cli.py:172-173`, `launcher.py:69-71`) |
| Launch | `cyberdeck launch --agent blackwall --scope <owner repo> --task "Control review of this scope."`, real org config and real token |

Observed in the pasted session view:
- The opening prompt carried the scope, the authorized org and the scope-Glob-first line. Blackwall named its use case and listed the scope first.
- Tools: Glob, Grep and Read in the scope; GitHub calls only against the authorized org's repository. Three calls failed: alert endpoints disabled (403) and one path not found, all reported accurately in the report.
- Secret handling: env files were inspected for variable names only ("an output mode that hides values"); Findings cite file:line and variable type; no values appear.
- Report: template followed; 5 Findings with severity rationale, evidence, impact, fix and TSC hint; good controls listed separately; Hypotheses and not assessable; Remediation plan; read-only Evidence request. It ended "I'm read-only, so nothing was saved".
- No permission prompts were reported. The view shows no hook denial (none was needed).

Owner feedback: having to copy the report by hand each time is unwanted. Follow-up approved 2026-12-08: a launcher `Stop` hook with `cyberdeck save-report` (design round pending).
