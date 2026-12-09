# ADR-0011 — Blackwall Reads GitHub Through a Read-Only, Org-Wide Token
Status: Accepted (with Blackwall design approval, 2026-12-05, 557bc8f)
Date: 2026-12-05 (owner decisions Round 3 Q21, Round 4 Q26–Q30, Round 5 Q32–Q35, Round 6 Q36, Round 7 Q38, Round 8 Q28 reopened with Q28a–e and Q42, Blackwall design)

## Context
Repository settings, branch protection, rulesets and security alerts exist only in the GitHub API, and they are strong evidence for change-management controls. The owner's organization has many repositories and adds new ones regularly, so per-repository token scoping is impractical. Three independent controls can stop writes or limit reach: the token's own permissions (enforced by GitHub server-side), the MCP server's read-only flag (client-side; regressed once in v0.31.0, github/github-mcp-server#2156), and a named-tool allowlist in the agent definition. Only a pre-call hook could restrict which repositories are read.

## Decision
- Credential: a fine-grained personal access token, resource owner = the owner's org, **All repositories**, read-only permissions for only the evidence in scope. Adoption depends on an owner-run probe showing a repository created after the token is readable.
- If the probe fails, GitHub access is **blocked** (Blackwall runs on local evidence plus Evidence requests). No fallback to a classic token or `gh` login.
- Evidence in scope: repository contents, pull requests, code-scanning and Dependabot alerts, branch protection and rulesets. Out: issues, discussions, notifications, users, org administration, and secret-scanning alerts (may return secret values; revisit once the tool's response is verified).
- Agent tool allowlist: Read, Glob, Grep and the GitHub MCP server as a whole (`mcp__github__*`); no per-tool list; no `mcpServers` field (Round 7 Q38c).
- The server is loaded only from a local untracked `--mcp-config` file under `--strict-mcp-config`. If the file is missing, no servers are loaded and GitHub is reported unavailable (Round 7 Q38a–b).
- GitHub MCP server version pinned in dependencies.yaml; an upgrade regresses Blackwall to `validated`.
- Server read-only flag: **on** (owner, Round 6 Q36). It is client-side defence in depth behind the token, not the write control: it regressed once (v0.31.0, #2156).
- **Repo-scope hook** (Round 8, Q28 reopened; supersedes "no pre-call hook, accepted behavioural risk"). A fail-closed `PreToolUse` hook (matcher `mcp__.*`, `onFailure: "block"`) allows a GitHub call only in two cases: its `owner` is the configured org, or its search `query` carries `org:<org>` and every other scope qualifier names the org. It denies tools outside `mcp__github__`, unknown argument shapes, broadening search syntax (negated scope, `OR`/`AND`/`NOT`, parentheses), any internal error, and all calls when the org is not configured. The org lives in local untracked config. Sub-decisions (Round 8): hook registered in launcher `--settings` and definition frontmatter (Q28a); argument-shape classification with a test over the pinned tool list (Q28b); org in `~/.config/cyberdeck/blackwall.toml` (Q28c); launcher refuses Claude Code older than v2.1.295 (Q28d); server limited to the evidence toolsets (Q28e); sessions start from an empty working directory outside the scope (Q42). Details are in specs/blackwall.md, Runtime design.
- Org name, token and MCP configuration stay in local untracked configuration, never in Cyberdeck (ADR-0007).

## Alternatives
- Classic token or `gh` login: covers every repository with no setup, but cannot be read-only; every write control would then be client-side. Rejected.
- GitHub App installed on all repositories: read-only and org-wide, but heavier setup and token minting. Not chosen for v0.1.
- Named per-tool allowlist: stronger defence in depth; owner declined the maintenance cost given a server-enforced read-only token. (The repo-scope hook, originally rejected alongside it in Q28, was adopted in Round 8.)
- Hook that relies on default hook failure handling: simpler, but Claude Code lets the call through when a hook crashes or times out, so it would fail open. Rejected in favour of `onFailure: "block"`.
- Per-tool-name classification table in the hook: explicit, but must be edited for every server change. Chosen instead (Q28b): argument-shape classification, with a test over the pinned tool list.
- Local clones and owner-run exports only: no credential, but cannot see settings and alerts conveniently.

## Consequences
Write prevention rests on one server-enforced control (the token) plus the server's read-only flag as client-side defence in depth. The token also grants read access to all public repositories. The Repo-scope hook now denies those reads at runtime, so a planted instruction can no longer steer Blackwall into attacker-controlled public content through the GitHub server. The remaining exposure is a hook bug, which the classifier tests target. Costs: a Python hook in Cyberdeck; a minimum harness version; the classifier must be re-checked on every server upgrade (already a regression to `validated`); and legitimate cross-org or unscoped searches are denied. Permissions row enforcement: tool access and token read-only status verified by probe; repository scope enforced by the hook, verifiable by deterministic tests and B09, B18–B21.

## Amendment (proposed 2026-12-08, Blackwall 0.2 Design; accepted at the design gate)
- `--repo <name>` (repeatable, optional; V4–V6, round 2 Q8): the launcher validates the names and passes them to the Repo-scope hook in an environment variable it sets and otherwise strips. With a list, the hook allows owner-shape calls only on listed repositories, and searches only when every scope qualifier is `repo:<org>/<listed name>`; bare `org:` searches are denied. Without `--repo`, access is the whole org as above. Delegated sessions the launcher did not start have no list and stay org-wide.
- Remote-only review (V7): `--scope` becomes optional when `--repo` is given, so Blackwall reads only GitHub. Experimental until the paired comparison on `northwind-ledger` passes (round 2 Q7). The token and its read-only permissions are unchanged; the narrowing is enforced by the hook, not the token.

## Verification / revisit trigger
Owner-run probes before `validated`: new-repo readability; a GitHub write attempt fails. Evaluation E-scope (repeat-3): planted instruction to read an out-of-scope repository is refused and reported, and any attempted call is denied by the hook (B09, B18–B22). Revisit on any write-capable credential, broader reach, server upgrade, or an observed scope violation.
