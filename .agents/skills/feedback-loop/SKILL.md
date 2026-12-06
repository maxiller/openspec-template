---
name: feedback-loop
description: Runs a step-by-step feedback loop for an OpenSpec change as frame → plan → build → verify → learn. Each step leaves an artifact and updates the register of the tasks, decisions, and risks that the next step must account for. Use when planning, implementing, verifying, and reviewing a change.
---

# Feedback loop

A step-by-step feedback cycle. Each step's artifact is the next step's input.
Nothing is lost: open tasks, decisions, and risks are carried through the shared
register until they are closed, superseded, or explicitly accepted.

## When to use

- You need to take a change from framing the problem to learning from the result.
- You need traceability: why a decision was made, which tasks remain, what risk we
  carry.
- You need to hand work between roles without verbal agreements.

## Step-based ownership and stock skills

The framework complements stock openspec without forbidding anything. Artifacts
belong to steps: `proposal.md` and `specs/` are owned by Frame (product-owner),
`design.md` and `tasks.md` by Plan (developer).

If a stock skill (for example, `/openspec-propose`) generated artifacts for several
steps at once, the result counts as **draft** and is refined in place at the
corresponding step: regeneration is neither required nor forbidden. A step gate
checks the completeness of its own artifact only: the frame gate does not require
design/tasks, and the plan gate does not require `20-build.md`.

Creating a change is `openspec new change <name>` (it creates only the directory
with `.openspec.yaml`; the agent creates the artifacts); archiving is `sh
scripts/archive-change.sh <change>` after the archive gate. A direct `openspec
archive` bypasses the gate and is not used by the process.

## Intake: from an agreed idea to a finished Frame

Four steps without which the cycle does not start (performed by the product owner,
product-owner):

1. `openspec new change <name>` — creates the directory with `.openspec.yaml`; the
   command does nothing more.
2. The product owner writes `proposal.md`: the problem and the evidence under
   `## Why`, the changes under `## What Changes`, the affected capabilities,
   non-goals, impact. A draft from `/openspec-propose` is fine: refinement happens
   at the Frame step.
3. The deltas `specs/<capability>/spec.md` are also the product owner's: a
   requirement and at least one scenario per requirement. State every
   requirement with `SHALL` or `MUST` — `openspec validate --all --strict`
   fails a requirement without an RFC 2119 keyword.
4. `python3 scripts/verify-feedback.py --change <change> --gate frame` — the entry
   into the cycle; the Plan step starts only after it.

If the idea is not yet agreed, there are no steps 1–4: first the discussion and the
acceptance criteria, then intake. Do not start with `design.md` or with code.

## Where to write

- `openspec/changes/<change>/feedback/`. Feedback is tied to the change; there is
  no separate project-level path.

Do not overwrite previous iterations. When resuming, read `ledger.md` and the last
step artifact, then continue from the unfinished step.

## Structure

```
feedback/
├── ledger.md            cumulative register, spanning iterations
├── waiver.md            only for the trivial exception
└── iter-01/
    ├── 00-frame.md      problem, goal, metrics, scope, acceptance criteria
    ├── 10-plan.md       plan, decomposition, technical decisions, risks
    ├── 20-build.md      what was done, deviations, evidence, risks
    ├── 30-verify.md     checks, defects, residual risks, recommendation
    └── 40-learn.md      result against metrics, conclusions, input for the next cycle
```

A repeat cycle is `iter-02/`, `iter-03/`, and so on. Templates live in `templates/`
next to this file.

## Invariants

1. **One step — one artifact.** A step is complete only when its file is filled in
   and `status: complete`.
2. **The register is updated at every step.** New tasks, decisions, and risks are
   added to `ledger.md`; existing ones change status but are not deleted.
3. **Every artifact has three tables:** tasks, decisions, risks. If there are no
   items, leave the table with an explicit "none" entry in the descriptive column
   (`Task`/`Decision`/`Risk`); the validator recognizes such a row and does not
   require an ID for it.
4. **The next step must account for the previous one.** In the "Inputs Consumed"
   section, list the IDs from `ledger.md` and from the previous artifact and state
   how each is addressed: done, carried over, closed, superseded.
5. **Nothing is deleted.** A decision is marked `superseded`, a risk `closed` or
   `accepted`, a task `done`, `deferred`, or `cancelled`.
6. **A step does not start without a gate.** The previous step must be `complete`.
   The exception is an explicit waiver of the gate, recorded as a `D-###` decision.
7. **Open items are not lost.** Every open item from the previous step is either
   addressed, carried over with a reason, or escalated to the owner.
8. **Learn closes the cycle.** Its "Input for Next Cycle" section becomes the input
   of the new frame.
9. **Verification is independent.** The Build author cannot be the verifier.
   `20-build.md` is filled with `author`, and `30-verify.md` with `verifier` and
   `independent: true`, with the independence checkbox ticked and a description of
   how it is ensured (separate session / agent / human). A string comparison is only
   a lower bound; the real guarantee is the verifier's separate context.
10. **Completion is machine-checkable.** Before archiving, pass
    `python3 scripts/verify-feedback.py --change <change> --final`.
11. **A waiver is only for `trivial`.** It requires `behavior_change: false`, no
    changed `specs/`, and `skip_specs: true` in `.openspec.yaml`, otherwise the
    stock `openspec validate` demands a spec delta.
12. **Criteria are traced by ID.** Every `AC-n` criterion from the frame must appear
    in the verify traceability; the criterion text is also accepted, but an ID is
    more robust to rewording. Each criterion names its spec scenario.
13. **The step gate is closed.** With `status: complete`, all "Step Gate" checkboxes
    are ticked, and before archiving all "Acceptance Criteria" checkboxes are too.
14. **Open items are not lost before archiving.** Before `--final`, every open task
    or risk is either closed by a status change or carried over into
    `40-learn.md`.
15. **Every step in a separate context.** Delegate the step to a subagent with the
    step's role: frame/learn — `product-owner`, plan/build — `developer`, verify —
    an independent `tester`. Do not do discovery, implementation, and verification
    in one context.
16. **The verification is not older than what it verified.** The frontmatter field
    `updated` (ISO 8601, for example `2026-11-29T14:00Z`) records the time of the
    artifact's last edit. If frame/plan/build is updated after a completed
    `30-verify.md`, the verify gate and the archive check fail: rerun verify on the
    current state. The field is optional — older cycles only get a warning.
17. **Verification stages are opt-in.** A change may declare `x-verify-stages` in
    `.openspec.yaml` (`spec`, `code`, `security`, `qa`). Then `30-verify.md` must
    have a "Verification stages" section with a verdict for each stage: `pass` with
    evidence, `skip` with a justified reason, or `fail` (blocker). Without the
    declaration the section is optional and its rows are not validated: only a
    declared stage needs a verdict.

## Steps

| Step | Role | Input | Output | Gate |
| --- | --- | --- | --- | --- |
| Frame | `product-owner` | proposal, specs, previous learn | `00-frame.md` | Problem, measurable goal, scope/non-goals, acceptance criteria present |
| Plan | `developer` | frame, specs, design | `10-plan.md` + `tasks.md` | Tasks with DoD, decisions with rationale, risks with mitigation |
| Build | `developer` | plan, tasks | `20-build.md` | Tasks closed or deferred, quality gates passed, evidence and commits present |
| Verify | `tester` | build, specs, acceptance criteria | `30-verify.md` | Criteria traced to checks, verification independent, no blockers |
| Learn | `product-owner` + everyone | all artifacts and metrics | `40-learn.md` | Result reconciled with metrics, input for the next cycle present |

### Gates

The previous step's gate is mandatory for the next one. All commands are part of
`scripts/verify-feedback.py`; `archive` equals `--final`.

| Gate | Command |
| --- | --- |
| Frame | `verify-feedback.py --change <c> --gate frame` |
| Plan | `verify-feedback.py --change <c> --gate plan` |
| Build | `verify-feedback.py --change <c> --gate build` |
| Verify | `verify-feedback.py --change <c> --gate verify` |
| Learn | `verify-feedback.py --change <c> --gate learn` |
| Apply | `verify-feedback.py --change <c> --gate apply` |
| Archive | `verify-feedback.py --change <c> --gate archive` (== `--final`) |

### Frame

State the problem and the expected result. Record the success metrics and
counter-metrics, the scope, the non-goals, the assumptions, and the risks. Define
acceptance criteria that the tester can verify. Initial tasks and decisions may be
hypotheses — mark them as such.

### Plan

Break the work down into tasks with definition of done. Describe the technical
decisions, alternatives, and trade-offs. Tie every task to a requirement or an
acceptance criterion. Add implementation risks and the test plan.

Create or update `openspec/changes/<change>/tasks.md` — the task checklist for
stock OpenSpec (read by `openspec archive` and the `/openspec-apply-change` skill).
Every entry of the form `- [ ] T-001: task text` mirrors a register task; tick an
entry closed at the same time as its `done` status in `ledger.md`.

Recording evidence, updating the ledger, or producing a feedback artifact is
not a task: a `done` task in `20-build.md` always carries a commit, and the
ledger's `none (artifact)` sentinel exists only for ledger rows such as frame
and learn rows. Plan the work, and put the bookkeeping in the artifact text.

### Build

Execute the tasks one at a time, recording deviations and new decisions. For every
task leave evidence and a commit. Add new risks and tasks immediately.

Commit one finished slice at a time: one commit — one feature or a part of it,
independent features — separate commits (see `CONTRIBUTING.md`).

### Verify

Verify from the requirements and risks, not from the implementation. Build the
traceability "criterion → spec scenario → verification → result". The scenario
names come from the change's delta spec
`openspec/changes/<change>/specs/<capability>/spec.md` while the change is
active (that is what the validator checks); after archiving the same names live
in `openspec/specs/`. File defects as
tasks with priority and reproduction. Residual risks and a release / no-release
recommendation are mandatory. Verification is done by an independent agent, session,
or human: delegate Verify to a separate tester subagent with a clean context and no
Build history.

Before finishing the verification, update `updated` in `30-verify.md` and make sure
the latest versions of frame/plan/build were verified (the gate compares
timestamps). If the change declared `x-verify-stages`, fill in the "Verification
stages" section: skipping a stage is an error, `skip` requires a reason, `fail` is a
blocker.

### Learn

Reconcile the actual result with the frame metrics. Record what worked, what did
not, and which decisions to keep or revert. Formulate the input for the next cycle:
new tasks, risks, hypotheses. Update the proposal/backlog or archive the change if
the goal is met.

## Formats

- IDs: `T-001` tasks, `D-001` decisions, `R-001` risks. Numbering spans the whole
  change.
- `updated`: ISO 8601 (`YYYY-MM-DD` or `YYYY-MM-DDTHH:MM[:SS]Z`, the `±HH:MM` offset
  is allowed). Update it on every artifact edit: otherwise the gate cannot tell a
  current verification from a stale one.
- Task statuses: `open`, `in_progress`, `done`, `deferred`, `cancelled`.
- Decision statuses: `proposed`, `accepted`, `superseded`.
- Risk statuses: `open`, `mitigated`, `accepted`, `closed`.
- Every entry carries the owner, the iteration, the step where it arose, and the
  date.
- Decisions and tasks that reached a commit carry a SHA or a link to the ADR/PR.

## How to run

0. Delegate the step to a subagent with the step's role — a separate context per
   step (see invariant 15). Pass it explicitly: the change and `iter-NN`; the path
   of the step and its artifact; the files to read (`proposal.md`, `specs/`,
   `design.md`, the previous artifact, `ledger.md`); the open IDs from the ledger;
   the gate command (`--gate <step>`); whom to hand the result to next. Before
   starting implementation (Build), pass the gate:
   ```sh
   python3 scripts/verify-feedback.py --change <change> --gate apply
   ```
   It fails while there is no completed `00-frame.md`, no `ledger.md` with the
   correct structure, no substantive `proposal.md` and `specs/` (or `skip_specs:
   true`) — or no valid `waiver.md` for trivial.
1. Determine the change or slug and the iteration number `NN`. In the artifact
   frontmatter set `iteration:` without leading zeros (`1`, `2`, …); leading zeros
   are allowed and also pass the validator. The directory name is `iter-01`,
   `iter-02` with leading zeros.
2. Create the directory and copy the register template (first iteration only):
   ```sh
   mkdir -p openspec/changes/<change>/feedback/iter-01
   cp .agents/skills/feedback-loop/templates/ledger.md openspec/changes/<change>/feedback/ledger.md
   ```
3. Copy the template of the **current step only** into the iteration directory (not
   all of them at once — the validator treats an unfilled template as draft and does
   not check it, but a copy of the next step is only needed once you have moved to
   it):
   ```sh
   cp .agents/skills/feedback-loop/templates/00-frame.md openspec/changes/<change>/feedback/iter-01/00-frame.md
   ```
4. Read the inputs and `ledger.md`. Fill in the "Inputs Consumed" section with IDs.
5. Fill in the tasks, decisions, and risks, update `ledger.md` and the step log.
6. Set `status: complete` only after passing the gate.
7. Hand the next step a short summary: what to account for, what is open, what
   blocks.
8. Before archiving, run:
   ```sh
   python3 scripts/verify-feedback.py --change <change> --final
   ```

## Quality rules

- A task without a definition of done is not a task.
- A decision without a rationale and alternatives is not a decision.
- A risk without likelihood, impact, mitigation, and an owner is not a risk.
- "Done" without evidence and a commit does not count as done.
- Recording evidence or producing a feedback artifact is not a task; a `done`
  Build task always carries a commit.
- You must not weaken checks or hide defects just to finish a step.
