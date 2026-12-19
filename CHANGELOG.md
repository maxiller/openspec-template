> [Read in Russian: CHANGELOG.ru.md](CHANGELOG.ru.md)

# Changelog

All notable changes to the template. The format is [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
versions follow [Semantic Versioning](https://semver.org/lang/ru/). The current version is in `VERSION`.

## [0.13.0] - 2026-12-19

### Changed

- **Learn is done with the archive.** `40-learn.md` shrinks to Acceptance,
  Input for Next Cycle and Step Gate and is written in the archive commit;
  `--gate archive` (and so `archive-change.sh`) refuses a missing, unfinished or
  partial learn (FB-100). A full cycle needs at most five agent contexts.
- **Less ID bookkeeping.** A ledger ID no longer has to be echoed by every step
  (FB-075 removed); "Inputs Consumed" is required only in the frame. Unknown cited
  IDs still fail. Step templates are about 20% shorter.
- `openspec/dev-config.yaml` is a sensitive path.

### Added

- **`verify-feedback.py --reopen-verify --change <c> --reason <text>`** reopens a
  stamped verify for defect fixes and records an accepted ledger decision, instead
  of hand-editing the tester's `30-verify.md`.

## [0.12.0] - 2026-12-19

### Added

- **Verify fingerprint.** `verify-feedback.py --stamp-verify` writes
  `verified-against` (artifact hash) and `verified-tree` (working-tree id) into
  `30-verify.md`; a verify is stale when either no longer matches (FB-092..FB-095),
  not by timestamps. `x-cycle` changes require a stamped verify.
- **Honest scenario-less traces.** An acceptance criterion with no spec scenario
  declares `— scenario: none (<kind>: <reason>)`, backed by an accepted ledger
  decision naming it; a change with a spec delta keeps at least one scenario
  criterion (FB-096..FB-099).
- **`x-sensitive-exclude`** in `openspec/config.yaml` (empty by default): globs of
  data files that do not force a `full` cycle. Code, extensionless, executable files
  and symlinks always stay sensitive.

## [0.11.0] - 2026-12-18

### Added

- **Cycle size: `x-cycle: full | lite | trivial`.** A change declares its cycle in
  `.openspec.yaml`; the validator computes the minimum (a new capability,
  `MODIFIED`/`REMOVED`/`RENAMED` requirements or a commit touching a sensitive path
  → `full`; only `ADDED` requirements → `lite`) and refuses a lower declaration.
  `lite` runs `10-brief.md` (frame and plan in one context), build, an independent
  verify and a short learn: three step contexts instead of five. A lite change that
  cites a commit this clone cannot resolve is refused (fail closed).
- **Project backlog `openspec/backlog.md` (`BL-###`).** Items carried out of an
  archived change stay citable; archived ledgers are never edited.
- **Error codes `[FB-NNN]`** on every validator error, with an "Enforced rules"
  table in `SKILL.md` kept in parity with the validator by a test.
- **Process cost in the report:** artifact-to-code line ratio and verify passes
  per change.
- **`PRODUCT_TEST` in the shipped `Makefile`** and `init-project.sh --product-test`:
  `make check` in a project runs the product's tests, or says they were skipped.
- **A two-remote development contract** (development repository only):
  `.githooks/pre-push` and `scripts/check-remotes.sh`.

### Changed

- **The mandatory reading per step is about 40% smaller.** `AGENTS.md` is a short
  index; `SKILL.md` is the single process description; role charters keep their
  rules, the tool catalogues moved to `docs/roles-reference.md`;
  `openspec/config.yaml` context is condensed.
- **Step templates are at most 40 lines.** Task, decision and risk tables live in
  `ledger.md`; a step artifact lists its `Changed IDs:`; "Inputs Consumed" lists
  open items only. Older artifacts with tables still validate.
- **AC acceptance is recorded in `40-learn.md` (`## Acceptance`)** instead of
  ticking the frame after verify.
- **Verify loop:** an edit to `feedback/` or docs after verify needs only a
  re-confirmation, not a new verify; a third verify pass needs an accepted or
  carried residue. A task may end `accepted` with a linked decision or risk.
- **The user template carries no framework-development content:** release
  scripts, framework tests, `examples/`, the development rules
  (`DEVELOPMENT.md`), `dev.mk`, the development CI workflow and the development
  backlog are excluded from the release tree, and the release refuses a tree that
  carries them. `init-project.sh` writes a project README stub. A project's
  `make check` takes seconds instead of about two minutes.
- **Release and publication share one set of primitives** (atomic branch and tag
  push, one CHANGELOG reader, one git floor); the validator and the report share
  one implementation of each rule.

### Fixed

- **`archive-change.sh` leaves the specs valid.** A new capability's Purpose is
  taken from its first added requirement (refused before archiving when missing),
  and the helper runs `openspec validate --all --strict` after archiving.
- **A future `updated` timestamp is rejected** (10-minute tolerance).
- **The report computes the verify-freshness and stage-completeness metrics** it
  documented.

## [0.10.0] - 2026-12-06

### Added

- **`.agents/skills/update-framework/` — a project generated from the template moves to
  a newer framework release.** The skill reads the project's `VERSION`, takes the newer
  release tag's tree from the template repository, merges it file by file with
  `git merge-file` (the project's own edits are three-way merged, not overwritten),
  refuses a release tag whose `VERSION` disagrees with it, and leaves the result for
  review instead of committing it. `openspec update` stays the command for the CLI's own
  machine-global skills; this skill is about the framework copy the project carries.
- **A design review after every update, run by a separate agent.** The last step of the
  procedure hands the updated framework and the project's `design.md`, specs and code to
  a product-owner agent that checks the application design against the new framework
  state. The review is read-only, and the reviewer's attestation is recorded separately
  from the snapshot check.
- **The spec rules demand RFC 2119 keywords.** `openspec/config.yaml` now says, where an
  agent writes a spec, that requirements use SHALL/MUST — what
  `openspec validate --all --strict` already required. The config-injection check now
  compares every declared `rules` list with the `rules` array the CLI returns, so a
  silently dropped or empty list fails instead of passing.

### Fixed

- **The gate validator counts table cells the way Markdown does.** A `|` inside a
  backtick code span or an escaped `\|` is content, not a delimiter, and a row whose cell
  count differs from its header is an error naming the file; before, a stray pipe shifted
  every later column without a word. Three rows of the archived
  `harden-openspec-integration` ledger had been written that way and are repaired here.
- **An inline `x-verify-stages` declaration is enforced.** `x-verify-stages: [qa]` was
  read as "no stages declared", which made the section optional and validated nothing;
  the inline list and the scalar form are now parsed, so a declared stage keeps its
  pass/skip/fail rules.
- **A Build task whose deliverable is a feedback artifact.** A ledger Commit cell of
  `none (artifact)` is the accepted sentinel; the rejection now names that rule instead
  of failing generically.
- **A ledger ID that belongs to a step which has not started.** A frame may pre-register
  plan work: at a step gate the future ID is a warning naming it, while `--all`,
  `--final` and archive stay strict, and an ID missing from a completed step artifact is
  still an error.
- **`scripts/init-project.sh` keeps piped output in order.** Stdout is line-buffered, so
  the wrapper's `Running:` line appears before the CLI banner in CI logs.
- **The Verify template names the active delta spec location.** While a change is active
  its scenarios live in `openspec/changes/<change>/specs/<capability>/spec.md`; the
  template now says that, and the post-archive `openspec/specs/` location.

### Notes

- The development branch carries the complete artifact history again: the
  `product-publication` (0.8.0) and `dev-environment-bootstrap` (0.9.0) cycles survived
  only as untracked files on the release-snapshot worktrees their threads ran in, where
  `.gitignore` keeps `openspec/changes` and `openspec/specs` out of the tree. Their
  archives and merged specs are restored from those worktrees.

## [0.9.0] - 2026-12-04

### Added

- **`scripts/bootstrap.sh` — a fresh clone becomes a working environment in one
  command.** It checks the compatibility matrix (git, Python, the OpenSpec CLI, and Node
  as advice) and converges the two settings a `git clone` cannot carry: the clone's
  `core.hooksPath=.githooks`, which is what makes the `feedback-loop` pre-commit gate run
  at all, and the machine-level OpenSpec workflow set, which is where `verify` lives and
  which silently does not travel with a clone. Every row prints the version found and the
  version required, all gaps are reported in one run rather than one failure at a time,
  and the command reports itself ready only when nothing is left to fix.
- **`--dry-run`** prints the same rows plus what it would write, and writes nothing, so a
  shared or work machine can be rehearsed before it is changed.
- **It installs nothing.** A missing or outdated tool is named with the command to run;
  there is no installer, no package manager and no network access on this path.
- **`make bootstrap`** as the entry point, next to `make hooks`.

### Changed

- **`README.md` "How to use"** gains the bootstrap step, and **"Compatibility and
  versions"** now says what is checked in an existing clone.
- **`README.md` "Workflow set"** documents the non-interactive equivalent of the picker,
  because a script cannot drive an interactive picker and because `profile: core` ignores
  a stored workflow list — the list and the profile have to move together.

### Notes

- The checked values are imported from `scripts/init_project.py` rather than copied, so
  the initialiser and the bootstrap cannot drift; the initialiser itself is unchanged.
- An unreadable machine configuration is reported as unverified and nothing is written:
  an answer the command could not read is never treated as a satisfied prerequisite.

## [0.8.0] - 2026-12-03

### Added

- **`scripts/publish-product.sh` — the product goes to its own repository.** A
  `publish.yaml` at the repository root declares that a project publishes a
  product (`source`, `remote`, optional `readme`/`license`); without it the project
  stays in single-repository mode and the command refuses, naming the expected
  path. The published tree is assembled from `HEAD` in a temporary
  `GIT_INDEX_FILE` — the working tree and the real index are never read or
  written — then committed as one commit and published with an annotated tag in a
  single `--atomic --force-with-lease` push, so a failed push leaves the product
  remote exactly as it was. `git mktag` builds the tag object and the push goes by
  object id, so the development repository gains no `refs/tags/v*` and a product
  version cannot collide with the framework's own tag.
- **The manifest is a restricted YAML subset** parsed by the standard library
  (`scripts/publish_product.py`): `key: value`, `- item`, `#` comments, blank
  lines. A mistake is refused by line number rather than half-understood, and no
  new dependency is added.
- **Guards with one condition phrase and one remedy each**: a missing manifest,
  an unparsable or unknown field, development content in `source`/`readme`/
  `license` (equal, inside or ancestor of `openspec/`, `.agents/`, `scripts/`,
  `docs/`, `AGENTS.md`, `CONTRIBUTING*`), an uncommitted or colliding override,
  credentials in the manifest or the current branch's own remote as the product
  remote, a dirty tree, a built tree with a symlink, a gitlink, a feedback
  artifact or development content at the product root, a product `VERSION` that
  disagrees with its `CHANGELOG.md`, a remote head that is not a release of this
  project, a duplicate tag, and a product remote that carries a branch other than
  `main` (refused with the command that deletes it). The product remote in the
  manifest is resolved the way git resolves it — `insteadOf`, relative paths, `~`,
  `file://` — and refused when it turns out to be the development repository or one
  of its remotes, or when it cannot be resolved at all. A product's own `docs/` and
  scripts are product content, not development content, and are published.
- **A local product remote is opt-in** (`allow_local`, default false). Five review
  rounds found five spellings of the development repository that reached it —
  relative paths, `localhost` case, percent-encoded hosts and paths, case-changed
  paths, symlinks, and finally loopback `file:` URLs (`127.0.0.1`, `127.1`,
  `0.0.0.0`, `[::1]`, `localhost.`, with ports). Enumeration was losing, so the
  posture changed: a local target is refused *before* it is classified, whatever its
  spelling, unless the manifest sets `allow_local: true`; with the opt-in the
  comparison is filesystem identity (`st_dev`/`st_ino`), which also covers
  case-insensitive volumes, symlinks and hard links. A `file:` URL for another host
  is refused in both modes.
- **Adopting an existing product repository by seeding**, documented in
  `README.md`/`README.ru.md`: publish into an empty local repository with
  `allow_local`, then push its root commit and tag to the product remote. The
  previous delete-the-branch recipe does not work on a default bare server
  (`receive.denyDeleteCurrent`).
- **`--dry-run`** prints the source, the remote, the base, the product version and
  tag, the tree id, the exact file list and the diff against the product remote,
  and creates no commit, no tag and no ref.
- **`make publish`** runs the command; `make check` never touches it.
- **`scripts/tests/test_publish_product.py`** — 57 cases on throwaway bare
  repositories (no network): every refusal, the opt-out path, first and second
  publication, a foreign remote head, a duplicate tag, a stale lease and a
  server-side rejection.

### Changed

- **`README.md`/`README.ru.md` gained a "Publish the product" section**, `AGENTS.md`
  a "Product publication" note, and `CONTRIBUTING.md`/`CONTRIBUTING.ru.md` state
  how commits work when one project has a development repository and a product
  repository. `examples/product-publication/publish.yaml` is an example manifest;
  the template itself ships none, so it stays in single-repository mode.

## [0.7.0] - 2026-12-01

### Added

- **The product owner searches for the best user path.** The charter now requires
  the frame to compare at least two end-to-end paths from the user's trigger to
  the outcome (steps, effort, error and drop-off risk), to pick one with a stated
  reason, and to record the choice as a `D-###` decision whose "Alternatives"
  column names the rejected paths — instead of accepting the first flow proposed
  (`.agents/agents/product-owner.md`).

### Changed

- **The framework and its tooling are in English.** `AGENTS.md`, `README`,
  `CONTRIBUTING`, the changelog, the role charters, the `feedback-loop` skill
  with its templates, `docs/`, the reference cycle in `examples/`, the messages
  of `scripts/*` and `openspec/config.yaml` were translated. The human-facing
  documents keep a Russian copy next to the English original: `README.ru.md`,
  `CONTRIBUTING.ru.md`, `CHANGELOG.ru.md`, `docs/feedback-metrics.ru.md`.

## [0.6.0] - 2026-11-30

### Added

- **`scripts/release-main.sh` — releasing to `main` as one squash commit.** The
  script checks the preconditions (clean tree, `VERSION` = top section of
  `CHANGELOG`, a free tag locally and on the server, `origin/main` an ancestor of
  what is being published), builds the commit in a temporary index (the working
  tree is untouched), removes `openspec/changes/**` and `openspec/specs/**` while
  keeping the directories and `.gitkeep`, runs `make check` in a temporary
  worktree of exactly the tree being published (`--force-with-lease`: `main` is a
  snapshot, so a fast-forward is impossible), tags it, and waits for CI. Flags:
  `--dry-run` (plan only), `--via-pr` (publish a branch and
  `gh pr merge --squash`), `--no-wait`.
- **`make release`** — a wrapper over the script.
- **The `main-history` CI job** — fails if a merge commit has appeared in
  `main`'s history: a manual push that bypasses the script no longer goes
  unnoticed.

### Changed

- The rule "`main` carries squash commits only, development history is not
  needed there" is recorded in `AGENTS.md` and `README.md` and enforced by a
  machine rather than by human memory.

## [0.5.1] - 2026-11-30

### Fixed

- **The `python (3.9)` job in CI.** `ubuntu-latest` moved to 26.04, where
  `actions/setup-python` no longer finds 3.9:
  `The version '3.9' was not found for Ubuntu 26.04`. The matrix now pins an
  image per row: 3.9 is tested on `ubuntu-24.04` (the minimum stated in the README
  stays verified), 3.12 on `ubuntu-latest`.

## [0.5.0] - 2026-11-30

Closing the gaps found by an end-to-end E2E run of the "a new project on top of
the template" scenario: the gates passed while the promised behavior did not
happen (F1–F14).

### Fixed

- **Guidance from `config.yaml` reaches the agent again (F1).** `guidance` items
  containing `": "` were parsed as mappings, and the CLI silently dropped the
  whole `apply`/`archive` operation. All entries are quoted, and
  `scripts/check-config-injection.sh` verifies what the project declares against
  what the CLI applied; the script is part of `make check` and CI.
- **`make check` no longer hides a CLI failure (F3).** The `openspec` target
  stops at the first error and calls `validate --all --strict`.
- **The archive gate became mandatory (F4).** A new entry point,
  `scripts/archive-change.sh`: gate → `openspec archive` → strict validation of
  the resulting archive. `make archive-check` (`--archived-only`) checks archives
  in the general run as well.
- **The gates are no softer than the stock contract (F5).** `--gate plan`
  requires `design.md`, `--gate apply` requires a `tasks.md` with tasks,
  `--final` requires a closed `tasks.md`.
- **A new project starts with an empty `openspec/` (F6).** `init_project.py`
  deletes the template's specs and archive while keeping the directories and
  `.gitkeep`; `--keep-template-artifacts` disables the deletion.
- **A project-local CLI install is found, and its absence is an error (F8).**
  `node_modules/.bin/openspec` and `npx --no-install` are taken into account;
  without the CLI `make check` fails, and `ALLOW_MISSING_OPENSPEC=1` restores the
  skip.
- **Store mode is switched off explicitly (F13).** `--all`, `--final`, and
  `--gate` fail with an explanation if the project declares `store:`; `--path`
  works.
- **The "none" marker and placeholders are recognized precisely (F2, F9).**
  "No test for an empty name" is a substantive line, not an empty one;
  comparisons such as "timeout < 3 s" are no longer treated as an unfilled
  template.
- **The commit reference is validated strictly (F14).** A SHA or a link to a
  commit/PR; arbitrary text containing a hex substring is not.
- **`consumes` messages distinguish the cause (F12).** "The step has not started
  yet" and "the path does not resolve" are different messages.

### Added

- The **Intake** procedure in `SKILL.md` and `AGENTS.md` (F10): from an agreed
  idea to a passed frame gate.
- The CLI matrix in CI: blocking 2.1.1 and 2.2.0, an advisory job on `@latest`
  (F7).
- The `rules.proposal` rule about the `## Why` and `## What Changes` headings
  (F11).

### Changed

- A waiver no longer produces placeholder noise in the ledger;
  `SKIP_FEEDBACK_HOOK=1` no longer promises a ledger entry (F14).

### Migration

- **Cleanup of the template artifacts runs once — on the first
  `init-project.sh` in a fresh clone** (while the template-only block is still in
  `.gitignore`). If you have already added your own specs and changes before the
  first run, use `--keep-template-artifacts`. A repeat run in an initialized
  project deletes nothing.
- Unfinished changes without `design.md`/`tasks.md` no longer pass
  `--gate plan`/`--gate apply`: complete the artifacts.
- Archived stacks are now checked strictly: a "none" in a descriptive column must
  be a whole cell (`none`, `no tasks`, `—`), not the start of a sentence.

## [0.4.0] - 2026-11-29

Tightening the integration with the stock openspec 2.1.1 and removing the
"templates × validator × pre-commit" deadlock (GAP-1…5 from the E2E analysis).

Plus two practices from a real OpenSpec-example project: verify freshness and
multi-stage verify.

### Fixed

- The deadlock of the loop's first step (GAP-1): a freshly copied step template
  (placeholders `iteration: <NN>`, `change: <change>` in the frontmatter,
  `status: draft`) no longer produces an avalanche of validator errors and no
  longer blocks pre-commit — the only gate message is "the step is not complete".
  The "task done without a commit" check and the author/verifier comparison apply
  only to completed steps; the "steps ↔ ledger" ID reconciliation applies only to
  complete steps (drafts with example rows from the template do not create
  phantom IDs).
- `--gate apply` is no longer greener than `--gate frame` (GAP-2): apply runs the
  full frame gate (artifact validation with draft tolerance + the complete
  requirement) before its own proposal/specs checks.
- Reconciliation of `tasks.md` with the ledger no longer re-reviews archived
  loops (GAP-5): their checklists are legitimately more detailed than the register
  (several subtasks per ledger task).
- `--gate apply` accepts a valid trivial waiver without requiring `00-frame.md`
  (waiver XOR full cycle routing) and validates the ledger structure, not just the
  existence of the file.
- The artifacts' frontmatter `change:` is compared with the active change
  directory name: a loop copied from another change no longer passes the gates.
- A table row with an ID but an empty descriptive column is an error in strict
  mode and a warning in draft; an explicit "none" without an ID remains legal.
- `iteration` is normalized: "01" and "1" are equivalent; the templates hint at
  the format in the frontmatter.
- Verify independence is conditional: matching author/verifier without a
  description of a separate context is an error, with a description it is a
  warning (the self-verifications metric in the report is preserved).
- The documentation no longer refers to the non-existent `openspec propose` /
  `openspec apply` commands: creation is `openspec new change <name>`, archiving
  is `openspec archive <change> -y`.
- Artifact templates: `consumes:` without absolute paths (resolved from the
  change root, the paths survive archiving).
- The `.githooks/pre-commit` header no longer refers to the non-existent
  `--install-hooks` flag.

### Added

- A freshness gate: an optional `updated` field (ISO 8601) in the steps'
  frontmatter. The verify gate and the archive check fail if frame/plan/build was
  updated later than a completed verify; older loops get a warning and the
  archive is not re-checked.
- Multi-stage verify: `x-verify-stages` in the change's `.openspec.yaml` and a
  "Verification stages" section in `30-verify.md` (spec/code/security/qa) with
  `pass`/`skip`/`fail` verdicts; `fail` is a blocker, `skip` requires a reason, a
  missing declared stage is an error. A bare `verify_stages` works as an alias but
  triggers a warning from the stock `openspec validate`.
- Templates, SKILL, AGENTS, README, `openspec/config.yaml`, and
  `docs/feedback-metrics.md` describe both mechanisms; the reference loop
  `examples/feedback` demonstrates them; unit tests AC-1…AC-7.
- `scripts/init_project.py` checks the openspec CLI version before
  `openspec init` (minimum 2.1.0): an outdated CLI is an error naming the actual
  and required versions, unparsed output is a warning.
- `activate_skills_scope` is tri-state (already/activated/None): a repeat run
  causes no warning and no config rewrite.
- CI: an "openspec update must not touch framework" step (hashes before/after), a
  step for the state of the openspec-* skills after init, a grep step "no
  non-existent commands".
- The staged-ownership contract in AGENTS.md, README, SKILL.md, and the
  `openspec/config.yaml` guidance: artifacts of the stock skills are drafts,
  refined at their own step; a step's gate checks only its own artifact.
- SKILL.md (GAP-1): a step template is copied only for the current step, not all
  at once.
- SKILL.md (GAP-3): the Plan step creates/updates `tasks.md` — the stock OpenSpec
  checklist (`- [ ] T-001: …`), in sync with `ledger.md`; it is read by
  `openspec archive` and the `/openspec-apply-change` skill.
- `scripts/smoke-gates.sh` + the `make smoke` target + a CI step (GAP-4): a live
  smoke "a fresh change + all templates at once → gate frame / gate apply /
  --all". Unit regressions for GAP-1/GAP-2 in
  `scripts/tests/test_verify_feedback.py`.

## [0.3.0] - 2026-11-26

Refinement based on the E2E analysis: bootstrap gaps closed, gates brought in
line with the documentation, and the framework layer turned into an explicit,
mandatory entry point for the agent.

### Added

- `AGENTS.md` begins with "Starting index (START HERE)": the mandatory reading
  order and the rule "the layer is mandatory on top of the stock OpenSpec".
- A delegation section: every step goes to a separate subagent holding that
  step's role, with a handover contract (inputs, open IDs, gate, who comes next);
  Verify — a different agent.
- A gate for every step: `--gate frame|plan|build|verify|learn`, `--gate apply`,
  `--gate archive` (== `--final`).
- `.githooks/pre-commit` (in git) runs `verify-feedback.py --all`;
  `init-project.py` sets `core.hooksPath=.githooks` idempotently, including in a
  git worktree/submodule.
- Stable criteria traceability by `AC-1`, `AC-2`, … with backward compatibility
  by criteria text.
- `skip_specs: true` supported for the waiver and `--gate apply`, documented.
- Explicit "none" rows in tables (by the descriptive column) no longer require an
  ID.
- A check that Build evidence is substantive and that the commit format is right
  (SHA/PR).
- Tests: `--gate archive == --final`, placeholder rows, `skip_specs`, step gates,
  installation and idempotency of the git hooks.

### Changed

- `README.md`, `AGENTS.md`, `SKILL.md`, the role charters, `config.yaml`,
  `Makefile`, and CI are brought to a single gate table.
- `openspec/config.yaml` injects the mandatory index reading and the delegation
  into every artifact, `apply`, and `archive`.
- `init-project.sh` is a thin wrapper over `init_project.py`, which checks its own
  post-condition instead of printing a false "done".

### Fixed

- `--gate archive` cannot be softer than `--final` (a shared final check).
- `--gate apply` requires a substantive `proposal.md` and `specs/` or
  `skip_specs: true`, not just frame.
- `.gitignore` keeps the template delta-only again and ignores `simtmp/`.
- CI checks `core.hooksPath`, the removal of the ignore, and the idempotency of
  bootstrap.

## [0.2.0] - 2026-11-26

The first changes after evaluating the template as a product: closing process
bypass, measurability, and packaging the lifecycle.

### Added

- `scripts/feedback-report.py` — the loop metrics report: completeness, criteria
  traceability, evidence reproducibility, self-confirmation, the waiver share,
  time to verify. Supports text and `--json` output.
- `scripts/tests/test_feedback_report.py` — unit tests for the report.
- `Makefile` with `make check` — a single command for all checks.
- `VERSION` and `CHANGELOG.md` — versioning and change history.
- A compatibility section in `README.md`: the minimum and tested versions of the
  OpenSpec CLI and Python.

### Changed

- The waiver is tightened: a reference to a `D-###` decision with `accepted`
  status in `ledger.md` is mandatory, the basis (`reason`) must be substantive
  without placeholders, and the date must be valid. A waiver cannot be combined
  with full-cycle steps.
- `validate_ledger` returns decision statuses and is used to validate the waiver.
- README aligned with actual behavior: Python 3.9+ is required (verified on
  3.9.6), the report and `make check` are added.

### Fixed

- Process bypass closed: a single `waiver.md` file no longer disables the form
  checks. A waiver passes its own strict validation and cannot coexist with step
  artifacts.

## [0.1.0] - 2026-11-25

Initial template.

### Added

- The single `feedback-loop` process (frame → plan → build → verify → learn) and
  the role charters `product-owner`, `developer`, `tester`.
- The `scripts/verify-feedback.py` machine validator, unit tests, and CI.
- The reference loop in `examples/feedback/`, the pilot metrics,
  `init-project.sh`.
- `openspec/config.yaml` with context, rules, and operations.
