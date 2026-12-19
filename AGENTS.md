# Agent entry point

Read this file first, whatever the tool (Zed, Claude Code, Copilot, OpenCode, CI).
It is an index: the rules themselves live in one place each.

| What | Where |
| --- | --- |
| The change process (steps, invariants, gates, formats) — **mandatory** | `.agents/skills/feedback-loop/SKILL.md` |
| The current step's role charter | `.agents/agents/<role>.md` |
| Artifact templates | `.agents/skills/feedback-loop/templates/` |
| Commit rules | `CONTRIBUTING.md` |
| Product publication, checks and CI (for humans and publication tasks only) | `README.md` |

The framework layer sits on top of stock OpenSpec and is not optional: stock
commands and `/openspec-*` skills are tools inside its steps. The cycle is sized
by `x-cycle` in `.openspec.yaml`: `full` (default), `lite` (one `10-brief.md`
replaces frame + plan; the validator refuses lite below the computed minimum),
or `trivial` with `feedback/waiver.md`. Details: SKILL.md (invariant 11 and
"Cycle size").

## Steps, roles, gates

| Step | Role (separate subagent) | Artifact | Gate |
| --- | --- | --- | --- |
| Frame | `product-owner` | `proposal.md`, `specs/`, `00-frame.md` | `--gate frame` |
| Plan | `developer` | `design.md`, `tasks.md`, `10-plan.md` | `--gate plan` |
| Build | `developer` | code, commits, `20-build.md` | `--gate apply` before, `--gate build` after |
| Verify | `tester` — **not** the Plan/Build agent | `30-verify.md` | `--stamp-verify`, then `--gate verify` |
| Learn | `product-owner`, with archive | `40-learn.md` in the archive commit | `--gate learn`, FB-100 in `--gate archive` |

Gate command: `python3 scripts/verify-feedback.py --change <change> --gate <step>`.
A step that has not passed its gate is not complete. Archive only with
`sh scripts/archive-change.sh <change>`, never a direct `openspec archive`.

Artifacts live in `openspec/changes/<change>/feedback/iter-NN/`; the register is
`feedback/ledger.md`. The handoff contract for a step's subagent is in SKILL.md,
"How to run".

## Non-negotiables

- Do not delete register rows: change the status.
- Do not weaken tests, linters, or checks to pass a gate.
- One commit — one finished feature or part of one (`CONTRIBUTING.md`).
- Before a commit, `make check` must pass; the `pre-commit` hook runs
  `verify-feedback.py --all`.
- Roles grant no additional access rights.
