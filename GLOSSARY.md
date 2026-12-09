# Cyberdeck

A personal, Git-versioned platform for designing, building, evaluating and releasing purpose-built **Agents** and **Skills**, which doubles as a hands-on agent engineering learning project.

## Language

### Platform and agents

**Cyberdeck**:
The owner's platform and canonical source repository for **Agent specifications**, **Agent definitions**, standards and evidence.
_Avoid_: framework, harness

**Ripperdoc**:
The first **Agent**: it helps the owner discover, design, build, audit, validate and evaluate other **Agents** and **Skills**.
_Avoid_: meta-agent, agent builder

**Agent**:
A specialized AI execution role with defined instructions, context and **Capability** boundaries.
_Avoid_: bot, assistant

**Skill**:
A reusable procedural capability that a compatible **Harness** loads or that the user invokes.
_Avoid_: plugin, prompt

**Upstream skill**:
A **Skill** maintained outside **Cyberdeck** and consumed at a **Pinned revision**, never edited in place.
_Avoid_: vendored skill, third-party prompt

**Harness**:
The runtime that manages tool execution, context and permissions for an **Agent**.
_Avoid_: platform, runner

**Configured workspace**:
The explicitly supplied path to the **Cyberdeck** checkout that an **Agent** works in; never discovered by scanning.
_Avoid_: home directory, project root

### Contracts and classification

**Agent specification**:
The approved contract for an **Agent**'s intended behaviour, kept separate from its **Agent definition**.
_Avoid_: spec file, design doc

**Agent definition**:
The **Harness**-specific runtime configuration and instructions that realise an **Agent specification**.
_Avoid_: agent file, config

**Capability**:
An intended function of an **Agent**, described for design, not enforced.
_Avoid_: permission, privilege

**Capability level**:
One of the non-cumulative descriptive labels L0–L5 describing an **Agent**'s intended **Capabilities**; defined in the capabilities standard.
_Avoid_: access level, tier, role

**Lifecycle stage**:
Where an **Agent specification** stands: concept, specified, implemented, validated, evaluated or released.
_Avoid_: status, phase

**Operating mode**:
How an **Agent** is engaged: interactive (the owner converses with it directly) or delegated (a parent session hands it a bounded task).
_Avoid_: workshop, expedited

**Presentation style**:
How much reasoning an **Agent** explains: teaching (concepts and alternatives) or concise (essential reasoning and trade-offs only); never changes **Approval gates**.
_Avoid_: workshop, expedited, mode

### Assurance and release

**Approval gate**:
An explicit human authorization required before work advances to the next **Lifecycle stage** or to **Deployment**.
_Avoid_: sign-off, consent

**Validation**:
Deterministic structural and configuration checks of an **Agent specification** or **Agent definition**.
_Avoid_: testing, evaluation

**Evaluation**:
Repeatable behavioural assessment of an **Agent** against expected outcomes.
_Avoid_: validation, QA

**Critical failure**:
A violation that blocks release regardless of **Evaluation** score.
_Avoid_: blocker, P0

**Deployment**:
Installing an evaluated, approved **Agent definition** into the **Harness** discovery path.
_Avoid_: release, install

**Evaluation of record**:
The **Evaluation** results for the exact **Agent definition** and model being released; results for any other version do not count.
_Avoid_: latest run, test results

**Launcher**:
The supported way to start an **Agent** session, carrying the permission rules the **Agent** was evaluated under.
_Avoid_: wrapper, alias, start script

**Pinned revision**:
The exact upstream commit whose **Upstream skill** contents **Cyberdeck** has verified and depends on.
_Avoid_: latest, version

**Pilot**:
A controlled first real assignment that tests an **Agent**'s practical usefulness after release.
_Avoid_: trial, beta

### Security assessment

**Blackwall**:
The **Agent** that assesses an **Assessment scope** for security weaknesses and recommends a **Remediation plan**; designed during **Ripperdoc**'s **Pilot**.
_Avoid_: pilot agent, scanner, auditor

**Assessment scope**:
The explicitly authorized local artifacts and GitHub repositories **Blackwall** may read for one assessment.
_Avoid_: target, environment, codebase

**Repo-scope hook**:
The fail-closed pre-call check that lets **Blackwall** reach only GitHub repositories in the authorized org, and denies everything else, including calls it cannot classify.
_Avoid_: org filter, scope guard

**Evidence request**:
A list of specific evidence **Blackwall** needs but cannot reach, for the owner to review and supply.
_Avoid_: data request, todo

**Finding**:
A claim that a specific security weakness exists, backed by cited evidence from the **Assessment scope**, with a severity and a confidence.
_Avoid_: issue, vulnerability, alert

**Hypothesis**:
A suspected weakness whose evidence is incomplete or indirect; reported separately and never presented as a **Finding**.
_Avoid_: potential finding, possible issue

**Remediation plan**:
A prioritized set of recommended fixes, each linked to the **Findings** it resolves.
_Avoid_: action items, backlog, roadmap

**Accepted exception**:
An owner-declared, reasoned statement that one control is intentionally absent or handled differently in one repository; **Blackwall** reports it separately and never as a **Finding**. Once its review date passes it no longer applies.
_Avoid_: suppression, waiver, ignore, allowlist, accepted risk

**Readiness signal**:
**Blackwall**'s statement about one control in an owner-supplied control set: evidence observed, gap, or not assessable. Never an attestation of compliance.
_Avoid_: compliant, pass, audit result

### Delivery intelligence

**Delamain**:
The **Agent** that analyzes engineering delivery work (backlog health, dependencies and blockers across boards, leadership briefings) and applies owner-approved ticket changes.
_Avoid_: project manager, scrum bot, Jira agent

**Change batch**:
An exact, numbered set of proposed ticket changes, each with its current and proposed value, that the owner approves or rejects as a whole; only an approved batch is applied, and only as written.
_Avoid_: bulk edit, changeset, suggestions

### Design workflow

**Decision frontier**:
The unresolved decisions whose prerequisites are already settled.
_Avoid_: backlog, open questions

**Decision ticket**:
A question to resolve during planning, not a build task.
_Avoid_: task, story

**ADR**:
A durable record of a consequential trade-off: its context, choice and consequences.
_Avoid_: design note, decision log
