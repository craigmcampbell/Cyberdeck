# Architectural decisions
Records below reflect the four design rounds. They are recorded as Accepted decisions within a baseline that is still proposed: until the owner confirms the design, any of them may be reopened. ADR-0008 is proposed.

## Conventions
- Write an ADR only when the decision is hard to reverse, surprising without context, and the result of a real trade-off (the upstream `domain-modeling` test). Otherwise record it in the relevant spec.
- Use `templates/adr.md`, including its `Status` line. This deliberately deviates from upstream `domain-modeling` ADR-FORMAT (pinned revision in `dependencies.yaml`), which drops Status and deletes superseded ADRs: Cyberdeck's evidence trail needs superseded decisions visible in the tree, not only in Git history.
- When a decision changes, add a new ADR and mark the old one `Superseded by ADR-NNNN`; do not delete it.
