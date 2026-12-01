---
step: learn
# iteration: iteration number (1, 2, ...; leading zeros allowed)
iteration: <NN>
change: <change>
role: product-owner
facilitator: <name>
status: draft
# updated: ISO 8601 UTC; update it on every artifact edit (example: 2026-11-29T14:00Z)
updated:
# consumes: paths relative to the change root (openspec/changes/<change>/)
consumes:
  - feedback/iter-<NN>/00-frame.md
  - feedback/iter-<NN>/10-plan.md
  - feedback/iter-<NN>/20-build.md
  - feedback/iter-<NN>/30-verify.md
  - feedback/ledger.md
produces: iter-<NN>/40-learn.md
next: iter-<NN+1>/00-frame.md
---

# Learn: <change>

> Read `.agents/agents/product-owner.md` before you start.

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-010 |  |  |
| D-010 |  |  |
| R-010 |  |  |

## Result vs metrics

| Metric | Target | Actual | Conclusion |
| --- | --- | --- | --- |
|  |  |  |  |

## What worked

- 

## What did not work

- 

## Tasks

Follow-up tasks for the next cycle or the current backlog.

| ID | Task | Owner | Status | Definition of done |
| --- | --- | --- | --- | --- |
| T-020 |  |  | open |  |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-020 | keep / revert / change |  |  | accepted |

## Risks

Systemic and carried-over risks.

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-020 |  |  |  |  |  | open |

## Input for Next Cycle

- New hypotheses:
- What to verify first:
- Which OpenSpec artifacts to update: proposal / specs / backlog.
- What to archive or close.

## Step Gate

- [ ] The actual result is checked against the frame metrics.
- [ ] The keep/revert decisions are recorded.
- [ ] Open tasks and risks have owners.
- [ ] An input for the next frame is formed.
- [ ] `ledger.md` and the OpenSpec artifacts are updated.
