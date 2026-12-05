# M1 Foundation — learning note
Date: 2026-12-05 | Harness: Claude Code 2.1.332 | Model: Claude Opus 5.5 (development session, not Ripperdoc)

## Question / hypothesis
Is the design baseline internally consistent, and do the installed upstream skills match what the spec assumes?
Hypothesis: the skills are installed and usable as specified; only versions need pinning.

## Experiment
1. Read every design document; compared spec, glossary, ADRs and backlog against each other.
2. Inventoried `~/.claude/skills`, `~/.agents/skills` (+ `.skill-lock.json`) and installed plugins. Metadata only; no credentials read.
3. Computed git tree hashes of installed skill folders and compared them with upstream tree hashes via read-only GitHub API calls.
4. Read the installed skill text (as data) to map transitive dependencies and side effects.
5. Checked current subagent frontmatter documentation (Context7: code.claude.com sub-agents page).
6. Ran the decision review through the `grilling` and `domain-modeling` skills (invoked via the Skill tool).

## Observed outcome
- Skills were installed twice: `~/.agents/skills` symlinks and the `mattpocock-skills` plugin, both at 49dd158; upstream was 47 commits ahead. Owner then upgraded the `~/.agents` copy to f72828b (verified by tree hash) and approved removing the stale plugin.
- Transitive chain larger than specified: wayfinder → grilling, domain-modeling, research, prototype, setup-matt-pocock-skills.
- Upstream behaviour conflicts found by reading, not running: wayfinder pushes research branches; grilling assumes a live user and sub-agent dispatch; domain-modeling's ADR format diverges from the repo template.
- Docs confirm skills with `disable-model-invocation` cannot be preloaded into a subagent, so grill-with-docs and wayfinder are user entry points only.
- Glossary had a term collision (workshop/expedited vs teaching/concise) inside "Operating mode".
- Spec and backlog disagreed on which milestone owns the Python lockfile.

## Trade-offs
- Pin latest (f72828b) vs previously installed (49dd158): chose latest because the owner had already upgraded and provenance verified; neither revision is behaviourally tested.
- Repo ADR template vs upstream minimal format: kept Status and supersession for an auditable evidence trail; upstream's ADR-worthiness test adopted.
- grill-with-docs required vs recommended: recommended, because requiring a pure wrapper adds a failure mode without adding capability.

## Mistakes
- First draft of dependencies.yaml had an unquoted `: ` in a plain scalar. PyYAML is not installed yet; caught by parsing with system Ruby. Lesson: until M2 tooling exists, validate YAML with whatever parser is available and say which.

## Conclusion
"Installed" is not "pinned": a skill can exist in two places, at a stale revision, with dependencies the spec never listed. Provenance (files match upstream) and behaviour (skills work in our workflow) are separate claims and are recorded separately.

## Next experiment
M2: decide ADR-0008, initialise minimal uv tooling with a lockfile and pytest, and write fixture schema checks for spec frontmatter, including the parse failure above as a regression case.
