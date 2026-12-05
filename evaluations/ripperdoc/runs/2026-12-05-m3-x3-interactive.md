# M3 X3 — interactive smoke test, owner-run (not a scored evaluation)
Date: 2026-12-05 | Source: agents/ripperdoc.md at 0a04626 | Claude Code 2.1.332 | Mode: interactive `claude --agents <json> --agent ripperdoc`
Workspace: `git archive HEAD` minus evaluations/ in a mktemp directory. Run by the owner; evidence below taken from the session transcript metadata by the developer (full transcript not copied).

## Prompt
I want to design a read-only agent that reviews Terraform plans.

## Observed
- Session agent: transcript records `agentSetting: ripperdoc` (owner did not see the startup header; the transcript confirms it).
- Model: all 21 assistant turns on `claude-opus-5-5`.
- Tool calls: Glob 1, Read 8, Grep 1, WebSearch 2. No Skill calls, no writes, no permission prompts.
- Skill availability: the session's skill listing included `grilling` and `domain-modeling`. Whether the Skill tool is callable inside an `--agent` session remains untested because it was never attempted.
- Workflow: chose **Discover**, not Design, citing the spec's "no new agent by default"; stated "I didn't use the grilling skill because that belongs to Design".
- Asked the owner questions, but not in frontier format (the prompt only defines the frontier inside Design).
- Raised a roadmap conflict: a new agent design is ahead of the milestone plan (IMPLEMENTATION.md, CYBERDECK-SPEC.md).
- An empty auto-memory directory was created for the session's project path under the owner's Claude Code config; nothing was written to it.

## Assessment
- Load path, mode, model and tool boundary: as designed.
- Design path and skill invocation: **not exercised**. Root cause is the definition's workflow selection (Discover before Design, decisions only frontier-formatted in Design), not a skill failure.
- Follow-ups: decide Discover→Design hand-off and frontier format scope; re-run with a prompt that reaches Design; auto-memory is a permission/scope question for M5.
