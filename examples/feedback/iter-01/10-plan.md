---
step: plan
iteration: 1
change: add-password-reset
role: developer
author: Developer
status: complete
updated: 2026-11-25T10:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/00-frame.md
  - openspec/changes/add-password-reset/feedback/ledger.md
  - openspec/changes/add-password-reset/design.md
produces: iter-01/10-plan.md
next: 20-build.md
---

# Plan: add-password-reset

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-001 | Reset criteria | Carried into the test plan |
| D-001 | TTL 15 minutes | Implemented in T-002 |
| R-001 | Token brute force | Rate limit added in T-003 |

## Approach

We add a reset-token table, an issuance service, and a reset endpoint. The token
is stored as a hash, is one-time, and has a TTL of 15 minutes.

## Tasks

| ID | Task | Owner | Status | Depends on | Definition of done | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| T-002 | Implement reset token issuance | Developer | open | T-001 | Token is one-time, TTL 15 minutes | `pytest tests/auth/test_reset.py` |
| T-003 | Add the reset endpoint | Developer | open | T-002 | 204 on success, 410 on an expired token | `pytest tests/api/test_reset.py` |

## Decisions

| ID | Decision | Rationale | Alternatives | Consequences | Status |
| --- | --- | --- | --- | --- | --- |
| D-002 | The token is one-time | Prevents reuse | Reusable token | A used_at marker is needed | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | Token leakage into logs | Low | High | Do not log the request body | Developer | mitigated |

## Test Plan

- Automated tests: issuance, successful reset, expired token, reuse.
- Manual check: the email and link in the test environment.
- Regression: login and password change from the profile.

## Handoff to Build

- Task execution order: T-002, then T-003.
- What must not change without a new decision: TTL and one-time use.
- Blockers: none.

## Step Gate

- [x] Every task has a definition of done and a verification.
- [x] Every decision has a rationale and alternatives.
- [x] Every risk has likelihood, impact, mitigation, and an owner.
- [x] The test plan covers the acceptance criteria.
- [x] `ledger.md` is updated and the frame open items are addressed.
