# Agent design standard
Prefer deterministic tools for deterministic work. Compare reuse, composition, new skill and new agent. One clear mission, capabilities/non-goals, decisions, workflow contracts, context and output constraints; specify actual tools and model rationale; include skill provenance and acceptance tests. Maintain spec metadata independently of runtime YAML. No global installation without approval. Document important design trade-offs through ADRs (see docs/adr/README.md for when).

## Lifecycle
Stages: concept → specified → implemented → validated → evaluated → released.

| Stage | Entry evidence |
|---|---|
| specified | Owner design approval recorded in `approvals.design` (date, revision). |
| implemented | Agent definition exists and maps to the spec. |
| validated | Deterministic checks pass; no permissions row has `unverified` enforcement. |
| evaluated | Acceptance suite meets the evaluation standard with no critical failures. |
| released | Owner deployment approval recorded in `approvals.deployment` for the exact artifact hash. |

## Regression
A change sends the spec back to the **earliest stage whose evidence it invalidates**:

| Change | Regress to |
|---|---|
| Spec contract (mission, workflows, permissions, gates, acceptance) | specified, and a fresh design approval is required |
| Agent definition | implemented |
| Pinned upstream skills, Claude Code version, or model | validated, and re-evaluation is required |

Any of these after release blocks the next deployment until re-verified. Recording the regression is part of the change, not a follow-up.
