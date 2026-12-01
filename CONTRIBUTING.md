> [Read in Russian: CONTRIBUTING.ru.md](CONTRIBUTING.ru.md)

# Commit rules

## The main rule

Every commit contains **one finished feature or a finished part of it**.
Two independent features are committed as separate commits.

- **Feature** — observable behavior or capability: an endpoint, a command, a
  user scenario, a validation rule.
- **Part of a feature** — a coherent vertical slice that already works and is
  tested: issuing a token, the password reset endpoint, the password reset form.
- **Independent features** — things that can be released, reverted, and
  explained separately.

## What to commit together

- A feature's code, its tests, and the documentation that belongs to it.
- Migrations and configuration changes without which the feature does not work.
- A spec/design update, if it is part of that same feature.

## What to commit separately

- Two independent features.
- Refactoring that the feature does not require.
- A defect fix and new functionality.
- Dependency updates.
- Mass formatting or renaming unrelated to logic.
- CI changes that the feature does not require.

If independent changes have mixed in the working tree, split them into several
commits instead of sending them as one.

## How to split a large feature

Split by vertical slices, not by layers:

1. `feat(auth): add password reset token issuing` — domain logic + tests.
2. `feat(auth): add password reset endpoint` — API + tests.
3. `feat(auth): add password reset form` — UI + tests.

Do not make separate "code" and "tests" commits: the tests of a feature part go
with it. Every slice must build and pass its own checks.

## Commit message

The recommended format is Conventional Commits:

```
<type>(<scope>): <concise description in the imperative>

<why and what changed, if the subject does not make it obvious>
```

Types: `feat`, `fix`, `refactor`, `test`, `docs`, `perf`, `build`, `ci`,
`chore`.

Examples:

```
feat(auth): add password reset token issuing
fix(api): reject expired reset tokens
refactor(auth): extract token repository
docs(openspec): describe feedback loop
```

The subject answers "what was done", the body answers "why" and "what the
consequences are". Do not retell the diff in the body.

## Checklist before committing

- [ ] The change belongs to one feature or one part of it.
- [ ] The commit contains no unrelated changes.
- [ ] The code, tests, and documentation of this feature are together.
- [ ] The commit builds and passes the relevant checks.
- [ ] The commit can be reverted without reverting an independent feature.
- [ ] The message explains the reason for the change.
- [ ] The commit contains no secrets, tokens, or personal data.

## Rules of this repository (the template)

- Template development happens on the `feat/template-delta` branch, not on `main`.
- `main` keeps a single commit; merging happens only once development is finished.
- `specs/` and `changes/` are ignored only in the template; `scripts/init-project.sh`
  removes that block in a new project and sets `core.hooksPath=.githooks`.
- Before a step of a change: `python3 scripts/verify-feedback.py --change <change> --gate <step>`.
- Before archiving a change: `python3 scripts/verify-feedback.py --change <change> --gate archive`
  (equals `--final`). Archiving only through the helper:
  `sh scripts/archive-change.sh <change>` (gate → `openspec archive` → archive
  validation).
- The local `pre-commit` (`.githooks/pre-commit`) runs `verify-feedback.py --all`;
  install it with `make hooks` or `init-project.sh`.
- In CI: `python3 scripts/verify-feedback.py --all` and `openspec validate --all`.
- Locally before sending: `make check` (tests, the reference loop, the report, OpenSpec).
