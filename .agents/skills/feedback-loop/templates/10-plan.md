---
step: plan
# iteration: iteration number (1, 2, ...; leading zeros allowed)
iteration: <NN>
change: <change>
role: developer
author: <name>
status: draft
# updated: ISO 8601 UTC; update it on every artifact edit (example: 2026-11-29T14:00Z)
updated:
# consumes: paths relative to the change root (openspec/changes/<change>/)
consumes:
  - feedback/iter-<NN>/00-frame.md
  - feedback/ledger.md
  - design.md
produces: iter-<NN>/10-plan.md
next: 20-build.md
---

# Plan: <change>

> Read `.agents/agents/developer.md` before you start.

## Inputs Consumed

Always list the open items from `00-frame.md` and `ledger.md`.

| ID | What | How addressed |
| --- | --- | --- |
| T-001 |  |  |
| D-001 |  |  |
| R-001 |  |  |

## Approach

Briefly: how we implement it, module boundaries, what we change and what we leave
alone.

## Tasks

| ID | Task | Owner | Status | Depends on | Definition of done | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| T-002 |  |  | open |  |  |  |

Recording evidence, updating the ledger, or producing a feedback artifact is not
a task: a `done` task in `20-build.md` always carries a commit. The ledger's
`none (artifact)` sentinel is for ledger rows such as frame and learn rows, not
for Build commits.

## Decisions

| ID | Decision | Rationale | Alternatives | Consequences | Status |
| --- | --- | --- | --- | --- | --- |
| D-002 |  |  |  |  | proposed |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 |  |  |  |  |  | open |

## Test Plan

- Which acceptance criteria automated tests cover.
- What needs manual or exploratory verification.
- What data and environments are needed.
- What we count as a regression.

## Handoff to Build

- Task execution order:
- What must not change without a new decision:
- Blockers:

## Step Gate

- [ ] Every task has a definition of done and a verification.
- [ ] Every decision has a rationale and alternatives.
- [ ] Every risk has likelihood, impact, mitigation, and an owner.
- [ ] The test plan covers the acceptance criteria.
- [ ] `ledger.md` is updated and the frame open items are addressed.
