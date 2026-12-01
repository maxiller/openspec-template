---
step: learn
iteration: 1
change: add-password-reset
role: product-owner
facilitator: Product Owner
status: complete
updated: 2026-11-25T17:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/00-frame.md
  - openspec/changes/add-password-reset/feedback/iter-01/10-plan.md
  - openspec/changes/add-password-reset/feedback/iter-01/20-build.md
  - openspec/changes/add-password-reset/feedback/iter-01/30-verify.md
  - openspec/changes/add-password-reset/feedback/ledger.md
produces: iter-01/40-learn.md
next: iter-02/00-frame.md
---

# Learn: add-password-reset

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-004 | Scenario verification | All criteria confirmed |
| D-003 | Release | The release happened |
| R-003 | Old sessions | Carried over as an accepted risk |

## Result vs metrics

| Metric | Target | Actual | Conclusion |
| --- | --- | --- | --- |
| Share of successful resets | 90% | 93% | Target reached |
| Support requests | 5% | 6% | Close to target |

## What worked

- A one-time token with a TTL of 15 minutes.
- Automated tests for expiry and reuse.

## What did not work

- The failed-reset metric was not set up in advance.

## Tasks

| ID | Task | Owner | Status | Definition of done |
| --- | --- | --- | --- | --- |
| T-005 | Add a failed-reset metric | Developer | open | Metric on the dashboard |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-004 | Keep the TTL at 15 minutes | The metric showed no problems | Reduce to 5 minutes | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-003 | Old sessions stay active | Medium | Medium | Accept or invalidate in the next cycle | Product Owner | accepted |

## Input for Next Cycle

- New hypotheses: invalidating old sessions will improve security.
- What to verify first: the effect on retention.
- Which OpenSpec artifacts to update: specs/auth, backlog.
- What to archive: add-password-reset after T-005.

## Step Gate

- [x] The actual result is checked against the frame metrics.
- [x] The keep/revert decisions are recorded.
- [x] Open tasks and risks have owners.
- [x] An input for the next frame is formed.
- [x] `ledger.md` and the OpenSpec artifacts are updated.
