# Agent roles and process

## Starting index (START HERE)

This file is the **mandatory entry point** for every agent in the project, whatever
the tool (Zed, Claude Code, Copilot, OpenCode, CI). Read it in full before the first
action, then, in this order:

1. `.agents/skills/feedback-loop/SKILL.md` — the mandatory change process.
2. `.agents/agents/<role>.md` — the charter of the current step's role.
3. `openspec/config.yaml` — the context and rules that OpenSpec injects into every
   artifact, `apply`, and `archive`.

The framework layer is **mandatory and sits on top of stock OpenSpec**. Stock
OpenSpec mechanics (`openspec new change`, `openspec validate`, `openspec archive`,
`/openspec-*` skills) are tools *inside* the steps, not a separate or replacement
process. A change must not be run by bypassing `feedback-loop`; the only exception
is an explicit `feedback/waiver.md` for `trivial` (see below).

If a tool does not read `.agents/` automatically, pass the agent the path to this
file and to the role charter as part of the task context.

## Single process

`feedback-loop` is the mandatory default process: frame → plan → build → verify →
learn. Each step's artifact is the next step's input; open items are carried
through the shared register until they are closed, superseded, or accepted.

| Step | OpenSpec mechanics | Role |
| --- | --- | --- |
| Intake | `openspec new change`, proposal, specs | `product-owner` |
| Frame | proposal, specs | `product-owner` |
| Plan | design, tasks | `developer` |
| Build | implementation, commits | `developer` |
| Verify | independent verification | `tester` |
| Learn | archive, input for the next cycle | `product-owner` |

Artifacts: `openspec/changes/<change>/feedback/iter-NN/`; the register is
`feedback/ledger.md`. Before a step, read the role charter in `.agents/agents/`.
Artifact templates and how-to-run instructions live in
`.agents/skills/feedback-loop/`.

### Intake

Before Frame, the change has to be filed: `openspec new change <name>` →
`proposal.md` (product owner) → the deltas `specs/<capability>/spec.md` (product
owner) → `--gate frame`. For details, see the "Intake" section in
`.agents/skills/feedback-loop/SKILL.md`. A draft from `/openspec-propose` is
allowed and is refined at Frame.

### Step-based ownership

Artifacts belong to steps: `proposal.md` and `specs/` are owned by Frame
(product-owner), `design.md` and `tasks.md` by Plan (developer). If a stock skill
(for example, `/openspec-propose`) generated artifacts for several steps at once,
the result counts as draft and is refined in place at the corresponding step:
regeneration is neither required nor forbidden. A step gate checks the
completeness of its own artifact only. Creating a change is `openspec new change
<name>` (the command creates only the directory with `.openspec.yaml`; the agent
creates the other artifacts); archiving is `sh scripts/archive-change.sh
<change>` (archive gate → `openspec archive` → strict archive check). A direct
`openspec archive` bypasses the gate, so the process does not use it.

## Per-step delegation (context cleanliness)

Run every step in a **separate context**: delegate it to a subagent with that
step's role. This reduces context pollution and makes verification independent.

| Step | Subagent role |
| --- | --- |
| Frame | `product-owner` |
| Plan | `developer` |
| Build | `developer` |
| Verify | `tester` — **not the same agent as Plan/Build** |
| Learn | `product-owner` with everyone participating |

Handoff contract for a subagent (pass every item below explicitly):

- change and iteration: `openspec/changes/<change>/`, `iter-NN`;
- the step and the path of its artifact (`feedback/iter-NN/<file>`);
- what to read: `proposal.md`, `specs/`, `design.md`, the previous artifact,
  `ledger.md` — with paths, not "from memory";
- open IDs from `ledger.md` that the step must account for under "Inputs Consumed";
- the step gate: `python3 scripts/verify-feedback.py --change <change> --gate <step>`;
- what to hand off next and to whom (a short summary: what to account for, what is
  open, what blocks).

The Verify subagent receives Build only as an artifact and evidence, never the
Build author's reasoning history. A string comparison of `author`/`verifier` is
only a lower bound; real independence is a separate context.

## Gates

One table. A gate that is not passed means the step is not complete and the next
one does not start.

| Gate | Command | Condition |
| --- | --- | --- |
| Frame | `--change <c> --gate frame` | `00-frame.md` complete; problem, metrics, scope, and criteria present |
| Plan | `--change <c> --gate plan` | + `10-plan.md` complete; tasks with DoD, decisions, risks |
| Build | `--change <c> --gate build` | + `20-build.md` complete; evidence and per-task commits |
| Verify | `--change <c> --gate verify` | + `30-verify.md` complete; independence, `AC-*` traceability, verify not older than frame/plan/build, declared stages |
| Learn | `--change <c> --gate learn` | + `40-learn.md` complete; metrics reconciled, next-cycle input present |
| Apply | `--change <c> --gate apply` | frame complete, ledger, substantive `proposal.md` and `specs/` **or** `skip_specs: true` |
| Archive | `--change <c> --gate archive` | exactly `--final`: all steps complete, open items carried over, `tasks.md` closed |

All gates are part of `scripts/verify-feedback.py`. `--gate archive` cannot be
weaker than `--final`. `--final` is also mandatory before archiving.

### Freshness and stages

- `updated` (ISO 8601) in the frontmatter of every step artifact. If frame, plan,
  or build is updated after a completed verify, the verify/archive gate fails. The
  field is optional: without it the validator warns but does not block.
- `x-verify-stages` in the change's `.openspec.yaml` enables multi-stage verify
  (`spec`, `code`, `security`, `qa`). Then `30-verify.md` needs a "Verification
  stages" section with `pass`/`skip`/`fail` verdicts; `fail` is a blocker, `skip`
  requires justification. Without the declaration the section is optional. The
  canonical key carries the `x-` prefix because bare `verify_stages` triggers a
  stock `openspec validate` warning (the alias is supported).

## Trivial and `skip_specs`

The exception is `trivial`: documentation, typos, formatting without a behavior
change. For it, create `feedback/waiver.md` with the reason, owner, date, and a
`D-###` decision, and set `skip_specs: true` in the change's `.openspec.yaml`
(otherwise stock `openspec validate` demands a spec delta). A waiver cannot be
combined with full-cycle steps or with changed `specs/`. The waiver decision is
recorded in `ledger.md`.

## Roles

- product task, discovery, scope, priorities, acceptance criteria —
  `.agents/agents/product-owner.md`;
- architecture, implementation, tests, CI, operations —
  `.agents/agents/developer.md`;
- test strategy, independent verification, regression, acceptance —
  `.agents/agents/tester.md`.

If a task spans several roles, work sequentially and hand the result over through
artifacts. Do not mix discovery, implementation, and independent verification in a
single pass.

Roles do not replace `openspec/config.yaml` and grant no additional access rights.

## Release

`main` is the delivery branch: framework code only, one squash commit per release,
no development history there. A release goes **only** through the script:

```sh
sh scripts/release-main.sh --dry-run   # plan: version, parent, file count, tag
sh scripts/release-main.sh             # publish: one commit, tag, wait for CI
sh scripts/release-main.sh --via-pr    # same, but via a PR and squash merge
```

The script checks the prerequisites itself (clean tree, `VERSION` = top `CHANGELOG`
section, tag free locally and on the server), runs `make check` on the tree it
publishes, and pushes with `--force-with-lease`: `main` is a snapshot, each release
replaces its single commit. A direct push to `main` is caught by the `main-history`
CI job: a merge commit in `main`'s history is an error.

The version is changed manually (`VERSION` + a section in `CHANGELOG.md`) **before**
running the script: the script does not invent a version number.

## Product publication

A project either publishes a product or it does not. A `publish.yaml` at the
repository root means "this project publishes a product"; without one the project
stays in single-repository mode, which is this template's own state — the
repository ships no manifest on purpose.

```sh
sh scripts/publish-product.sh --dry-run   # plan: tree, file list, diff
sh scripts/publish-product.sh             # one commit + one tag, one atomic push
```

The published set is the manifest's `source` directory (published at the product
root with the prefix stripped) plus the optional `readme`/`license` overrides.
Development content is refused: `openspec/`, `.agents/`, `AGENTS.md` and
`CONTRIBUTING*` at the product root, and a feedback artifact anywhere — while a
directory the product owns itself (its own `docs/`, its own `scripts/`) is
product content and is published. The product keeps its own `VERSION` and
`CHANGELOG.md` under the source root, and both are read from the built tree, so
the product version is independent of the framework's; the tag object is created
without a local ref, so a product `vX.Y.Z` never collides with the framework's
`vX.Y.Z`.

A local target — any path or `file:` URL, in any spelling — is refused by default;
`allow_local: true` in the manifest is the explicit opt-in for publishing to a
repository on this machine, and the development-repository guard then carries the
safety alone. A `file:` URL for another host is refused in both modes.

Every refusal names the condition and the remedy and exits non-zero: a dirty
tree, development content, a symlink, a gitlink, a product `VERSION` that
disagrees with its `CHANGELOG.md`, a remote head that is not a release of this
project, a duplicate tag, credentials in the manifest, a local target without the
opt-in. A publication is
all-or-nothing on the product remote: branch and tag go out in one atomic push,
and a server without atomic support makes the command refuse.

Prerequisites: git 2.30+ (for `git mktag`) and a product remote that supports
atomic push. Details: `README.md` "Release" → "Publish the product". Adopting an
existing, non-empty product repository is a documented **manual** reset, not a
flag.

## Commits

- One commit — one finished feature or a part of it.
- Two independent features — separate commits.
- Code, tests, and documentation for one feature — together.
- Refactoring not required by the feature — a separate commit.
- Detailed rules: `CONTRIBUTING.md`.
- The local `pre-commit` hook (`.githooks/pre-commit`) runs
  `verify-feedback.py --all`; a commit cannot bypass the process.

## Checks

`sh scripts/bootstrap.sh` (or `make bootstrap`) makes a clone's machine state ready on a new
machine: it checks the compatibility matrix and converges the hook path and the OpenSpec
workflow set. `--dry-run` reports without writing. It installs nothing.

- `make check` — all checks in one command (tests, reference cycle, report,
  OpenSpec, smoke gates of a fresh change).
- `python3 scripts/verify-feedback.py --change <change> --final` — before archiving.
- `python3 scripts/verify-feedback.py --change <change> --gate <step>` — a step gate.
- `python3 scripts/verify-feedback.py --all` — in CI and in `pre-commit`; a change
  without `feedback/` while tasks are closed is an error.
- `python3 scripts/feedback-report.py --all --include-archive` — cycle metrics
  (completeness, traceability, waiver, time to verify).
- `python3 -m unittest discover -s scripts/tests -v` — tests for the validator, the
  report, and the initializer.
- `openspec validate --all` — mandatory.
