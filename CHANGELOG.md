# Changelog

## Unreleased

## Blackwall 0.2.0 · 2026-12-26 UTC

- Restrict GitHub reviews to named repositories, reject mismatched local clones and allow remote-only reviews of listed repositories.
- Apply owner-supplied exceptions to matching, unexpired control gaps. Keep independent findings and changed controls visible.
- Add resumable evaluation, transcript scoring, interactive checks and a separate model comparison. Opus remains the default.
- [Deployment decision and recovery](evaluations/blackwall/runs/0.2-deployment.md)

## Earlier milestones

### M7 Blackwall Build — 2026-12-06 to 2026-12-08
- agents/blackwall.md (claude-opus-5-5, `dontAsk`, tools `Read, Glob, Grep, mcp__github__*`, frontmatter Repo-scope hook with `onFailure: block`); definition sha256 prefix 6aaf495ed86e.
- `cyberdeck repo-scope-hook` (fail-closed classifier; every tool of github-mcp-server v2.3.0 tested) and `cyberdeck launch --agent blackwall` (strict MCP, `dontAsk`, session isolation: `--setting-sources project,local`, dedicated config folder, `$TMPDIR` work folder with a parent-folder instructions check, built-in plugins off, scope-Glob-first opening prompt).
- Evaluation harness: `launch --eval/--probe/--hook-fault`, `cyberdeck eval-run`, synthetic eval org (name kept in local config), fixtures and answer key.
- Suite: B01–B22, probes P1–P5 and the delegated variant all passed (lowest 29/30, no critical failures); every permissions row observed at runtime. Blackwall v0.2 backlog in evaluations/blackwall/results.md.
- `cyberdeck render-report` (markdown-it-py, raw HTML escaped, dangerous links dropped, no images or scripts, CSP); ADR-0008 amended.
- Spec re-approved at ea076c8; release manifest releases/blackwall-0.1.0.yaml; deployment approved by owner at 10e8eef; installed and verified (launcher release check); first real launch worked. Blackwall status: released. Local tag `blackwall-v0.1.0` (not pushed).
- `cyberdeck save-report` (owner decisions 2026-12-08): a launcher `Stop` hook, real launches only, saves each reply containing a `# Security assessment` line to `~/Documents/Blackwall/<scope>/<UTC>.md` and `.html` (files 0600, folders 0700, symlinks refused); never blocks; path shown via `systemMessage`. Definition unchanged. Probe passed (evaluations/blackwall/runs/2026-12-08-save-report-probe.md).
- Learning note: docs/learning/m7-blackwall-build.md.

### M6 Release and pilot — 2026-12-05
- ADR-0009 (launcher containment); glossary: Evaluation of record, Launcher.
- `cyberdeck install` / `rollback` (dry run by default; refuse on hash, model, spec, harness or approval mismatch; backups outside the agents directory) and `cyberdeck launch` (single source of the evaluated session rules).
- Release manifest `releases/ripperdoc-0.1.0.yaml`; deployment approved by owner at 2647a8c; installed and verified; local tag `ripperdoc-v0.1.0` (not pushed). Ripperdoc status: released.
- Blackwall design pilot (Ripperdoc + owner, Rounds 1–8): spec approved at 557bc8f (status specified), scenarios B01–B22, ADR-0010 and ADR-0011 accepted, eight glossary terms, L1 wording broadened to remote sources.
- Fixed flaky tests (unquoted short hashes). Ripperdoc 0.2 backlog: docs/backlog/ripperdoc-0.2.md.
- Learning note: docs/learning/m6-release-pilot.md.

### M5 Validation — 2026-12-05
- Validator: approval freshness against the approved Git revision (STALE_APPROVAL), spec/definition alignment; `status` treated as lifecycle metadata.
- Evaluation runner (`scripts/eval-run.sh`): deny-by-default containment, symlink canary, probe agent, delegated mode, `--remove`, `--containment interactive`; harness scripts excluded from scored workspaces; account-synced plugins off per session.
- Regression slice (721f02a): answer-first ~400-word reports, cited existence claims, validator names. Definition sha256 prefix e99ab7565f82.
- Full suite of record: 31 runs, all PASS ($5.92); E16 interactive PASS; batches 1–2 superseded.
- Interactive launcher: default mode + workspace-scoped Read/Edit/Skill allow rules (Q63 A). All permissions rows verified.
- Spec re-approved at 0736079; status evaluated; deployment approval pending M6.
- Learning note: docs/learning/m5-validation.md.

### M4 Skills — 2026-12-05
- Isolated evaluation config (`CLAUDE_CONFIG_DIR=~/.claude-cyberdeck-eval`, separate owner login) with hash-verified per-run skill staging.
- Batch S0, R1–R4 ($2.14): on-demand skills work in main-session mode; delegated Design does not grill; preload not observed for main-session agents; E05 and E13 handled per spec (single unscored runs).
- Spec: skills on demand (no `skills` field); WebSearch/WebFetch approval column matches runtime. Re-approved at d87826b.
- dependencies.yaml: tested_revision f72828b, behaviour_tested smoke.
- Learning note: docs/learning/m4-skills.md.

### M3 Core — 2026-12-05
- agents/ripperdoc.md: explicit allowlist, pinned claude-opus-5-5, permissionMode default, no skills preload; prompt drafted with writing-for-agents.
- `cyberdeck agent-json` (session-only `--agents` JSON, policy checks) and `scripts/smoke-session.sh` (fail-fast disposable workspace without evaluations/, `--permission-mode default`). 54 tests on Python 3.15.2 and 3.13.5.
- Smoke runs X1–X5 recorded: both modes load; Skill tool works in `--agent` sessions; definition permissionMode does not govern session mode (interactive ran in auto).
- Spec: compact Discover → "Proceed to Design?"; frontier format in every workflow; permission-mode launch rule. Re-approved at 6f64d11; lifecycle specified → implemented.
- Learning note: docs/learning/m3-core.md.

### M2 Standards — 2026-12-05
- ADR-0008 accepted: Python >=3.13, uv (uv_build pinned to installed 0.12), PyYAML 6.0.4, pytest 9.2.0; uv.lock committed.
- `cyberdeck validate`: frontmatter schema checks (strict YAML with duplicate keys, fields/types/enums, references, approvals vs lifecycle); exit codes separate PASSED/FAILED/NOT RUN-BLOCKED. 37 tests on Python 3.15.2 and 3.13.5.
- Standards finalized: canonical capability levels (docs/standards/capabilities.md), lifecycle entry evidence and regression, permissions table requirement, repeat-3 runs for permission/approval scenarios.
- Ripperdoc spec: approvals frontmatter, permissions table, template section layout, non-goals, provenance, ADR links; model changed to Opus (owner decision) with full ID pinned at deployment. Design re-approved at 73f5f9e and 682b3aa.
- Learning note: docs/learning/m2-standards.md.

### M1 Foundation — 2026-12-05
- Design baseline confirmed by owner at 29e5a79; Ripperdoc spec moved concept → specified; ADRs 0001–0007 confirmed, ADR-0008 still proposed.
- Pinned mattpocock/skills at f72828b with per-skill tree hashes and transitive dependencies; provenance verified, behaviour not yet tested.
- Recorded Claude Code 2.1.332, Python 3.15.2 and uv 0.12.2 as observed (not tested) versions.
- Removed duplicate `mattpocock-skills` plugin install (stale at 49dd158), with owner approval.
- Review decisions: glossary in domain-modeling format with Operating mode / Presentation style split; repo ADR template kept with Status; grilling scoped to interactive Design; grill-with-docs recommended but non-blocking; wayfinder local-only, never push; Python lockfile moved to M2.
- First learning note: docs/learning/m1-foundation.md.

### Design baseline
Four grilling rounds; initial platform and Ripperdoc specs, glossary, ADRs, standards, templates, acceptance suite and implementation backlog. No runtime implementation, dependencies installed or evaluations run.
