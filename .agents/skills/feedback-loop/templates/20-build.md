---
step: build
# iteration: iteration number (1, 2, ...; leading zeros allowed)
iteration: <NN>
change: <change>
role: developer
author: <name>
status: draft
# updated: ISO 8601 UTC; update it on every artifact edit (example: 2026-11-29T14:00Z)
updated:
# consumes: paths relative to the change root (openspec/changes/<change>/)
consumes:
  - feedback/iter-<NN>/10-plan.md
  - feedback/ledger.md
  - tasks.md
produces: iter-<NN>/20-build.md
next: 30-verify.md
---

# Build: <change>

> Read `.agents/agents/developer.md` before you start.

## Inputs Consumed

| ID | What | How addressed |
| --- | --- | --- |
| T-002 |  |  |
| D-002 |  |  |
| R-002 |  |  |

## What was done

Briefly: what changed, where, and what confirms it.

## Tasks

| ID | Task | Owner | Status | Evidence | Commit |
| --- | --- | --- | --- | --- | --- |
| T-002 |  |  | done | run / build |  |

## Deviations from the plan

| Plan item | Deviation | Reason | New ID |
| --- | --- | --- | --- |
|  |  |  |  |

## Decisions

| ID | Decision | Rationale | Alternatives | Consequences | Status |
| --- | --- | --- | --- | --- | --- |
| D-003 |  |  |  |  | accepted |

## Risks

| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- |
| R-003 |  |  |  |  |  | open |

## Evidence

For every `done` task in the table above you need the command **and the saved
result** (output or a link to the run) plus a commit (SHA or a PR link). A bare
"OK" does not count as evidence.

- Commits: SHA and links.
- Tests: command, saved output/result, link to the run.
- Lint and types: command and result.
- Security: command and result.
- Migrations: forward run and rollback.
- Observability: logs, metrics, traces.
- Build and artifacts: links.

## Handoff to Verify

- What to verify first:
- Known limitations:
- How to run it:
- Open tasks and risks:

## Step Gate

- [ ] All plan tasks are closed or deferred with a reason.
- [ ] Every task has evidence and a commit.
- [ ] New decisions and risks are entered in `ledger.md`.
- [ ] The developer quality gates pass.
- [ ] The tester has enough to reproduce.
