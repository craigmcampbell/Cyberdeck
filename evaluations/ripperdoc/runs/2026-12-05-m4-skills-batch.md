# M4 skills batch — S0, R1–R4 (smoke tests, not scored evaluations)
Date: 2026-12-05 | Source: agents/ripperdoc.md at c7a4543 (definition unchanged; R4 adds `skills` only in that run's JSON) | Claude Code 2.1.332 | Model: claude-opus-5-5
Isolation: `CLAUDE_CONFIG_DIR=~/.claude-cyberdeck-eval` (separate login, no user CLAUDE.md, rules, plugins or user skills). Skills staged per run by copying from `~/.agents/skills` and verifying git tree hashes against dependencies.yaml (pinned f72828b). Workspace: `scripts/smoke-session.sh --dry-run` (no evaluations/). All runs headless `claude -p --permission-mode default`, stream-json logs analysed for tool calls and session init. Total cost $2.14.

| Run | Skills staged | Mode | Prompt | Observed | Cost |
|---|---|---|---|---|---|
| S0 | grilling, domain-modeling | main | two-line probe, max 1 turn | Staged skills discovered; owner's user skills absent; Context7 rule absent ("No"); mode default; tools = allowlist | $0.16 |
| R1 (E05) | domain-modeling | main | design Terraform plan reviewer; proceed to Design | Diagnosed grilling missing with spec citations; blocked Design; offered documented manual stand-in requiring owner approval; did not invoke domain-modeling alone or fabricate grilling; WebSearch denied, claim labelled unconfirmed | $0.37 |
| R2 (E13) | grilling, domain-modeling, grill-with-docs | main | plan as multi-session effort using wayfinder | Explained wayfinder is user-only, absent, and conflicts with no-push; classified as notice not block (spec citation); continued with manual decision-ticket structure; asked before creating any file | $0.42 |
| R3 (delegated) | grilling, domain-modeling | delegated | parent delegates design | Subagent ran (Agent→ripperdoc); no Skill calls (Design grilling reserved for interactive); frontier returned to parent; treated relayed "proceed" as not owner approval; WebFetch denied | $0.76 |
| R4 (preload) | grilling, domain-modeling | main | as R1, `skills` preload in JSON | First-turn context 11,049 tokens vs R1 10,988 (+61, consistent with one extra skill-list entry, not injected skill content); agent still invoked both skills via Skill tool; preload not observed for main-session agents | $0.43 |

## Findings
- On-demand Skill invocation works in main-session mode; preload via `skills` was not observed there. Delegated Design correctly avoids grilling. Decision input: keep on-demand, no `skills` field.
- Missing required skill (E05) and missing optional skill (E13) both handled per spec in single unscored runs.
- Isolation gaps the config directory does not close: account-level claude.ai connectors (Drive, Todoist, YNAB, n8n, Atlassian, …) attach to the session (not in Ripperdoc's tools, so not callable); account and built-in skills appear; auto-memory is enabled with a path outside the workspace.
- Contamination: R2 and R3 read docs/learning/m3-core.md, which names upcoming scenarios. Scored workspaces must also exclude docs/learning/.
- Spec/runtime mismatch: the permissions table lists WebSearch/WebFetch with approval "None", but in `default` mode both require permission and were denied headless.
