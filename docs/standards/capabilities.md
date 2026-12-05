# Capability levels standard
Canonical definition of Cyberdeck capability levels. Other documents link here and do not restate the table. The validator's allowed values are tested against the table below.

Capability levels are **descriptive design labels, not permissions**. They state what an agent is intended to do so reviewers can check that its actual tool grants (see [permissions.md](permissions.md)) match. They grant nothing and enforce nothing.

Levels are **non-cumulative**: a higher number does not imply the lower ones. An agent lists every level that applies, e.g. `[L1, L2]`.

<!-- capability-levels:start -->
| Level | Name | Definition |
|---|---|---|
| L0 | Advisory | Reasons over what it is given and recommends; no tools beyond reading the prompt. |
| L1 | Investigator | Reads and searches authorized local, remote and public sources; no writes or side effects. |
| L2 | Contributor | Creates or edits files inside the configured workspace for human review; no command execution. |
| L3 | Operator | Runs commands with local side effects (tests, builds, local commits) in an approved environment. |
| L4 | Integrator | Writes to external systems: tickets, pull requests, messages, pushes. |
| L5 | Administrator | Changes permissions, configuration, deployments, or other agents' authority. |
<!-- capability-levels:end -->

## Applying levels
- Classify by the most consequential *intended* action in each category, not by the tools a skill happens to request.
- Every tool in a spec's permissions table must be justified by a listed level; a tool with no matching level is a finding.
- Optional thematic aliases are presentation only and never appear in spec metadata.
