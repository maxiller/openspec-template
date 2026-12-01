---
step: build
iteration: 1
change: add-password-reset
role: developer
author: Developer
status: complete
updated: 2026-11-25T15:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/10-plan.md
  - openspec/changes/add-password-reset/feedback/ledger.md
  - openspec/changes/add-password-reset/tasks.md
produces: iter-01/20-build.md
next: 30-verify.md
---

# Build: add-password-reset

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-002 | Reset token issuance | Implemented in `auth/reset.py` |
| D-002 | One-time token | A `used_at` marker was added |
| R-002 | Token leakage into logs | The request body is excluded from logs |

## What was done

Added the `password_reset_tokens` table, the issuance service, and the
`POST /auth/reset` endpoint. The token is stored as a SHA-256 hash.

## Tasks

| ID | Task | Owner | Status | Evidence | Commit |
| --- | --- | --- | --- | --- | --- |
| T-002 | Implement reset token issuance | Developer | done | `pytest tests/auth/test_reset.py` — 6 passed | `a1b2c3d` |
| T-003 | Add the reset endpoint | Developer | done | `pytest tests/api/test_reset.py` — 5 passed | `f6a7b8c` |

## Deviations from the plan

| Plan item | Deviation | Reason | New ID |
| --- | --- | --- | --- |
| — | No deviations | — | — |

## Decisions

| ID | Decision | Rationale | Alternatives | Consequences | Status |
| --- | --- | --- | --- | --- | --- |
| D-002 | The token is one-time | Prevents reuse | Reusable token | A used_at marker is needed | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | Token leakage into logs | Low | High | Do not log the request body | Developer | mitigated |

## Evidence

- Commits: `a1b2c3d`, `f6a7b8c`.
- Tests: `pytest tests/auth/test_reset.py tests/api/test_reset.py` — 11 passed.
- Lint and types: `ruff check`, `mypy` — no errors.
- Security: the token is stored as a hash, the request body is not logged.

## Handoff to Verify

- What to verify first: one-time use and the 410 code.
- Known limitations: old sessions are not invalidated.
- How to run it: `pytest tests/auth tests/api`.
- Open tasks and risks: R-003.

## Step Gate

- [x] All plan tasks are closed or deferred with a reason.
- [x] Every task has evidence and a commit.
- [x] New decisions and risks are entered in `ledger.md`.
- [x] The developer quality gates pass.
- [x] The tester has enough to reproduce.
