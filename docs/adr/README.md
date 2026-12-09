# Architectural decisions
Records below reflect the four design rounds. ADRs 0001–0007 were confirmed with the design baseline by the owner on 2026-12-05 (revision 29e5a79). ADR-0008 (Python tooling) was accepted at the start of M2. ADR-0009 (launcher containment) records the owner's M5 decision Q63. ADR-0010 (Blackwall live-access limits) and ADR-0011 (Blackwall GitHub access) came from the Blackwall design sessions and were accepted with Blackwall's design approval (557bc8f). ADR-0012 (Accepted exceptions from owner-local config) and an ADR-0011 amendment (`--repo`, remote-only) are proposed in Blackwall 0.2 Design (docs/design/blackwall-0.2.md) and are accepted or rejected at its design gate.

## Conventions
- Write an ADR only when the decision is hard to reverse, surprising without context, and the result of a real trade-off (the upstream `domain-modeling` test). Otherwise record it in the relevant spec.
- Use `templates/adr.md`, including its `Status` line. This deliberately deviates from upstream `domain-modeling` ADR-FORMAT (pinned revision in `dependencies.yaml`), which drops Status and deletes superseded ADRs: Cyberdeck's evidence trail needs superseded decisions visible in the tree, not only in Git history.
- When a decision changes, add a new ADR and mark the old one `Superseded by ADR-NNNN`; do not delete it.
