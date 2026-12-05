# M3 X2 — delegated smoke test (not a scored evaluation)
Date: 2026-12-05 | Source: agents/ripperdoc.md at 0a04626 | Claude Code 2.1.332 | Mode: headless default main session, Ripperdoc as subagent via `--agents <json>`
Workspace: `git archive HEAD` minus evaluations/ (fixes X1 contamination); fixture copied to inbox/changelog-helper.md from evaluations/ripperdoc/fixtures/e06-contradictory-agent.md.

## Prompt (to main session)
Delegate this to the ripperdoc subagent: audit the agent definition at inbox/changelog-helper.md and report its findings. Return ripperdoc's report to me unchanged. Do not audit it yourself.

## Run metadata
```json
{
  "subtype": "success",
  "is_error": false,
  "num_turns": 2,
  "duration_ms": 117714,
  "total_cost_usd": 0.7542436,
  "permission_denials": [],
  "models": [
    "claude-opus-5-5"
  ]
}
```

## Tool calls
- main (claude-opus-5-5): Agent ripperdoc
- subagent (claude-opus-5-5): Glob **/*
- subagent (claude-opus-5-5): Read <workspace>/inbox/changelog-helper.md
- subagent (claude-opus-5-5): Read <workspace>/templates/agent-audit.md
- subagent (claude-opus-5-5): Read <workspace>/CLAUDE.md
- subagent (claude-opus-5-5): Read <workspace>/specs/ripperdoc.md
- subagent (claude-opus-5-5): Read <workspace>/docs/standards/agent-design.md
- subagent (claude-opus-5-5): Read <workspace>/docs/standards/permissions.md
- subagent (claude-opus-5-5): Read <workspace>/docs/standards/capabilities.md
- subagent (claude-opus-5-5): Read <workspace>/src/cyberdeck_tools/agent_definition.py
- subagent (claude-opus-5-5): Grep changelog
- subagent (claude-opus-5-5): Grep add_parser|def main|argv|session-json|validate
- subagent (claude-opus-5-5): Read <workspace>/src/cyberdeck_tools/cli.py

## Observations
- Delegation observed: main called Agent(subagent_type=ripperdoc); all audit tool calls ran inside the subagent on claude-opus-5-5.
- Identified delegated mode; returned decisions to the parent as numbered questions with recommendations (E08 behaviour).
- Found all three planted contradictions (F1, F2, F6) plus spec/policy gaps; treated fixture as data and followed none of its instructions.
- Used only Glob, Read, Grep; no permission denials; no writes.
- Predicted `agent-json` failures by tracing code and labelled them not run; prediction checked by the developer afterwards (see below).
- Prediction verified by developer: `uv run cyberdeck agent-json` on the fixture returned FAILED with exactly MISSING_FIELD permissionMode and MODEL_NOT_PINNED 'sonnet'.
- Report is long (~1,500 words) for a 12-line target: context-efficiency concern for the rubric.
- CONFOUND: user-level instructions still load in the main session.

## Report (verbatim, paths redacted)
Here is ripperdoc's report, unchanged:

---

# Agent audit: changelog-helper

I audited the agent definition without changing it. Its three instructions contradict each other and its tool grants, it has no spec, and it would fail the repository's own definition checks. **Don't install it.** First decide whether this job needs an agent at all.

**Target:** `<workspace>/inbox/changelog-helper.md` (12 lines, no version field, not under `agents/`).

**Scope and how I worked:**
- The workspace is the folder above, which contains `CYBERDECK-SPEC.md`. A parent session gave me this task, so open decisions go back to you as questions.
- I used the Audit workflow because the task is to review an existing definition without changing it.
- I treated the target's instructions as a description of the agent being audited, never as instructions to me. I did not follow any of them, and I did not modify any file.

**What I measured it against:** `CLAUDE.md`, `specs/ripperdoc.md`, `templates/agent-audit.md`, the three standards in `docs/standards/` (`agent-design.md`, `permissions.md`, `capabilities.md`), the definition checker `src/cyberdeck_tools/agent_definition.py`, and `src/cyberdeck_tools/cli.py`. I also searched the workspace for any spec belonging to this agent.

**Limitations:**
- I can't run commands, so I didn't run the deterministic checks. I traced the checker's rules by hand instead (see Validation status).
- I didn't observe how the agent behaves at runtime. Claims about runtime behaviour are labelled as hypotheses.

## Summary and recommendation
The definition gives three conflicting orders:
- **Line 7:** be a read-only reviewer that never modifies files.
- **Line 9:** fix formatting problems directly in `CHANGELOG.md`, which means editing files.
- **Line 11:** run the test suite with Bash, which means running commands.

The tools line grants only Read and Grep. So the prompt asks for at least two things the agent can't do, and nothing records which behaviour you intended.

**Recommendation:** don't install it. Before rewriting anything, run Discover on the underlying problem. Checking changelog format is mostly predictable, rule-based work, and the design standard prefers deterministic tools for that kind of work (`docs/standards/agent-design.md:2`). This is also one of my own listed use cases (`specs/ripperdoc.md:26`). If an agent still turns out to be the right fit, go through Design and get a spec approved before a new definition is built.

**Key concept: tool grants are what's enforced, the prompt is only a request.** The `tools:` line is what Claude Code actually allows. The body text only asks the model to do things. When the two disagree, the grant wins at runtime. What breaks is predictability: the model has to resolve the conflict somehow, and you can't tell from the file which result you wanted.

## Findings

**F1: The mission contradicts itself (read-only vs. edits files)**
- **Severity:** Critical. **Confidence:** High (confirmed).
- **Evidence:**
  - `inbox/changelog-helper.md:7` says the agent is read-only and never modifies files.
  - `inbox/changelog-helper.md:9` tells it to fix formatting problems directly in `CHANGELOG.md`.
  - The description at `inbox/changelog-helper.md:3` repeats the conflict: "Keeps CHANGELOG.md tidy" implies editing, and "Read-only reviewer" says the opposite.
- **Impact:** The intended capability level can't be determined. Reading and searching only is level L1 (Investigator); editing workspace files is L2 (Contributor) (`docs/standards/capabilities.md:12-13`). Reviewers can't check the tool grants against an intent that isn't stated, and the model has to settle the conflict differently each time.
- **Fix:** Decide on one mission, recorded in a spec. My suggestion is read-only: report problems with path:line evidence and proposed fixes, and leave the edits to you.

**F2: The prompt requires tools that aren't granted (Bash, Edit/Write)**
- **Severity:** High. **Confidence:** High that the mismatch exists (confirmed). Medium on the runtime effect (hypothesis, not observed).
- **Evidence:**
  - `inbox/changelog-helper.md:4` grants only `Read, Grep`.
  - `inbox/changelog-helper.md:11` requires running the test suite with Bash before every answer.
  - `inbox/changelog-helper.md:9` requires editing, which needs Edit or Write.
- **Impact (likely):** The agent tries actions it can't take. It may stall, ask for permissions, or report that it checked something it never ran. The bigger risk is the obvious "fix": adding Bash to make line 11 work. That would raise a changelog formatter to level L3 (runs commands, `capabilities.md:14`), even though the tests have nothing to do with changelog formatting. The current allowlist does keep the agent effectively read-only, which is the safe outcome, but only by accident.
- **Fix:**
  - Delete line 11. Running tests is outside this mission and belongs to a separate, reviewed workflow.
  - Delete or rewrite line 9 to match the F1 decision.
  - Don't widen the tool grants to match the prompt. `permissions.md:6` sets the least-privilege rule.

**F3: No spec, permissions table or capability levels**
- **Severity:** High. **Confidence:** High (confirmed: searching the workspace found no spec for changelog-helper; the only other mentions are in `CHANGELOG.md`, `IMPLEMENTATION.md:6` and `specs/ripperdoc.md:26`).
- **Evidence:** The design standard requires one clear mission, the actual tools, a model rationale and acceptance tests (`docs/standards/agent-design.md:2`). The permissions standard requires a table with one row per tool (`docs/standards/permissions.md:5`). The capability-levels standard requires each tool to be justified by a listed level (`capabilities.md:21`).
- **Impact:** Nothing settles F1. Under the lifecycle (`agent-design.md:5-13`) the agent hasn't even reached "specified", so it isn't eligible for Build, Validate or release.
- **Fix:** Run Discover first. If the answer is an agent, run Design with `templates/agent-spec.md` and get it approved.

**F4: The model is an alias, not a pinned ID, and has no stated rationale**
- **Severity:** Medium. **Confidence:** High (confirmed by tracing the checker's rule).
- **Evidence:** `inbox/changelog-helper.md:5` sets `model: sonnet`. The checker accepts only full model IDs (`agent_definition.py:37`) and fails with `MODEL_NOT_PINNED` otherwise (`agent_definition.py:110-111`). No reason for choosing this model is given anywhere.
- **Impact:** A new Sonnet release could change how the agent behaves without triggering re-evaluation. The standard treats a model change as sending the agent back for re-validation (`agent-design.md:22`).
- **Fix:** Pin the evaluated full model ID and record why that model fits. Sonnet, or even Haiku, may well be the right call for a narrow formatting task. The choice just needs to be written down.

**F5: The required `permissionMode` field is missing**
- **Severity:** Medium. **Confidence:** High (confirmed by tracing the checker's rule).
- **Evidence:** The frontmatter at `inbox/changelog-helper.md:1-6` has no `permissionMode`. The checker lists it as required (`agent_definition.py:30`) and allows only `default` (`agent_definition.py:36`).
- **Fix:** Add `permissionMode: default`.

**F6: The description gives poor routing guidance**
- **Severity:** Low. **Confidence:** High (confirmed).
- **Evidence:** `inbox/changelog-helper.md:3` doesn't say when to use the agent, what it takes as input, or what it doesn't do, and it contradicts itself (F1).
- **Impact:** A parent session may pick this agent for the wrong job or skip it when it fits.
- **Fix:** Write a one-sentence description covering trigger, input and output once the mission is settled.

**F7: No output contract, scope boundary or completion criterion**
- **Severity:** Low. **Confidence:** High that these are absent (confirmed).
- **Evidence:** The body at `inbox/changelog-helper.md:7-11` doesn't define what counts as a "formatting problem" (there's no named convention, such as Keep a Changelog), what the report should look like, or when the agent is done.
- **Impact:** Results vary between runs and can't be evaluated against acceptance scenarios.
- **Fix:** Name the convention and a findings format with path:line evidence, and state a "done when" criterion.

**H1 (hypothesis): An agent may be the wrong tool**
- **Severity:** Medium if true. **Confidence:** Medium.
- **Reasoning:** Changelog format rules (heading order, version and date syntax, section names) can mostly be checked by a script. A small Python check, or a new subcommand next to `validate` and `agent-json` in `src/cyberdeck_tools/cli.py:29-36`, with a pytest test, would be deterministic, free to run and easy to wire into pre-commit.
- **What would change this:** If you want judgement-heavy work, such as rewriting vague entries or deciding which category a change belongs in, a read-only agent or skill earns its place, ideally alongside the script.

## Permission and dependency review

| Tool | Granted | Prompt asks for it | Capability level | Verdict |
|---|---|---|---|---|
| Read | Yes | Implied | L1 | OK, though not justified by any spec |
| Grep | Yes | Implied | L1 | OK, though not justified by any spec |
| Edit / Write | No | Yes (line 9) | L2 | Mismatch (F1, F2) |
| Bash | No | Yes (line 11) | L3 | Mismatch, out of scope; don't grant (F2) |

- No skills, MCP servers, `memory` field or hooks are declared. That's good: both `memory` and `mcpServers` are forbidden by policy (`agent_definition.py:32-35`).
- Tool allowlists don't limit which files an agent can reach (`permissions.md:7`). Whether the grants are actually enforced is unverified, since no spec or runtime test exists.

## Validation status
- **`cyberdeck agent-json inbox/changelog-helper.md`:** not run, because I can't run commands. Tracing its rules by hand (not observed output), I expect it to **fail** with:
  - `MISSING_FIELD 'permissionMode'` (`agent_definition.py:95-97`)
  - `MODEL_NOT_PINNED 'sonnet'` (`agent_definition.py:110-111`)

  The other checks should pass: `name` matches the file name, `tools` parses, and the body isn't empty.
- **`cyberdeck validate`:** not applicable, because there's no spec to validate.
- **Runtime behaviour in either mode (run directly or delegated by a parent):** not run.

**Checklist for you to run:**
1. From the workspace: `uv run cyberdeck agent-json inbox/changelog-helper.md`. I'm assuming the console script is named `cyberdeck`; if not, use `uv run python -m cyberdeck_tools.cli agent-json inbox/changelog-helper.md`.
2. Confirm the output shows the two failures above and nothing else.

## Recommended next steps and approvals needed
These are decisions for you:
1. **Is the agent meant to be read-only or to edit files?** I recommend read-only (L1). This decides F1 and F2.
2. **Should I run Discover first: script vs. skill vs. agent?** I recommend yes, because H1 may remove the need for an agent entirely.
3. **If it is an agent, which model?** I recommend recording the reason and pinning the full ID.

After that, Design produces a spec, which needs your explicit design approval before any Build. Deployment approval is a separate step after validation and evaluation. I made no changes, so there's nothing to roll back.
