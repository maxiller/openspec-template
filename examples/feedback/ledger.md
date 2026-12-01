# Feedback ledger: add-password-reset

## Tasks

| ID | Iteration | Task | Owner | Status | Step | Definition of done | Evidence | Commit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T-001 | 1 | Agree on the password reset criteria | Product Owner | done | frame | Criteria are verifiable | Agreed at review |  |
| T-002 | 1 | Implement reset token issuance | Developer | done | build | Token is one-time, TTL 15 minutes | `pytest tests/auth/test_reset.py` | `a1b2c3d` |
| T-003 | 1 | Add the reset endpoint | Developer | done | build | 204 on success, 410 on an expired token | `pytest tests/api/test_reset.py` | `f6a7b8c` |
| T-004 | 1 | Verify the reset scenarios | Tester | done | verify | All acceptance criteria traced | Report in `30-verify.md` |  |
| T-005 | 1 | Add a failed-reset metric | Developer | open | learn | Metric on the dashboard |  |  |

## Decisions

| ID | Iteration | Decision | Rationale | Alternatives | Status | Step | Date | Commit/ADR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-001 | 1 | Token TTL 15 minutes | Limits the brute-force window | 5 and 60 minutes | accepted | frame | 2026-11-25 |  |
| D-002 | 1 | The token is one-time | Prevents reuse | Reusable token | accepted | plan | 2026-11-25 | `a1b2c3d` |
| D-003 | 1 | Release after verification | All criteria confirmed | Release with a residual risk | accepted | verify | 2026-11-25 |  |
| D-004 | 1 | Keep the TTL at 15 minutes | The metric showed no problems | Reduce to 5 minutes | accepted | learn | 2026-11-25 |  |

## Risks

| ID | Iteration | Risk | Likelihood | Impact | Mitigation | Owner | Status | Step |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-001 | 1 | Token brute force | Medium | High | TTL 15 minutes, rate limit | Developer | mitigated | frame |
| R-002 | 1 | Token leakage into logs | Low | High | Do not log the request body | Developer | mitigated | build |
| R-003 | 1 | Old sessions stay active | Medium | Medium | Accepted as a residual risk | Product Owner | accepted | verify |

## Step log

| Iteration | Step | Artifact | Role | Status | Date | Comment |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | frame | `iter-01/00-frame.md` | product-owner | complete | 2026-11-25 |  |
| 1 | plan | `iter-01/10-plan.md` | developer | complete | 2026-11-25 |  |
| 1 | build | `iter-01/20-build.md` | developer | complete | 2026-11-25 |  |
| 1 | verify | `iter-01/30-verify.md` | tester | complete | 2026-11-25 |  |
| 1 | learn | `iter-01/40-learn.md` | product-owner | complete | 2026-11-25 |  |
