---
name: update-framework
description: Update a project generated from this framework to a newer framework release taken from the template repository. Use when the project's VERSION is behind the template's newest release tag, or when asked to update the framework, sync with the template, or port framework improvements into the project.
---

# Update the framework

A project generated from this template carries a copy of the framework in
`.agents/`, `scripts/`, `Makefile`, `examples/`, `docs/` and a few root files.
The framework keeps changing; `openspec update` does not bring any of it — it
manages only the OpenSpec CLI's own machine-global skills. This skill moves the
project from the release it runs (`VERSION`) to a newer release tag of the
template.

The contract this procedure implements is the `framework-update` capability: its
requirements and scenarios live next to this repository's changes
(`openspec/changes/add-framework-update-skill/specs/framework-update/spec.md`
until that change is archived, `openspec/specs/framework-update/spec.md` after).

## When to use

- `VERSION` is older than the newest release tag of the template repository.
- Someone asks to update the framework, sync with the template, or bring in a
  framework fix.

Do not use it to update the OpenSpec CLI (`openspec update`), to migrate the
project's own artifacts, or to downgrade.

## What the framework owns

The definition is derived, never hand-listed: **a path is the framework's if it
exists in the target release tree** and is not one of the project-owned paths
below. That includes `.github/`, `LICENSE`, root documents, and
`.agents/skills/update-framework/` itself.

The project owns these, and an update never writes them:

- `openspec/config.yaml`;
- `openspec/changes/**` and `openspec/specs/**`;
- `.gitignore` — `scripts/init_project.py` removes the template-only block from
  it, so every generated project's copy differs from the release by design; a
  release that changes `.gitignore` is reported for manual reconciliation;
- `.agents/skills/<name>/` for every name the framework does not ship (it ships
  `feedback-loop/` and `update-framework/` at the time of writing — check the
  target tree instead of trusting this sentence);
- the application code: everything that does not exist in the target release
  tree.

`.github/` is not on this list: the workflows ship with the framework, so they are
framework-owned, and a project that edits them hits the stop in step 7.

## Procedure

Work through the steps in order. Stop at the first step that says so; a partial
update is not an acceptable outcome.

### 1. Preconditions

```sh
git status --porcelain
git ls-files --others --exclude-standard
```

Both must be empty. Ignored files are allowed to exist, but they will be checked
again in step 7 — see there.

Stop on a dirty tree: without it the checkpoint cannot tell the framework's files
from the project's.

### 2. Find the template repository

```sh
git remote -v
```

If no remote points at the template, add one — a URL or a local path both work:

```sh
git remote add framework <url-or-path-to-the-template>
```

Ask the human when the source is unknown. Never guess a URL.

### 3. Fetch the releases into their own namespace

```sh
git fetch --prune --no-tags framework '+refs/tags/*:refs/framework/tags/*'
```

The namespace matters: the project's own tags stay out of the comparison, so a
project that tags its own releases cannot be mistaken for the template. The
force flag (`+`) is what lets a template tag be re-fetched after it was moved;
`--no-tags` keeps the template's tags out of the project's own tag namespace.

If the fetch fails, stop and report it. Stale `refs/framework/tags/*` from an
earlier run would silently pin an old target, which is why the fetch prunes.

### 4. Resolve the base and the target release

```sh
base="v$(tr -d '[:space:]' < VERSION)"
git rev-parse --verify --quiet "refs/framework/tags/$base"
target=$(git for-each-ref --sort=-v:refname --format='%(refname:lstrip=3)' \
           refs/framework/tags | head -1)
```

If `$base` does not exist, the project's `VERSION` does not correspond to a
release of the template — stop and report that, because a wrong base makes every
check below meaningless.

Then make both ends agree with their own tag:

```sh
git show "refs/framework/tags/$target:VERSION"
```

That must print the target's version number. If it does not, the release
contract is broken (`main` carries one squashed commit per release and
`scripts/release-main.sh` refuses otherwise) — stop: applying such a tag leaves
the project claiming a version it does not run. The base tag deserves the same
look when the project's `VERSION` and the tag disagree.

### 5. Compare the versions

If the base equals the target, the project is on the newest release. Report
"nothing to update" and stop; do not touch a file.

Otherwise list the releases the update crosses — by position in version order,
never by comparing tag names as strings (`v0.10.0` sorts below `v0.9.0` that
way):

```sh
git for-each-ref --sort=v:refname --format='%(refname:lstrip=3)' \
  refs/framework/tags | sed -n "/^$base\$/,\$p" | tail -n +2
```

### 6. List the candidates and the skipped paths

```sh
git diff --name-only "refs/framework/tags/$base" "refs/framework/tags/$target"
```

Every path in that list is a candidate, deletions included: a path the release
deletes does not exist in the target tree, and reading "exists in the target" as
the test would leave it behind while the project claims the new version.

Split the candidates into framework paths and project-owned paths (see above).
The second list is never written; report it as "skipped, manual". The first list
is written or deleted by step 9.

### 7. Detect anything that would be overwritten

Two checks, both mandatory — the first sees tracked files only, the second sees
what git does not track:

```sh
git diff --quiet "refs/framework/tags/$base" -- <path>   # non-zero: modified
if [ -e <path> ]; then git ls-files --error-unmatch <path>; fi   # non-zero: untracked
```

The `[ -e ]` guard matters: a file the release *adds* does not exist yet, and
`git ls-files --error-unmatch` fails for it too — without the guard every added
file would be read as an untracked file of the project's.

A framework path that is modified, or that exists on disk but is not tracked
(ignored or untracked), would be overwritten by step 9. **Stop before writing a
single file** and report each such path with the base release and whether it is
modified or untracked. Hand the decision to the human: `git apply --3way` for a
text patch, a manual reconciliation, or an explicit "overwrite this one" whose
outcome is recorded. Do not overwrite and do not merge silently.

### 8. Record the baseline and create the checkpoint

```sh
make check            # or the fallback in step 10
git branch -f "framework-checkpoint-$target"
```

Run the project's checks **before** the update: without a baseline a red result
afterwards cannot be attributed, and a project that was already broken looks like
a broken update.

If the baseline is red, stop and ask the human whether to continue. Continue only
on an explicit yes, and record in the report that the baseline was red, that the
update therefore cannot be attributed, and what the human answered. Never continue
silently: the report is the only place where that decision survives.

The checkpoint is a branch, so `git branch -f` also replaces a checkpoint left by
an earlier attempt — say in the report when that happens.

### 9. Apply the release

```sh
git checkout "refs/framework/tags/$target" -- <path> ...   # paths in the target
git rm --quiet <path> ...                                  # paths the release deleted
```

Deleted paths come from `git diff --name-status "refs/framework/tags/$base"
"refs/framework/tags/$target"` and its `D` rows. A rename appears as `D` + `A`
and is handled by the same two commands.

### 10. Run the project's checks again

```sh
make check
```

If the project has no `Makefile`, or its `Makefile` is itself locally modified,
run what the framework guarantees:

```sh
python3 scripts/verify-feedback.py --all
openspec validate --all
```

### 11. Design review

The agent that applied the release cannot judge its own assumptions. Delegate the
review of the project's design against the framework state it now runs to a
**separate context acting as the `product-owner`** — a subagent or a separate
session that reads `.agents/agents/product-owner.md` first, or a human who acts as
the product owner in their own context. This is the per-step delegation pattern of
`feedback-loop` invariant 15, borrowed by a step that is not part of the loop: the
updating agent must never perform the review itself.

The reviewer reads and reports. It writes nothing: no fixes, no edits to
`openspec/config.yaml`, `openspec/specs/**`, `openspec/changes/**` or a project
design document, and no follow-up change.

The review is an addition, not a substitute: the baseline in step 8, the
post-update checks in step 10 and their results in step 12 keep their place and
their order, and no design review explains away a red check.

**What to pass.** A fresh context inherits neither this shell nor this
conversation, so hand the reviewer everything explicitly:

- `$base` and `$target` from step 4, which the reviewer exports in its own shell;
- the crossed-release list from step 5, verbatim — the reviewer does not recompute
  it;
- the framework candidate list from step 6, so the reviewer knows what changed on
  the framework side;
- the project anchors to read: `openspec/config.yaml`, `openspec/specs/**`, the
  active `openspec/changes/**`, and the project's own design documents at whatever
  paths it keeps. No layout is prescribed; an anchor the project does not have is
  itself a finding;
- the two read-only commands below, so the reviewer reads the release instead of
  trusting this agent's summary:

  ```sh
  # what the crossed releases added to the changelog (guidance-level evidence)
  git diff "refs/framework/tags/$base" "refs/framework/tags/$target" -- CHANGELOG.md

  # the framework guidance, charters and skills that changed, plus the
  # framework-side config.yaml guidance the project did not receive
  git diff "refs/framework/tags/$base" "refs/framework/tags/$target" \
    -- .agents/ docs/ README.md README.ru.md openspec/config.yaml
  ```

- the read-only rule and the output format below.

**Read-only.** Three layers keep the review from sliding into a migration:

1. this step and the `framework-update` capability state that the reviewer reports
   and never applies;
2. the returned block lists the project artifacts read and attests that none was
   written, so the reviewer is accountable by name;
3. the updater's snapshot check, below, is mechanical and covers the tracked design
   documents git reports, at any path, without a declared layout.

```sh
git status --porcelain     # record immediately before delegating the review
# ... delegate the review ...
git status --porcelain     # compare after it returns
```

The two outputs must be identical. A difference is a read-only violation: list the
differing paths and **stop before the completion claim in step 12 and before the
commit in step 13** — the update is not finished, and a human decides what the
difference means. The snapshot proves the tree was unchanged when the review
ended; it cannot prove that nothing was written and reverted in between, and it
does not report gitignored paths, so a write to an ignored design document is
outside this layer and rests on the instruction and the attestation alone.

**What comes back.** One block, in exactly this shape:

```
Design review: ran in a separate product-owner context | declined by <name> | did not run
Project artifacts read:
- <path>
- <path>
Findings:
| Kind | Project artifact | Framework evidence | Finding | Suggested follow-up |
| drift | openspec/config.yaml | CHANGELOG.md 0.7.0, product-owner charter | ... | ... |
Project-owned files untouched: <reviewer's attestation that it wrote nothing>
```

- **Kind** is exactly one of `drift` (the project's guidance contradicts the new
  framework guidance), `gap` (the project misses something the framework now
  expects, or keeps no readable design artifact) or `newly available capability`
  (a crossed release added something the project does not use).
- **Framework evidence** cites the changed guidance, charter, skill or the
  `CHANGELOG.md` section of a crossed release. A finding without that evidence is
  not reported.
- An empty artifact list is a `gap` naming the missing design artifact, never a
  clean review.
- A review with no findings says so explicitly, after the artifact list.
- Each finding is reported and left alone: acting on one is a separate change with
  its own feedback loop.

**When no reviewer is available.** A human product owner in a separate context is
a reviewer, not a decline. If neither a separate context nor a human can be had,
the review **did not run**: the report says that, and it is not treated as a
decline.

### 12. Report

State, in this order:

- from → to (`$base` → `$target`) and the releases crossed, from step 5;
- files written, files deleted, paths skipped as project-owned;
- conflicts from step 7, if any, and that the update stopped there;
- the baseline result from step 8 and the result after the update, verbatim;
- the rollback command: `git reset --hard framework-checkpoint-<target>`;
- every path from step 6 that was skipped, `openspec/config.yaml` and
  `.gitignore` included: a skipped path is the human's to reconcile, and
  `openspec/config.yaml` guidance changes are traced through the release section
  of `CHANGELOG.md`;
- the design-review block from step 11, in its own format: which review happened,
  the project artifacts read, the findings table and the reviewer's no-write
  attestation, then the updater's own snapshot result — unchanged, or the
  differing paths that stopped the update;
- when a human declined the review, `Design review: declined by <name>` and the
  consequence: the project's design was not reconciled with the new framework
  state. A decline names who decided it and is not presented as a clean review.

Report success only when the baseline from step 8 was green, the checks after the
update in step 10 passed, **and** the design review ran or a human explicitly
declined it. Otherwise report the failing check or the missing review and print the
rollback command — never a green summary over a red check, and never an update
called complete on a review that did not happen.

### 13. Commit

Commit only a completed update — one whose checks passed and whose design review
ran or was explicitly declined. When the review did not run and no one declined it,
stop before the commit and hand the decision to the human: provide a reviewer, or
decline explicitly. The report, the check results and the rollback command already
exist; the update is simply not finished.

One commit for the whole update:

```
chore(framework): update to <target>
```

A separate commit is fine only when a human resolves conflicts in a way worth
recording on its own.

## What this skill does not do

- Migrate `openspec/config.yaml`, `openspec/changes/**` or `openspec/specs/**`.
- Update the OpenSpec CLI, Node.js, or the enabled profile set.
- Downgrade, or pin the project to an older release.
- Merge the template's history: `main` is one squashed commit per release, so
  there is no ancestry to merge.
- Reconcile framework guidance that changed in `openspec/config.yaml`.
- Apply a design-review finding or open the change it needs: each finding is a
  separate change with its own feedback loop.
- Decide what an ignored or untracked file at a framework path means — it stops
  and asks.
