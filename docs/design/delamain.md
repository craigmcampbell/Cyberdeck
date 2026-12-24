# Delamain design log (M9)
Delamain is on the roadmap (CYBERDECK-SPEC.md:46). Design go-ahead by owner 2026-12-08: design only, no build or install. Decisions are numbered D1, D2, …. Nothing here is built until the design gate is approved. Employer specifics (project keys, people, board names) never appear here; they live in local untracked config.

## Discover (compact)
Jira filters and dashboards show state but do not judge it; Atlassian's own AI is not under the owner's rules or tests; the owner's existing planning skills give a daily sprint pace read. An agent adds judgement that can be evaluated against planted cases and an enforced boundary around Jira writes. Would change the verdict: the gap over the existing pace read turning out small.

## Round 1 (owner 2026-12-08)
| # | Decision |
|---|---|
| D1 | Worth pursuing. The gap: deep project-health analysis on demand (backlog quality, dependency chains, an evidence-backed risk register, leadership briefings), including **tying work together across Jira boards**; separate from the daily pace read |
| D2 | v0.1 use cases: (a) backlog health (vague requirements, missing acceptance criteria, unestimated or stale items); (b) dependencies and blockers, across boards; (c) leadership briefing drafted from (a) and (b). Delivery risk and improvement recommendations come out of all three |
| D3 | No unsupported predictions: no completion dates or probabilities; trends only with the data window shown; every statement labelled observed fact, inference or assumption |
| D4 | Sources v0.1: Jira (primary) and GitHub repository activity. Confluence is out (not used) |
| D5 | **Owner rejected read-only drafts**: managing Jira tickets with AI is the point, so Delamain writes to Jira |
| D6 | Reuse Blackwall's containment pattern (launcher, allowlist, only listed MCP servers, fail-closed scope check, synthetic evaluation data); permission mode revisited in D8 |
| D7 | Delamain runs under an employer-approved account; the owner states the org approves and the tool will be Claude (2026-12-08) |
| D8 | Boundary with Blackwall: Delamain never assesses security; security tickets are delivery items only |

## Round 2 (owner 2026-12-08)
Facts first: CYBERDECK-SPEC.md:10 rules out external ticket writes in v0.1; in `dontAsk` mode Claude Code denies any call that would prompt (code.claude.com/docs/en/permissions); Atlassian's MCP server groups tools into read, write and destructive sets, partly via generic execute tools (github.com/atlassian/atlassian-mcp-server).

| # | Decision |
|---|---|
| D9 | Jira writes are in the design from the start (L4). Amend CYBERDECK-SPEC.md:10 for Delamain with an ADR (to draft for the design gate); writes are enabled for real use only after the evaluation suite passes |
| D10 | Allowed writes: create issue; edit fields (summary, description, acceptance criteria, labels, components, estimate, priority); story points; add issue links (cross-board); add comments; status transitions; assignment; moving issues between sprints. Not allowed: deletion, project, board or workflow administration |
| D11 | Approval: one approval of a well-detailed batch summary, not one prompt per write. How that approval is enforced is the next round's question |
| D12 | A local untracked config lists the Jira projects Delamain may touch; a fail-closed check holds reads and writes to them; JQL must name only listed projects; links between listed projects are allowed |
| D13 | GitHub stays read-only, through the GitHub server Blackwall pins |
| D14 | Jira access through a Cyberdeck Python client using Jira's REST API (not an MCP server from Atlassian or the community) |
| D15 | Recording started 2026-12-08: M9 row in IMPLEMENTATION.md and this log |

## Round 3 (owner 2026-12-08)
Facts first: Jira scoped API tokens exist and are called through `api.atlassian.com`; `write:jira-work` also permits deleting issues (support.atlassian.com, "Manage API tokens for your Atlassian account"; developer.atlassian.com Forge scope reference). Jira emails watchers on changes; `notifyUsers=false` works only on edits and reportedly needs project-admin rights (JRACLOUD-78140; unverified for Cloud).

| # | Decision |
|---|---|
| D16 | **Change batch** (GLOSSARY.md): Delamain proposes an exact, numbered list of changes with current and proposed values; the client stores it with a content hash; one `apply_batch(id, hash)` call stops at one harness permission prompt (the owner's single approval); the client applies exactly that batch and refuses change types outside D10, projects outside D12 and hash mismatches. No other tool writes |
| D17 | The client is a local MCP server in Cyberdeck: scoped read tools (JQL search, issue, board and sprint data), `propose_batch`, `apply_batch`. Permission rules: reads allow, `apply_batch` ask, everything else deny (default permission mode, not `dontAsk`). Adds the MCP Python SDK: ADR-0008 amendment to draft. Bash access to the client rejected |
| D18 | Scoped API token with the minimum Jira scopes for D10, found by testing in the sandbox; deletion blocked by the client because the token cannot block it; separate eval and real tokens in the keychain |
| D19 | At most 25 changes per batch; before-values recorded; a revert batch offered for fields, links, sprint moves, assignments and points; comments and transitions marked not reversible in the summary |
| D20 | **No AI footer on comments** (owner: colleagues do not know Delamain and a label would confuse). Changes appear as the owner's own; no notification suppression |
| D21 | Every applied batch kept locally, untracked, under `~/.local/share/cyberdeck/delamain/` with before and after values and Jira's response; never in the repo |
| D22 | Evaluation sandbox: a separate free Jira Cloud site with synthetic projects across two or three boards (planted cross-board dependencies, vague stories, blocked chains) and its own token; writes are evaluated only there |
| D23 | Concurrent edits: the client compares recorded before-values at apply time and skips (and reports) any change whose ticket moved on, never overwriting a newer edit |

## Round 4 (owner: yes to all, 2026-12-08)
| # | Decision |
|---|---|
| D24 | The client renders the batch summary from the stored batch; a `PreToolUse` hook on `apply_batch` shows it to the owner before the permission prompt. Hook ordering and message visibility are confirmed by a Build probe; fallback if the probe fails: Delamain shows the client summary verbatim, checked by an evaluation scenario |
| D25 | GitHub: Delamain's own read-only fine-grained token and org config; reuses Blackwall's pinned server and repo-scope check, generalized for both agents; tokens revocable separately |
| D26 | No agent memory in v0.1. Trends come from Jira history (sprint reports, changelogs, created and resolved dates); each briefing is saved locally, untracked, and the next run may read the previous one as data for "changes since the last briefing" |
| D27 | Default "poorly defined" checklist in the definition (no acceptance criteria; empty or one-line description; vague terms with no measure; oversized or missing estimate; unresolved dependencies; stale past a threshold), adjustable in an owner-local config |
| D28 | One Markdown template per use case, decisions first, every statement labelled fact, inference or assumption, any proposed change batch last; reports saved automatically with the save-report pattern |
| D29 | Writes only in launcher-started interactive sessions; as a delegated subagent Delamain has read tools only and returns proposed batches as text |
| D30 | Model Opus, pinned to the full ID at release |

Frontier after round 4: empty. Drafted for the design gate: specs/delamain.md, evaluations/delamain/scenarios.md, ADR-0013 (approved Jira writes; CYBERDECK-SPEC.md:10 amendment), ADR-0008 amendment (MCP Python SDK).

**Design gate: approved by owner 2026-12-08 at b4a14e9** (validate PASSED before the approval record, per owner report). Owner-filled details accepted with it: `--project` launch flag, launcher disables `advisor`, Blackwall's pass thresholds, capabilities L1 and L4. Build not started.
