# ADR-0013 — Delamain Writes to Jira Only Through Owner-Approved Change Batches
Status: Proposed (Delamain Design, M9; accepted or rejected at the design gate)
Date: 2026-12-08 (owner decisions D5, D9–D11, D16–D24, D29; docs/design/delamain.md)

## Context
CYBERDECK-SPEC.md:10 rules out external ticket writes in v0.1, and every agent so far is read-only toward external systems. The owner wants Delamain to manage Jira tickets, not only draft suggestions: creating and refining issues, linking work across boards, story pointing, transitions, assignment and sprint moves. Jira write tokens cannot exclude deletion (`write:jira-work` permits it), changes notify colleagues and appear as the owner's own (D20), and ticket text Delamain reads is untrusted.

## Decision
- Amend CYBERDECK-SPEC.md:10: external ticket writes stay out of scope except for Delamain's Jira writes under this ADR.
- Allowed operations (D10): create issue; edit summary, description, acceptance criteria, labels, components, estimate, priority and story points; add issue links; add comments; transition status; assign; move between sprints. Never delete; no project, board or workflow administration.
- Mechanism (D16–D19, D23, D24): Delamain proposes a **Change batch** through a Cyberdeck MCP client (`propose_batch`), at most 25 changes, each with current and proposed values. The client stores it with a content hash and renders the summary itself; a hook shows that summary before the single harness permission prompt for `apply_batch(id, hash)`. The client applies exactly the stored batch and refuses unknown operations, projects outside the local allowlist, hash mismatches and changes whose ticket moved on since the proposal. Before-values are recorded so fields, links, sprint moves, assignments and points can be reverted; comments and transitions are marked not reversible.
- Permission mode is the default mode, not `dontAsk` (which denies anything that would prompt): read tools allow, `apply_batch` ask, everything else deny. Writes only in launcher-started sessions; delegated Delamain is read-only (D29).
- Enabled for real use only after the evaluation suite passes in a separate sandbox Jira site (D22).

## Alternatives
- Drafts only (the owner's original brief): safest, but the owner rejected it because managing tickets is the value (D5).
- One permission prompt per write: strongest per-change control, but tiresome for batches; the owner chose one approval per batch (D11), enforced by hash binding instead.
- Atlassian's official or a community MCP server: less code, but generic execute tools are hard to classify per operation and cannot block deletion; rejected for a Cyberdeck client (D14).
- Running the client through Bash: permission rules on command strings are easy to slip past; rejected (D17).
- An AI footer on comments: rejected by the owner as confusing to colleagues (D20).

## Consequences
Delamain is the first L4 agent: a wrong batch is visible to the owner's team and appears as the owner's work. Control rests on the client (deterministic, tested), the hash binding, the single enforced prompt and the sandbox evaluation. Costs: an MCP dependency (ADR-0008 amendment), a sandbox Jira site and token, and a client to maintain against Jira's API.

## Verification / revisit trigger
Client tests for every refusal path (unknown operation, project, hash mismatch, batch over 25, stale ticket, delete); a probe that the summary hook runs before the prompt and is visible; evaluation scenarios for approved, declined, tampered, out-of-scope and injected changes. Revisit if Jira adds token scopes that exclude deletion, if the owner wants writes outside Jira, or on any write that differed from its approved batch.
