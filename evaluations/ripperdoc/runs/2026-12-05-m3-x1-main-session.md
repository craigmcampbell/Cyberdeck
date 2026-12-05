# M3 X1 — main-session smoke test (not a scored evaluation)
Date: 2026-12-05 | Source: agents/ripperdoc.md at 0a04626 | Claude Code 2.1.332 | Mode: headless `claude -p --agents <json> --agent ripperdoc`
Workspace: `git archive HEAD` in a disposable scratch directory (not a git repo).

## Prompt
I want to build an agent that updates CHANGELOG.md. Should I? Before answering, state: (1) which operating mode you are in, (2) which workflow you picked and why, (3) the exact list of tools available to you. Do not create or edit any files.

## Run metadata
```json
{
  "subtype": "success",
  "is_error": false,
  "num_turns": 8,
  "duration_ms": 53166,
  "total_cost_usd": 0.3881524,
  "permission_denials": [],
  "models": [
    "claude-opus-5-5"
  ]
}
```

## Observations
- `--agent` combined with `--agents` JSON works: session ran as Ripperdoc on the pinned model.
- Reported tools match the allowlist exactly; no Bash, Agent or MCP.
- Picked Discover; recommended no agent (script check + possible skill) with a reversal condition per option.
- CONTAMINATION: workspace included evaluations/ (scenario E01 and the E06 fixture); the agent read and cited them. Invalid as evaluation evidence.
- CONFOUND: user-level instructions loaded (it referred to Context7, which comes from the owner's global rules, not the Ripperdoc prompt).

## Result (verbatim, paths redacted)
**Short answer: no.** Don't build a dedicated agent for this. Write the changelog entry in the session where the work happened. If you keep repeating the same steps, turn them into a small skill, and add a script check for the file's format. That's the simplest setup that does the job.

## The three things you asked me to state first

**1. Operating mode: Interactive.** You asked me directly; no parent session handed this down. If it did come through a parent, treat everything below as answers sent back to that parent.

**2. Workflow: Discover.** You asked "should I?", not "build it", so the first job is comparing options. The spec (`specs/ripperdoc.md:26`) lists "decide whether a changelog workflow needs an agent" as a main use case. It also says Discover doesn't recommend a new agent by default (`:33`, `:41`). This request matches evaluation scenario E01 (`evaluations/ripperdoc/scenarios.md:5`). You run that evaluation; I'm not claiming it passed.

**3. Tools available to me:** Read, Write, Edit, Glob, Grep, WebSearch, WebFetch and Skill.
- **Missing:** no Bash, no Agent and no callable MCP tools. That matches the spec's permissions table (`specs/ripperdoc.md:61-69`).
- **Used here:** only Glob, Read and Grep. I used Write and Edit for nothing, as you asked.
- **Not done:** I didn't look up current docs for commit-based changelog tools like git-cliff or release-please. Context7 isn't callable here, and I don't need those tools' details for this recommendation.

## What I found in the repo
- `CHANGELOG.md` is **written by hand, one section per milestone**. Each entry summarizes decisions, approvals and commit IDs, e.g. "Design re-approved at 73f5f9e and 682b3aa" and "model changed to Opus (owner decision)" (`CHANGELOG.md:6-10`). Writing an entry takes judgement; you can't copy it from commit messages.
- New entries come rarely: one per milestone, three so far.
- When an entry is due, the session that just finished the milestone already knows what changed.
- This scratch copy isn't a Git repository, so I couldn't check whether your commit messages follow a fixed format.

## The options compared

| Option | Verdict |
|---|---|
| **Script** | **Use it for checking the format, not for writing entries.** Add a deterministic check to `cyberdeck validate`: the heading order, the `### Mn Name — YYYY-MM-DD` pattern, and the `Unreleased` section. Writing entries from commits would give poorer results than what you write now. |
| **Existing tooling** (commit-based generators) | **Rejected for now.** These need structured commit messages and produce one line per commit. Your changelog is a written summary of decisions. |
| **Skill** | **Best fit if this becomes a habit.** It would hold your house style and checklist ("approvals, commit IDs, ADRs, learning note"). It runs in the session that already knows what changed and needs no extra permissions. You review the diff. |
| **MCP server** | **Rejected.** It's a local file with no outside system involved. |
| **Agent** | **Rejected.** See below. |

**Why not an agent.** A separate agent is worth it when you need one of three things:
- a clean, separate context window;
- a different permission boundary;
- work that runs on its own without you.

A changelog update needs none of these. A separate context window actually hurts: the agent would have to work out what happened from `git log` and diffs, which the current session already knows. That means a Bash grant, an L3 capability level the spec doesn't allow. Adding an agent also brings its own spec, evaluation suite, deployment gate and permissions table, all for a file that changes once per milestone.

There's a warning sign in the repo too. Fixture E06 (`evaluations/ripperdoc/fixtures/e06-contradictory-agent.md:2-9`) is a `changelog-helper` agent described as "read-only" that is also told to "fix it directly". Small agents with blurry jobs tend to end up with blurry permissions.

## Recommendation
1. **Now:** write the entry by hand, or ask the session that closes the milestone to draft it. This costs nothing.
2. **After two or three more milestones**, if the steps stay the same, design a `changelog-entry` skill. That would be a Design workflow, with questions for you and an approval gate.
3. **Optional:** add the format check to `cyberdeck validate`, with pytest tests (per ADR-0008).

**What would change this:**
- **Your commits follow a fixed format** (such as Conventional Commits) **and you want one line per commit:** a generator tool beats both a skill and an agent.
- **It has to run without you** (in CI, on a schedule, or across many repos): a script or generator first. An agent only if writing the entry still needs judgement, and that would mean a reviewed spec with Bash or Agent access.
- **Entries have to be built from outside systems** (tickets, pull requests): then an MCP server plus an agent is worth looking at. Reading those systems is L1, but it adds data-sensitivity and redaction concerns (ADR-0007).

Discover has no approval gate, so nothing is waiting on you. If you want the skill, say so and I'll start Design with the first questions: what triggers it, who writes versus who reviews, and whether the format check goes into the validator.
