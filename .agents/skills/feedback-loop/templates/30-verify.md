---
step: verify
# iteration: iteration number (1, 2, ...; leading zeros allowed)
iteration: <NN>
change: <change>
role: tester
verifier: <name>
independent: true
status: draft
# updated: ISO 8601 UTC; update it on every artifact edit (example: 2026-11-29T14:00Z)
updated:
# consumes: paths relative to the change root (openspec/changes/<change>/)
consumes:
  - feedback/iter-<NN>/20-build.md
  - feedback/iter-<NN>/00-frame.md
  - feedback/ledger.md
  - specs/
produces: iter-<NN>/30-verify.md
next: 40-learn.md
---

# Verify: <change>

> Read `.agents/agents/tester.md` before you start.

## Verify Independence

- [ ] The verifier did not participate in this Build of the change.
- Verifier:
- Build author:
- How is independence ensured: separate session / agent / human.

## Verification stages

This section is mandatory only when the change's `.openspec.yaml` declares
`x-verify-stages` (alias `verify_stages`). Allowed stages: `spec`, `code`,
`security`, `qa`; verdicts: `pass`, `skip` (only with a reason), `fail`
(blocker). If no stages are declared, the section is optional and its rows are
not validated — leave the placeholder or delete the section.

| Stage | Role | Verdict | Evidence |
| --- | --- | --- | --- |
| — | None | — | — |

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-002 |  |  |
| D-003 |  |  |
| R-003 |  |  |

## Criteria Traceability

"Spec scenario" is the `Scenario:` heading in the change's delta spec at
`openspec/changes/<change>/specs/<capability>/spec.md` while the change is
active; the validator checks the scenario against that file. After archiving,
the same scenario names live in `openspec/specs/<capability>/spec.md`. Give the
stable `AC-1` ID from the frame in the "Acceptance Criterion" column (text is
also accepted for older cycles).

| Acceptance Criterion | Spec scenario | Verification | Result | Evidence |
| --- | --- | --- | --- | --- |
| AC-1 |  |  |  |  |

## Verified risks

| Risk from ledger | How verified | Result |
| --- | --- | --- |
| R-001 |  |  |

## Tasks

Defects and missing checks go here.

| ID | Task | Priority | Owner | Status | Reproduction |
| --- | --- | --- | --- | --- | --- |
| T-010 |  |  |  | open |  |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-010 | release / no-release |  |  | proposed |

## Risks

Residual risks after verification.

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-010 |  |  |  |  |  | open |

## Evidence

- Automated tests: command, result, link.
- Manual and exploratory checks.
- Performance, security, accessibility.
- Logs, metrics, traces.

## Handoff to Learn

- Are the acceptance criteria met:
- What stayed uncovered and why:
- Release recommendation:
- Main risks:

## Step Gate

- [ ] Every acceptance criterion is traced to a verification.
- [ ] Critical and blocking defects are closed.
- [ ] Residual risks are listed with owners.
- [ ] The release / no-release recommendation is recorded as a decision.
- [ ] The verification is independent of the Build author.
- [ ] If `x-verify-stages` is declared, every stage has a verdict; `skip` is justified, `fail` is absent.
- [ ] `ledger.md` is updated.
