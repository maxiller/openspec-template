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

## Cycle size: trivial, lite, full

A change declares its cycle in `.openspec.yaml` as `x-cycle: trivial | lite |
full`; absent means `full` (every existing change and archive keeps today's
rules). The validator computes the **minimum** and fails every gate when the
declared mode is lower, naming the signal and the required mode; a higher mode is
always allowed.

| Signal | Minimum |
| --- | --- |
| `specs/` adds a capability absent from `openspec/specs/` | `full` |
| a `## MODIFIED`, `## REMOVED` or `## RENAMED Requirements` section | `full` |
| a cited commit (ledger or `20-build.md` `Commit`) touches a sensitive path | `full` |
| only `## ADDED Requirements` in existing capabilities | `lite` |
| no spec delta (`skip_specs: true`) | `trivial` |

Sensitive paths come from `x-sensitive-paths:` in `openspec/config.yaml`;
without the key: `scripts/`, `.githooks/`, `.github/`, `.agents/`,
`openspec/config.yaml`, `Makefile`. The path signal applies from Build on, once
commits are cited. `x-sensitive-exclude:` (a list of globs, empty by default)
drops a matching path from the signal; a glob is matched per path segment (`*`
never crosses `/`, no `**`), so `scripts/*.txt` does not match
`scripts/sub/x.txt`. An exclusion never applies to a path with a code or config
extension (`.py`, `.sh`, `.yaml`, `.json`, ...), no extension, or the executable
bit: such a path still requires `full`.

- `trivial` is the waiver path (`feedback/waiver.md` is still required).
- `lite`: `iter-NN/10-brief.md` (step `brief`, role `product-owner+developer`,
  one context; sections Problem, Acceptance Criteria, Approach, Test Plan, Handoff
  to Build, Step Gate) replaces `00-frame.md` + `10-plan.md`; `design.md` is not
  required. Then `20-build.md` and an independent `30-verify.md` as in full, and
  `40-learn.md` (Acceptance, Input for Next Cycle, Step Gate) as in full.
  `--gate frame`, `--gate plan` and `--gate brief` all check the brief.
- `full`: the five steps below.

## Where to write

- `openspec/changes/<change>/feedback/`. Feedback is tied to the change.
- `openspec/backlog.md` is the one project-level path: the backlog of items
  carried out of archived changes. A new project has none until the first carry
  creates it from `templates/backlog.md`.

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
    └── 40-learn.md      acceptance and carry-forward, written in the archive commit
```

A repeat cycle is `iter-02/`, `iter-03/`, and so on. Templates live in `templates/`
next to this file.

## Invariants

1. **One step — one artifact.** A step is complete only when its file is filled in
   and `status: complete`.
2. **The register is updated at every step.** New tasks, decisions, and risks are
   added to `ledger.md`; existing ones change status but are not deleted.
3. **Tables live in the ledger.** Tasks, decisions, and risks are tables in
   `ledger.md` only. A step artifact names the IDs it added or changed on one
   line, `Changed IDs: T-002, D-003`; only `20-build.md` keeps a Tasks table
   (per-task evidence and commit). Older artifacts with their own tables still
   validate: a table that is present is checked, and an explicit "none" row in
   the descriptive column (`Task`/`Decision`/`Risk`) needs no ID.
4. **The next step must account for the previous one.** Only the frame (or brief)
   has an "Inputs Consumed" section: the open IDs from the previous learn and
   `BL-###`, each with how it is addressed; a later iteration's frame must cite
   at least one (FB-069). Later steps name what they touched on the
   `Changed IDs:` line; a ledger ID need not be echoed in a step. A cited ID
   must exist in the ledger (FB-074, FB-076) or the backlog (FB-077).
5. **Nothing is deleted.** A decision is marked `superseded`, a risk `closed` or
   `accepted`, a task `done`, `deferred`, `cancelled`, or `accepted` (with a
   `D-###`/`R-###` link in its row).
6. **A step does not start without a gate.** The previous step must be `complete`.
   The exception is an explicit waiver of the gate, recorded as a `D-###` decision.
7. **Open items are not lost.** Every open item from the previous step is either
   addressed, carried over with a reason, or escalated to the owner.
8. **Learn closes the cycle, in the archive commit.** The product owner writes
   `40-learn.md` (Acceptance, Input for Next Cycle, Step Gate) and archives in
   the same commit; `--gate archive` refuses without a complete learn that
   accepts every AC (FB-100). Its "Input for Next Cycle" (carry-forward)
   becomes the input of the new frame.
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
    more robust to rewording. Each criterion names its spec scenario
    (`— scenario "<name>"`). A criterion with no behaviour to scenario-test
    (documentation, repository-wide, process) ends with `— scenario: none
    (<kind>: <reason>)`, `<kind>` one of `doc`, `repo`, `process`, and needs a
    ledger `D-###` naming the AC (FB-096); a malformed form is FB-099. Verify
    traces it with the cell `none (<kind>)` plus a Verification and Evidence; a
    `none` cell for an AC that names a scenario or did not opt out is FB-097. A
    change with a spec delta keeps at least one AC naming a scenario (FB-098).
13. **The step gate is closed.** With `status: complete`, all "Step Gate" checkboxes
    are ticked. Before archiving every acceptance criterion is accepted: listed as
    `AC-n: accepted` in the "Acceptance" section of `40-learn.md` (preferred: the
    frame stays untouched after verify, so freshness is not broken), or ticked in
    the frame (older cycles).
14. **Open items are not lost before archiving.** Before `--final`, every open task
    or risk is either closed by a status change or carried over into
    `40-learn.md`.
15. **Every step in a separate context.** Delegate the step to a subagent with the
    step's role: frame/learn — `product-owner`, plan/build — `developer`, verify —
    an independent `tester`. Do not do discovery, implementation, and verification
    in one context. A full cycle needs at most five contexts: frame, plan, build,
    verify, and learn + archive (plan and build may share one developer context).
16. **The verification is not older than what it verified.** The tester ends
    Verify with `verify-feedback.py --change <c> --stamp-verify`, which writes two
    fingerprints into `30-verify.md` (do not edit them by hand):
    `verified-against` (16 hex) over the content of frame/plan/brief/build, the
    `updated` line excluded, and `verified-tree`, the git tree of the working
    tree (untracked files included, `.gitignore` honoured) minus
    `openspec/changes/*/feedback/`, `openspec/changes/archive/`,
    `openspec/specs/` and `openspec/backlog.md`. With a stamp the gates recompute
    both and ignore timestamps: a changed artifact is FB-093, changed code is
    FB-095, a malformed value FB-092; bumping `updated` alone and editing
    ledger/learn change nothing. A completed unstamped verify in a change that
    declares `x-cycle` fails with FB-094 (outside git too); without `x-cycle`
    (older cycles) and in archives the timestamp rule below still applies.
    Timestamp rule (unstamped only): the frontmatter field `updated` (ISO 8601,
    for example `2026-11-29T14:00Z`) records the time of the artifact's last
    edit; if frame/plan/build is updated after a completed `30-verify.md`, the
    verify gate and the archive check fail (FB-007). The field is optional —
    older cycles only get a warning. In an
    active change, `updated` later than now + 10 minutes is an error naming the
    file and the value: a future timestamp would make a stale verify look fresh.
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
| Learn | `product-owner`, in the archive commit | all artifacts and metrics | `40-learn.md` | Every AC accepted, open items carried |

### Gates

The previous step's gate is mandatory for the next one:
`python3 scripts/verify-feedback.py --change <c> --gate <step>`, where `<step>` is
`frame`, `plan`, `build`, `verify`, `learn`, `apply` (before Build), or `archive`
(equal to `--final`).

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

Finish the verification with `python3 scripts/verify-feedback.py --change <c>
--stamp-verify`: it fingerprints the frame/plan/brief/build you verified and the
code tree, and sets `updated`. Any later change to those artifacts or to code
stales the verify (FB-093/FB-095); re-verify and re-stamp. To fix a defect after
a stamped verify, reopen it first (orchestrator or tester, never a hand edit):
`python3 scripts/verify-feedback.py --change <c> --reopen-verify --reason "<why>"`
sets `status: in_progress`, drops the stamp, and records an accepted `D-###` and
a step-log row; without `--reason` it refuses and writes nothing. Unstamped verifies fall
back to comparing `updated` timestamps only in changes without `x-cycle`.

**At most two verify passes per iteration.** Record the pass number in the
frontmatter `pass: N` (absent = 1). A third completed pass fails the verify gate
unless a `## Residue` section lists the remaining IDs, each `accepted` in
`ledger.md` or carried in `40-learn.md`. Stop looping; accept or carry.

**Scoped re-verify.** Editing `ledger.md`, `40-learn.md`, or other feedback
files never stales verify. Under a stamp, re-confirm an edited frame/plan/brief
by adding a `## Re-confirmation` section naming every `AC-n` and re-running
`--stamp-verify`; `reconfirmed:` is ignored there. For an unstamped verify
(timestamp fallback): when `00-frame.md`, `10-plan.md`, or
`10-brief.md` is edited after a completed verify, a full re-run is not needed:
set `reconfirmed: <ISO time>` in `30-verify.md` (not older than the edit) and add a
`## Re-confirmation` section naming every `AC-n`. It does not count as a pass.
`20-build.md` newer than verify always requires a real re-verify.

If the change declared `x-verify-stages`, fill in the "Verification
stages" section: skipping a stage is an error, `skip` requires a reason, `fail` is a
blocker.

### Learn

The product owner writes `40-learn.md` in the archive commit, not in a context of
its own: "Acceptance" lists every `AC-n: accepted`; "Input for Next Cycle"
carries every open ID (or `BL-###`) forward. Then
`sh scripts/archive-change.sh <change>`, which refuses without it (FB-100).

Items carried out of a change that is about to be archived go to the project
backlog `openspec/backlog.md` (template `templates/backlog.md`): one row
`BL-### | Source | Item | Status`. The archived ledger is never edited; a later
change cites `BL-###` in "Inputs Consumed", and the validator accepts only ids
present in the backlog (an absent file means no ids).

## Formats

- IDs: `T-001` tasks, `D-001` decisions, `R-001` risks. Numbering spans the whole
  change.
- `updated`: ISO 8601 (`YYYY-MM-DD` or `YYYY-MM-DDTHH:MM[:SS]Z`, the `±HH:MM` offset
  is allowed). Update it on every artifact edit: otherwise the gate cannot tell a
  current verification from a stale one.
- Task statuses: `open`, `in_progress`, `done`, `deferred`, `cancelled`,
  `accepted`. `accepted` means deliberately not done: it is closed only when its
  ledger row names the `D-###` or `R-###` that accepts it (`--final` checks).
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
4. Read the inputs and `ledger.md`. In the frame (or brief) fill "Inputs
   Consumed" with the open IDs; later steps have no such section. Learn is
   written by the product owner together with the archive (invariant 8).
5. Add or change tasks, decisions, and risks in `ledger.md` (and its step log);
   name them on the artifact's `Changed IDs:` line.
6. Set `status: complete` only after passing the gate.
7. Hand the next step the handoff digest (below).
8. To see what the process cost, run `python3 scripts/feedback-report.py --all
   --include-archive`: per change it shows artifact lines (`feedback/**`,
   proposal, design, tasks, specs), code lines (added + deleted in the cited
   commits, outside the change directory), their ratio, and the verify passes;
   an unknown input is `n/a`.
9. Archive with `sh scripts/archive-change.sh <change>`: it runs
   `--gate archive` (`--final` plus FB-100) before `openspec archive`.

## Handoff digest

What a step hands to the next one (and what a subagent prompt carries), at most
10 lines:

- **Open IDs:** the ledger IDs still `open`/`in_progress` the next step must
  account for (and any `BL-###` taken from the backlog).
- **AC:** the `AC-n` the next step touches.
- **Read:** file paths — `proposal.md`, `specs/…`, `design.md`, the previous
  artifact, `ledger.md`.
- **Gate:** `python3 scripts/verify-feedback.py --change <c> --gate <step>`.
- **Blockers:** what stops the next step, or "none".

## Enforced rules

Every validator error starts with its code, e.g. `[FB-012]`. A test keeps this
table and the codes in `scripts/verify-feedback.py` identical.

| Code | Rule |
| --- | --- |
| FB-001 | `updated` is ISO 8601 (`2026-11-29T14:00Z`) |
| FB-002 | `updated` is not later than now + 10 min (active changes) |
| FB-003 | `x-cycle` is `trivial`, `lite` or `full` |
| FB-004 | `x-cycle: trivial` needs `feedback/waiver.md` |
| FB-005 | `x-cycle` is not below the computed minimum (see Cycle size) |
| FB-006 | `x-verify-stages` lists only `spec`, `code`, `security`, `qa` |
| FB-007 | an unstamped completed verify is not older than frame/plan/brief/build (or re-confirmed, not build) |
| FB-008 | `pass:` in `30-verify.md` is a positive integer |
| FB-009 | a third verify pass needs a `## Residue` section |
| FB-010 | each residue ID is `accepted` in the ledger or carried in `40-learn.md` |
| FB-011 | frame (or brief) has acceptance criteria |
| FB-012 | every AC is traced in verify |
| FB-013 | a table row has as many cells as its header (escape `\|`) |
| FB-014 | a required table exists in its section |
| FB-015 | a table has its required columns |
| FB-016 | a required cell of a real row is not empty |
| FB-017 | a row with an ID has a description (strict) |
| FB-018 | a required table has at least one row or an explicit "none" row |
| FB-019 | a step-table status is in the allowed set |
| FB-020 | a stage verdict is `pass`, `skip` or `fail` |
| FB-021 | a `fail` stage verdict is a blocker |
| FB-022 | a `skip` stage verdict has a substantive reason |
| FB-023 | a `pass` stage verdict has evidence |
| FB-024 | a stage appears once |
| FB-025 | every declared stage has a row (strict) |
| FB-026 | a step artifact has YAML frontmatter |
| FB-027 | `status` is `draft`, `in_progress`, `complete` or `blocked` |
| FB-028 | `role` matches the step |
| FB-029 | `step` matches the file |
| FB-030 | `iteration` is set (final) |
| FB-031 | `iteration` matches the `iter-NN` directory |
| FB-032 | `change` is set |
| FB-033 | `change` matches the change directory |
| FB-034 | every mandatory section of the step is present |
| FB-035 | declared stages need a "Verification stages" section |
| FB-036 | `20-build.md` has `author` |
| FB-037 | build has a Tasks table |
| FB-038 | build Tasks has `Evidence` and `Commit` columns |
| FB-039 | a done build task has substantive evidence |
| FB-040 | a done build task has a commit |
| FB-041 | a commit is a SHA or a PR/commit link |
| FB-042 | a completed verify has `independent: true` |
| FB-043 | a completed verify has `verifier` |
| FB-044 | the independence checkbox is ticked |
| FB-045 | how independence is ensured is described |
| FB-046 | `status: complete` needs every Step Gate box ticked |
| FB-047 | before archiving every AC is ticked or listed `AC-n: accepted` in `40-learn.md` |
| FB-048 | `ledger.md` exists |
| FB-049 | the ledger has Tasks, Decisions, Risks sections |
| FB-050 | a ledger row has a valid ID |
| FB-051 | a ledger ID is unique |
| FB-052 | a ledger status is in the allowed set |
| FB-053 | an `accepted` task names a `D-###`/`R-###` in its row (final) |
| FB-054 | waiver: owner, date, reason, decision are filled |
| FB-055 | waiver: date is `YYYY-MM-DD` |
| FB-056 | waiver: reason is substantive |
| FB-057 | waiver: decision is a `D-###` |
| FB-058 | waiver: `status: accepted` |
| FB-059 | waiver: `behavior_change: false` |
| FB-060 | waiver: no changed `specs/` |
| FB-061 | waiver: `skip_specs: true` in `.openspec.yaml` |
| FB-062 | waiver: its decision is in the ledger |
| FB-063 | waiver: its decision is `accepted` in the ledger |
| FB-064 | waiver: no step artifacts |
| FB-065 | closed tasks in `tasks.md` need `feedback/` (process bypassed) |
| FB-066 | `feedback/` exists |
| FB-067 | `feedback/` has an `iter-NN` iteration |
| FB-068 | a mandatory step artifact exists (first step always; all at final) |
| FB-069 | a completed frame of a later iteration cites an ID in "Inputs Consumed" |
| FB-070 | the verifier is not the Build author without a separate context |
| FB-071 | the verifier is not the Plan/brief author without a separate context |
| FB-072 | a step is not complete before the previous one |
| FB-073 | at final every step is complete |
| FB-074 | every step ID is in the ledger |
| FB-076 | an "Inputs Consumed" T/D/R ID is in the ledger |
| FB-077 | an "Inputs Consumed" `BL-###` is in `openspec/backlog.md` |
| FB-078 | a traced spec scenario exists in the change's `specs/` |
| FB-079 | at final an open task/risk is closed or carried in `40-learn.md` |
| FB-080 | closed `tasks.md` items need a Build artifact |
| FB-081 | at final `tasks.md` has no open items |
| FB-082 | `store:` in the config is not supported |
| FB-083 | apply needs `feedback/` |
| FB-084 | apply needs a substantive `proposal.md` |
| FB-085 | apply needs a spec delta or `skip_specs: true` |
| FB-086 | apply needs `tasks.md` with at least one item |
| FB-087 | `--gate brief` applies to `x-cycle: lite` only |
| FB-088 | the gated step artifact exists |
| FB-089 | the gated step is complete |
| FB-090 | the full plan gate needs `design.md` |
| FB-091 | `x-cycle: lite` cites only commits resolvable in this clone (fail closed) |
| FB-092 | `verified-against` is 16 hex and `verified-tree` a git tree id |
| FB-093 | a stamped verify matches the current frame/plan/brief/build fingerprint |
| FB-094 | a completed verify in an active `x-cycle` change is stamped, with a `verified-tree` computable in the git work tree |
| FB-095 | a stamped verify matches the current code tree (`verified-tree`) |
| FB-096 | a `scenario: none` criterion has a ledger `D-###` naming it |
| FB-097 | a verify `Spec scenario` cell matches the criterion's declaration |
| FB-098 | a change with a spec delta has at least one criterion naming a scenario |
| FB-099 | a scenario opt-out is `scenario: none (<kind>: <reason>)`, kind `doc`, `repo` or `process` |
| FB-100 | `--gate archive`: the last `40-learn.md` exists, is complete, and lists every AC `accepted` |

## Quality rules

- A task without a definition of done is not a task.
- A decision without a rationale and alternatives is not a decision.
- A risk without likelihood, impact, mitigation, and an owner is not a risk.
- "Done" without evidence and a commit does not count as done.
- Recording evidence or producing a feedback artifact is not a task; a `done`
  Build task always carries a commit.
- You must not weaken checks or hide defects just to finish a step.
