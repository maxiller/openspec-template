---
step: frame
iteration: 1
change: add-password-reset
role: product-owner
author: Product Owner
status: complete
updated: 2026-11-25T09:00:00Z
consumes:
  - openspec/changes/add-password-reset/proposal.md
  - openspec/specs/
produces: iter-01/00-frame.md
next: 10-plan.md
---

# Frame: add-password-reset

## Inputs

- proposal: `openspec/changes/add-password-reset/proposal.md`
- specs: `openspec/specs/auth/spec.md`

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| — | No previous cycle | This is the first iteration |

## Problem

Users who forgot their password cannot regain access and contact support. 12% of
support requests in the month relate to password reset.

## Goal and metrics

| Metric | Current | Target | Counter-metric | How we measure |
| --- | --- | --- | --- | --- |
| Share of successful resets | 0% | 90% | Successful logins after reset do not drop | Metric auth.reset.success |
| Support requests | 12% | 5% | Growth of repeated resets | Support tickets |

## Scope and non-goals

- In scope: token issuance, the reset endpoint, expiry and one-time checks.
- Out of scope: email change, MFA, notifications.
- Affected capabilities: `auth`.

## Assumptions

| Assumption | Confidence | How we verify |
| --- | --- | --- |
| The user has access to email | High | Email delivery metric |
| 15 minutes is enough to reset | Medium | Successful resets metric |

## Acceptance Criteria

- [x] AC-1: When a reset is requested for an existing email, a one-time token is created.
- [x] AC-2: When the link with a valid token is opened, the password changes.
- [x] AC-3: When the token is expired or already used, 410 is returned.

## Tasks

| ID | Task | Owner | Status | Definition of done |
| --- | --- | --- | --- | --- |
| T-001 | Agree on the password reset criteria | Product Owner | done | Criteria are verifiable |

## Decisions

| ID | Decision | Rationale | Alternatives | Status |
| --- | --- | --- | --- | --- |
| D-001 | Token TTL of 15 minutes | Limits the brute-force window | 5 and 60 minutes | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-001 | Token brute force | Medium | High | TTL 15 minutes, rate limit | Developer | mitigated |

## Handoff to Plan

- Must account for: one-time token and the 410 code.
- Open questions: none.
- Blockers: none.

## Step Gate

- [x] Problem stated and confirmed.
- [x] Goal is measurable and has a counter-metric.
- [x] Scope and non-goals recorded.
- [x] Acceptance criteria are verifiable.
- [x] Tasks, decisions, and risks entered in `ledger.md`.
