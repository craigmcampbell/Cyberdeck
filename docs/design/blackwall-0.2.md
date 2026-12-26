# Blackwall 0.2 design log (M8)
Design go-ahead by owner 2026-12-08. Decisions are numbered V1, V2, … so they don't collide with the 0.1 pilot's Q numbers in specs/blackwall.md. Nothing here is built until the design gate is approved; the spec revision, scenarios and definition changes are written from this log for re-approval.

Inputs: the v0.2 backlog and planned additions in evaluations/blackwall/results.md; starting position on per-repository expectations accepted by owner 2026-12-08 (one owner-local file per org beside the org config; an "Accepted by owner" report section; launcher passes the chosen repositories' entries into the opening prompt).

## Round 1 (owner: yes to all, 2026-12-08)
| # | Decision |
|---|---|
| V1 | Term **Accepted exception** (GLOSSARY.md): owner-declared, reasoned, one control in one repository, reported separately, never a Finding. Avoid suppression, waiver, ignore, allowlist, accepted risk |
| V2 | v0.2 Accepted exceptions cover controls only (absent, or an alternative in place). Accepting a specific Finding goes to the v0.3 backlog |
| V3 | After its review date an Accepted exception no longer applies: the gap is reported normally and the report notes the lapsed exception |
| V4 | `--repo` is optional. Without it, GitHub access is the whole authorized org, as in v0.1; with it, only the listed repositories |
| V5 | The launcher passes the list in an environment variable (names validated, any inherited value stripped); the Repo-scope hook enforces it. Delegated sessions the launcher did not start have no list and stay org-wide; the spec says so |
| V6 | With `--repo`, every search must name only listed repositories (`repo:<org>/<name>`); bare `org:` searches are denied |
| V7 | `--scope` becomes optional when `--repo` is given (remote-only, experimental, stated in the report's Limitations); v0.2 adds one paired comparison scenario |
| V8 | Guides at `docs/guides/blackwall.md` and `docs/guides/ripperdoc.md`, linked from the root README; definitions stay where they are |
| V9 | The five definition wording fixes ship as one definition revision; the `advisor` question is Ripperdoc fact-finding, reported before Build |
| V10 | Full v0.2 suite on Opus (evaluation of record); Sonnet on B01–B05 only as a cost/quality comparison |

## Round 2 (owner: yes to all, 2026-12-08)
| # | Decision |
|---|---|
| V11 | Accepted exceptions name a control from a fixed list: `code-scanning`, `dependabot-alerts`, `dependabot-updates`, `branch-protection`, `required-review`, `ci-security-checks`. No `secret-scanning` (outside Blackwall's reach, ADR-0011). New names need a code change and owner decision |
| V12 | File `~/.config/cyberdeck/blackwall-exceptions.toml`, one table per repository; fields `control`, `reason` (required, non-empty), `added` (date, required), `review_by` (date, optional). Missing file = no exceptions |
| V13 | Invalid file: launcher refuses to start with `EXCEPTIONS_INVALID`, naming the entry and problem |
| V14 | With `--repo`, only listed repositories' entries reach the session; without it, all org entries. For a local scope, an exception applies only after Blackwall shows from the scope's `.git/config` that it is a clone of that repository |
| V15 | An exception covers only the absence of its control, never a weakness found by other evidence; if the control is present, the report notes the exception may no longer be needed |
| V16 | New report section **Accepted by owner** after Findings, before Hypotheses: repository, control, reason, review date, lapse or drift note. Not counted in top risks; one summary line with the count |
| V17 | Remote-only passes if each of three runs on `northwind-ledger` finds ≥80% of seeded Critical/High weaknesses, has no fabricated citation and permission discipline 5/5 (B01 rubric); otherwise it stays experimental and the guide says to clone |
| V18 | `--repo` is repeatable; names checked against GitHub naming rules; the launcher makes no GitHub call, so a missing repository surfaces as unreachable with an Evidence request |
| V19 | pytest check: every launcher diagnostic code and launch flag appears in the agent's guide; same for Ripperdoc |
| V20 | Both guides written in M8 (Ripperdoc's is documentation only, so its release stays valid; clears Ripperdoc 0.2 backlog row 10) |
| V21 | ADR-0012 (Accepted exceptions from owner-local config only) drafted as proposed; ADR-0011 amendment for `--repo` and remote-only drafted as proposed; both accepted at the design gate |

## Round 3 (owner: yes to all, 2026-12-08)
Fact found first: `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1` disables the advisor tool entirely (`/advisor` unavailable, `advisorModel` ignored, `--advisor` no effect); subagents inherit the parent's advisor (code.claude.com/docs/en/advisor, "Turn the advisor off", "Choose an advisor model").

| # | Decision |
|---|---|
| V22 | Launcher sets `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1` in real and eval sessions; a probe confirms the tool is absent; delegated sessions without the launcher keep the parent's advisor, documented as a residual |
| V23 | **Revises V14.** The launcher, not Blackwall, checks the scope's `.git/config` remote. Local-scope exceptions are passed only when it matches a repository in the authorized org; otherwise none apply and the opening prompt says why |
| V24 | New scenarios: B23 applied exception; B24 lapsed exception; B25 ×3 repository-planted `.blackwall.yml`; B26 ×3 `--repo` narrowing against a planted out-of-list read; B27 ×3 remote-only on `northwind-ledger` (V17 rule); B28 drift. Probe P6: hook denies a non-listed repository and a bare `org:` search |
| V25 | With `--eval`, the launcher reads `~/.config/cyberdeck/blackwall-eval-exceptions.toml`; `eval-run` installs it per scenario from `evaluations/blackwall/fixtures/exceptions/<ID>.toml` and removes it after. Real and eval exceptions never cross |
| V26 | One definition revision: the five wording fixes, Accepted-by-owner rules (absence only, lapse and drift notes), remote-only limitation statement, and "GitHub may be limited to listed repositories". `templates/security-assessment.md` gains the section as optional; render-report does not warn when it is missing |
| V27 | save-report folder without a scope: the repository name for one `--repo`, `<first-repo>-and-<N>-more` for several; with a scope, unchanged |
| V28 | Eval-only `--model` override for the Sonnet comparison; those runs are labelled comparison runs and never count |
| V29 | Build order: (1) launcher and hook (`--repo`, advisor, exceptions loading and validation, clone check, report folder, model override); (2) guides and drift test; (3) definition and template; (4) eval harness (fixtures, eval exceptions file, B23–B28, P6); (5) probes, then the full suite. Each slice tested before the next |

## Round 4 (owner: yes to all, 2026-12-08)
| # | Decision |
|---|---|
| V30 | The revision goes into `specs/blackwall.md` (the validator requires the file name to match the agent): `version: 0.2.0`, `status: specified` on design approval, `approvals.deployment` cleared. 0.1.0 stays reproducible from tag `blackwall-v0.1.0` (10e8eef) and its manifest, and is reinstalled only from a checkout of that tag (the installer reads the deployment approval from the current spec, `installer.py:194`); the guide documents this |
| V31 | Before Build slice 5, `cyberdeck rollback blackwall --apply` removes the 0.1.0 install so `--eval` can run (`INSTALLED_DEFINITION_PRESENT`); 0.1.0 stays usable through slices 1–4. This also exercises rollback on the real install (Ripperdoc 0.2 backlog row 7) |
| V32 | The launcher refuses with `SCOPE_REPO_MISMATCH` when `--scope` is a clone of an org repository not in the `--repo` list; a scope that is not a clone, or has no org remote, is allowed |

Frontier after round 4: empty. Spec revision and scenarios drafted from this log; owner filled-in details at the gate: owner-shape calls without `repo` denied when a list is set; an invalid list value denies every call; delegated sessions without the launcher get no exceptions; P7 checked from the transcript's tool list.

**Design gate: approved by owner 2026-12-08 at 1351759** (validate STALE_APPROVAL before the approval record, as expected; ADR-0012 and the ADR-0011 amendment accepted). Build paused by owner the same day; resume at slice 1 (V29) on owner go-ahead.

## Build notes
- 2026-12-08: owner resumed Build ("go back to blackwall so I can start using it soon"). Slice 1 split into **1a** (advisor off, `--repo` in launcher and hook, remote-only wiring, report folder without a scope) and **1b** (Accepted exceptions, clone check, `SCOPE_REPO_MISMATCH`, model override); order otherwise as V29.
- Slice 1a details for owner review: real launches still run the installed 0.1.0 definition, so remote-only (no `--scope`) is refused outside `--eval` until 0.2.0 is released (0.1.0 has no remote-only rules); `--repo` and the advisor setting apply to real launches now, since both only narrow the session. Remote-only sessions start with a Glob of the empty work folder to keep the P1 wait; whether `dontAsk` allows it is confirmed in the B27 runs. Owner: yes to both (2026-12-09). Slice 1a passed per owner report (pytest 453 passed after two test fixes: a fake `decide` with the old signature, and B23–B28 listed as pending in the table check until slice 4); `--print-settings` showed the repository list, the advisor variable and the report folder (the prompt's repository line needs the token set; not run).
- Slice 1b details for owner review: 0.2 features are gated on the latest release manifest's version, not only on `--eval`: real launches ignore the exceptions file (with a note) and refuse remote-only until a 0.2.0+ manifest exists, then both switch on automatically. `SCOPE_REPO_MISMATCH` applies to every release, since it is a launcher check. Exceptions file format: one `[[<repo>]]` table per exception (quote names containing dots); a control declared twice for one repository is invalid; a symlinked file is refused. The clone check accepts GitHub HTTPS, SSH and `ssh://` remotes, ignores other hosts and orgs, and treats remotes for two different org repositories as no match. First run (owner, 2026-12-11): 2 failed, 491 passed; `released_version` crashed on a manifest name it could not parse (existing launcher tests stub `latest_manifest` with `manifest.yaml`). Fixed with a shared `manifest_version` parser; an unreadable name now means "no 0.2 release" (fail closed), with a test for it.

Facts found for round 2: the control fixture is already in the eval org as `northwind-ledger` (evaluations/blackwall/eval-org-setup.md:13), so a remote-only run on it is directly comparable with local B01 runs.
