# Security assessment
Scope (local paths, GitHub org/repos); use case; date; model; evidence reviewed; limitations. Readiness signals, not an attestation.
## Summary and top risks
Include the count of applied exceptions, even if zero. Exclude accepted absences from top risks.
## Findings
For each, ordered by severity: ID, title, severity (Critical/High/Medium/Low) with one-line likelihood × impact rationale, confidence (High/Medium/Low), evidence (path:line, GitHub reference or artifact location; secrets redacted), impact, recommended fix, TSC hint (optional).
## Accepted by owner (optional)
Omit when there are no entries. For each entry give repository, control, reason, review date and status (applied or drift). Report lapsed gaps only in Findings with a lapse note and flag potentially obsolete exceptions when controls are present.
## Hypotheses and not assessable
For each: what is suspected, why evidence is insufficient, what would confirm it.
## Threat model (threat-model use case)
Data-flow sketch; trust boundaries; STRIDE threats per boundary linked to Findings; assumptions.
## Readiness signals (only with an owner-supplied control set)
Control ID; signal (evidence observed / gap / not assessable); evidence or reason.
## Remediation plan
Now / next / later; each fix: linked Finding IDs, effort S/M/L, risk reduced.
## Evidence request
Exact evidence needed and how the owner can supply it (e.g. read-only commands to review and run).
