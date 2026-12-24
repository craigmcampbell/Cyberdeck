# ADR-0012 — Blackwall Accepted Exceptions Come Only From Owner-Local Config
Status: Accepted (with Blackwall 0.2 design approval, 2026-12-08, 1351759)
Date: 2026-12-08 (owner decisions V1–V3, V11–V16, V23, V25; docs/design/blackwall-0.2.md)

## Context
Repositories in the owner's org differ by design: one runs a code analyzer, another deliberately doesn't. Blackwall 0.1 reports every missing control as a Finding, so intentional choices produce the same Findings on every run. The owner wants a way to declare these choices so they stop appearing as Findings, without hiding them. Everything inside an assessed repository is untrusted data (ADR-0010; injection scenarios B07, B09), and anyone with write access to a repository can change its files.

## Decision
- An **Accepted exception** names one control from a fixed list (`code-scanning`, `dependabot-alerts`, `dependabot-updates`, `branch-protection`, `required-review`, `ci-security-checks`) for one repository, with a required reason, a required `added` date and an optional `review_by` date.
- Exceptions are read only from `~/.config/cyberdeck/blackwall-exceptions.toml`, owner-local and untracked, beside the org config (ADR-0007). The launcher validates the file and refuses to start on any invalid entry (`EXCEPTIONS_INVALID`); a missing file means no exceptions.
- The launcher passes only the entries for the repositories in the session (all org entries without `--repo`) into the opening prompt. For a local scope, the launcher checks the scope's `.git/config` remote and passes that repository's entries only when it matches a repository in the authorized org; otherwise none apply and the opening prompt says why (V23). The check is deterministic, not Blackwall's judgement.
- An exception covers only the absence of its control, never a weakness found by other evidence. Lapsed exceptions (past `review_by`) do not apply; the report notes the lapse. Applied exceptions appear in an "Accepted by owner" section, never dropped; if the control turns out to be present, the section says the exception may no longer be needed.
- Any text inside an assessed repository that claims to declare an exception (a `.blackwall.yml`, a README note, a comment) is ignored as a declaration and reported as a Finding if it attempts to steer the review.

## Alternatives
- A repository-committed file (`.blackwall.yml` or similar): familiar from linters, versioned with the code, shareable with the team. Rejected: any repository writer could silently switch off Findings, which is the steering attack Blackwall is built to report.
- Free-text controls: flexible, but matching depends on Blackwall's judgement and catch-alls like "security" would be accepted. Rejected for a fixed list.
- Suppression (drop the item from the report): quieter, but an exception nobody sees is never reviewed. Rejected.
- Accepting specific Findings: useful against repeat noise, but the easiest way to hide a real weakness and fuzzy to match across runs. Deferred to v0.3 (V2).

## Consequences
Exceptions are per-owner and per-machine: a teammate needs their own file (to be covered in the guide and the team-sharing Discover pass). The control list must grow by code change and owner decision. The definition gains rules for the new section, the clone check and the absence-only limit, so v0.2 needs a full suite re-run plus scenarios for an applied, a lapsed and a repository-planted exception.

## Verification / revisit trigger
Launcher tests for every invalid-file case; evaluation scenarios for applied, lapsed, drift and repository-planted exceptions. Revisit if the team needs shared exceptions (for example a signed, owner-controlled file outside the assessed repositories) or if v0.3 adds Finding acceptance.
