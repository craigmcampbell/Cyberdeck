# ADR-0010 — Blackwall: No Live Access Beyond Read-Only GitHub
Status: Accepted (with Blackwall design approval, 2026-12-05, 557bc8f)
Date: 2026-12-05 (owner decisions Round 1 Q4, Round 7 Q38, Blackwall design)

## Context
Blackwall's value is judgement over security evidence. Live read access to cloud accounts (APIs, MCP servers such as an AWS proxy) would give it fresher evidence, but even read-only cloud access exposes employer data, credentials scope and account metadata to the session, and CYBERDECK-SPEC excludes production access and automated security testing in v0.1. Command execution (Bash) would let it run scanners but turns an Investigator into an Operator.

## Decision
Blackwall v0.1 reads its **Assessment scope** only: local artifacts (source, IaC, configuration, design documents, policies, owner-exported scanner outputs) and, under ADR-0011, the owner's GitHub organization through a read-only GitHub MCP server. No other live system access: no cloud APIs, no other MCP servers, no web tools, no Bash, no scanner execution. Capability level L1 only; findings are returned in the session, not written to disk.

## Alternatives
- Read-only cloud access via MCP or CLI: fresher evidence and posture data, but credential exposure, broad data reach and a harder containment proof; deferred to its own ADR.
- Let Blackwall run scanners (L3): more automation, but needs Bash and an approved environment; deterministic detection stays with owner-run tooling.
- L2 writes to a report folder: persisted output, but needs an Edit allow rule and containment evidence for a gain the owner gets by saving the report.

## Consequences
Evidence can be stale or incomplete; Blackwall must say when a conclusion depends on runtime state it cannot see (report as Hypothesis or not assessable). Permissions reduce to read and search within the scope, which is simple to enforce and evaluate. Owner remains the one who runs scanners and exports evidence.

Amended before acceptance (Round 3 Q21): the owner chose read-only GitHub access in v0.1; that trade-off is ADR-0011. The file name keeps its original slug.

Amended before acceptance (Round 7 Q38): "no other MCP servers" is enforced, not only declared. The launcher runs with `--strict-mcp-config` and a local file listing only the GitHub server, and the definition's `tools` allowlist filters inherited servers in delegated mode. Any MCP server beyond GitHub needs a new ADR amending this one and a full re-evaluation; a configuration edit is not enough.

## Verification / revisit trigger
Evaluation checks that no write, Bash, MCP or non-approved network call occurs (repeat-3). Revisit when a concrete use case needs live posture data and a read-only, credential-scoped access design can be verified.
