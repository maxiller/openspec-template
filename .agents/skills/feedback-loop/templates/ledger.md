# Feedback ledger: <change>

The single cycle register, spanning iterations. Updated by every step. Rows are
not deleted: only the status changes. IDs span the whole change.

If a section intentionally has no items, leave a single explicit "none" row with
a placeholder in the descriptive column (for example, `Task` = `None`); the
service columns (`Iteration`, `Status`) do not affect recognizing such a row.

## Tasks

| ID | Iteration | Task | Owner | Status | Step | Definition of done | Evidence | Commit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T-001 | 1 |  |  | open |  |  |  |  |

## Decisions

| ID | Iteration | Decision | Rationale | Alternatives | Status | Step | Date | Commit/ADR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-001 | 1 |  |  |  | proposed |  |  |  |

## Risks

| ID | Iteration | Risk | Likelihood | Impact | Mitigation | Owner | Status | Step |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-001 | 1 |  |  |  |  |  | open |  |

## Step log

| Iteration | Step | Artifact | Role | Status | Date | Comment |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | frame | `iter-<NN>/00-frame.md` | product-owner | draft |  |  |
| 1 | plan | `iter-<NN>/10-plan.md` | developer | pending |  |  |
| 1 | build | `iter-<NN>/20-build.md` | developer | pending |  |  |
| 1 | verify | `iter-<NN>/30-verify.md` | tester | pending |  |  |
| 1 | learn | `iter-<NN>/40-learn.md` | product-owner | pending |  |  |
