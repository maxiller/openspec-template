---
step: verify
iteration: <NN>
change: <change>
role: tester
verifier: <name>
independent: true
status: draft
updated:
---

# Verify: <change>

## Verify Independence

- [ ] The verifier did not participate in this Build of the change.
- How is independence ensured: separate session / agent / human.

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-002 |  |  |

## Criteria Traceability

Scenarios: `openspec/changes/<change>/specs/` (after archiving, `openspec/specs/`); opt-out AC: `none (<kind>)`.
A "Verification stages" table is needed only with `x-verify-stages`; otherwise it is optional and its rows are
not validated.

| Acceptance Criterion | Spec scenario | Verification | Result | Evidence |
| --- | --- | --- | --- | --- |
| AC-1 |  |  |  |  |

## Evidence
Commands and results; residual risks; release recommendation. Changed IDs: D-010.

## Step Gate

- [ ] Every AC traced; blockers closed; risks owned; independent; stamped last by `--stamp-verify`.
