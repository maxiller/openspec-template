---
step: verify
iteration: 1
change: add-password-reset
role: tester
verifier: Independent Tester
independent: true
status: complete
updated: 2026-11-25T16:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/20-build.md
  - openspec/changes/add-password-reset/feedback/iter-01/00-frame.md
  - openspec/changes/add-password-reset/feedback/ledger.md
  - openspec/specs/auth/spec.md
produces: iter-01/30-verify.md
next: 40-learn.md
---

# Verify: add-password-reset

## Verify Independence

- [x] The verifier did not participate in this Build of the change.
- Verifier: Independent Tester
- Build author: Developer
- How is independence ensured: separate session.

## Verification stages

This section demonstrates the declared stages (`x-verify-stages`: spec, code,
security, qa) and the allowed verdicts.

| Stage | Role | Verdict | Evidence |
| --- | --- | --- | --- |
| spec | tester | pass | AC-1…AC-3 traceability matches the specs/ scenarios |
| code | tester | pass | `pytest tests/auth tests/api`: 12 passed |
| security | tester | pass | the token is one-time and not found in the logs |
| qa | tester | pass | manual reset scenario: email → link → new password |

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-002 | Reset token issuance | One-time use verified |
| D-002 | One-time token | A repeated request was verified |
| R-002 | Token leakage into logs | The request logs were checked |

## Criteria Traceability

"Spec scenario" is the `Scenario:` heading from `openspec/specs/`. "Acceptance
Criterion" may contain the stable ID (`AC-1`) or the criterion text.

| Acceptance Criterion | Spec scenario | Verification | Result | Evidence |
| --- | --- | --- | --- | --- |
| AC-1 | Request reset creates a one-time token | `test_request_reset_creates_token` | pass | `pytest` log |
| AC-2 | Valid reset link changes the password | `test_reset_password_success` | pass | `pytest` log |
| AC-3 | Expired or used token returns 410 | `test_reset_expired_and_used` | pass | `pytest` log |

## Verified risks

| Risk from ledger | How verified | Result |
| --- | --- | --- |
| R-002 | Checked the logs after the request | Token not found |

## Tasks

| ID | Task | Priority | Owner | Status | Reproduction |
| --- | --- | --- | --- | --- | --- |
| T-004 | Verify the reset scenarios | P1 | Tester | done | `pytest tests/auth tests/api` |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-003 | release | All criteria confirmed | Release with a residual risk | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-003 | Old sessions stay active | Medium | Medium | Accepted as a residual risk | Product Owner | accepted |

## Evidence

- Automated tests: `pytest tests/auth tests/api` — 11 passed.
- Manual check: the email and link in the test environment.
- Logs: the request body does not contain the token.

## Handoff to Learn

- Are the acceptance criteria met: yes, all three.
- What stayed uncovered and why: invalidation of old sessions is out of scope.
- Release recommendation: release.
- Main risks: R-003 accepted.

## Step Gate

- [x] Every acceptance criterion is traced to a verification.
- [x] Critical and blocking defects are closed.
- [x] Residual risks are listed with owners.
- [x] The release / no-release recommendation is recorded as a decision.
- [x] The verification is independent of the Build author.
- [x] `ledger.md` is updated.
