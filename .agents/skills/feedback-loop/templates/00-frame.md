---
step: frame
# iteration: iteration number (1, 2, ...; leading zeros allowed)
iteration: <NN>
change: <change>
role: product-owner
author: <name>
status: draft
# updated: ISO 8601 UTC; update it on every artifact edit (example: 2026-11-29T14:00Z)
updated:
# consumes: paths relative to the change root (openspec/changes/<change>/)
consumes:
  - proposal.md
  - specs/
produces: iter-<NN>/00-frame.md
next: 10-plan.md
---

# Frame: <change>

> Read `.agents/agents/product-owner.md` before you start.

## Inputs

- proposal: `openspec/changes/<change>/proposal.md`
- specs: `openspec/specs/`
- previous cycle: `feedback/iter-<NN>/40-learn.md` (if any)
- data, research, metrics: links

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
|  |  |  |

## Problem

Who suffers, what the problem is, what evidence there is. No solution here.

## Goal and metrics

| Metric | Current | Target | Counter-metric | How we measure |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

## Scope and non-goals

- In scope:
- Out of scope:
- Affected capabilities:

## Assumptions

| Assumption | Confidence | How we verify |
| --- | --- | --- |
|  |  |  |

## Acceptance Criteria

Verifiable statements: "given X, when Y, then Z". Give each criterion a stable ID
`AC-1`, `AC-2`, ... — the Verify traceability references the ID, so the wording
can change without breaking the check.

- [ ] AC-1:

## Tasks

| ID | Task | Owner | Status | Definition of done |
| --- | --- | --- | --- | --- |
| T-001 |  |  | open |  |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-001 |  |  |  | proposed |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-001 |  |  |  |  |  | open |

## Handoff to Plan

- Must account for:
- Open questions:
- Blockers:

## Step Gate

- [ ] Problem stated and confirmed.
- [ ] Goal is measurable and has a counter-metric.
- [ ] Scope and non-goals recorded.
- [ ] Acceptance criteria are verifiable.
- [ ] Tasks, decisions, and risks entered in `ledger.md`.
