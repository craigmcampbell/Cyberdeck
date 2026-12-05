---
name: example
version: 0.1.0
status: concept            # concept | specified | implemented | validated | evaluated | released
category: example
target: claude-code
capabilities: [L1]         # docs/standards/capabilities.md; non-cumulative
model: opus               # alias = intent; justify per agent in the spec body; deployment pins the evaluated full ID
workflows: []
skills:
  required: []             # must appear in dependencies.yaml
  optional: []
evaluation:
  strategy: manual
  suite: evaluations/example/scenarios.md
approvals:
  design: null             # {date, revision, by: owner} required from `specified`
  deployment: null         # {date, revision, by: owner} required for `released`
---
# Agent specification
## Mission and use cases
## Scope and non-goals
## Functional requirements and workflow contracts
## Operating modes and context discovery
## Permissions
<!-- One row per tool; see docs/standards/permissions.md. Enforcement: verified (how) | unverified. -->
| Tool | Level | Action | Scope | Data sensitivity | Side effects | Approval | Prohibited targets | Enforcement |
|---|---|---|---|---|---|---|---|---|
## Dependencies and provenance
## Output contracts
## Approval gates and failure handling
## Acceptance scenarios
## Related ADRs
