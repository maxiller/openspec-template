# Agent roles

Canonical role charters for working with OpenSpec. They define the area of
responsibility, the professional stack, and the boundaries, but do not replace
`openspec/config.yaml` and grant no additional access rights.

| Role | File | Main responsibility |
| --- | --- | --- |
| Product owner | `product-owner.md` | Problem, value, scope, priority, acceptance criteria, acceptance |
| Developer | `developer.md` | Design, tasks, code, tests, CI, security, operations |
| Tester | `tester.md` | Independent verification, automated tests, risks, evidence, release decision |

## Who owns what in OpenSpec

| Artifact | Product owner | Developer | Tester |
| --- | --- | --- | --- |
| `proposal.md` | **Owns** | Advises | Checks verifiability |
| `specs/` | Agrees | Implements | Checks scenarios |
| `design.md` | Reviews | **Owns** | Reviews testability |
| `tasks.md` | Checks scope | **Owns** | Checks test tasks |
| Implementation | Accepts | **Owns** | Checks |
| Verification | Makes the decision | Fixes | **Owns** |

## How to connect a role to a tool

Roles live in `.agents/agents/` and are not tied to a specific AI tool.

- **Claude Code:** copy or symlink the needed files into `.claude/agents/`.
- **OpenCode:** copy them into `.opencode/agent/`.
- **Zed and others:** point to the role file path in the agent profile or add its
  content to the task context.
- **Universally:** ask the agent explicitly: "Work by the role in
  `.agents/agents/tester.md`".

Not every tool reads `.agents/agents/` automatically. `AGENTS.md` at the root sets
up role routing for those that support it.

## Feedback loop

The step-by-step process lives in `.agents/skills/feedback-loop/`:
frame → plan → build → verify → learn.

| Step | Lead role |
| --- | --- |
| Frame | `product-owner` |
| Plan | `developer` |
| Build | `developer` |
| Verify | `tester` |
| Learn | `product-owner` with everyone participating |

Each step leaves an artifact in `openspec/changes/<change>/feedback/iter-NN/` and
updates `ledger.md` with tasks, decisions, and risks. The next step must account
for the previous step's open items. Before archiving, run
`python3 scripts/verify-feedback.py --change <change> --final`.

## Delegating a step to a subagent

Run every step in a separate context — delegate it to a subagent with the step's
role (`frame`/`learn` → `product-owner`, `plan`/`build` → `developer`, `verify` →
an independent `tester`). For Verify, take a **different** agent than Plan/Build
and pass only artifacts and evidence, with no reasoning history. In the message to
the subagent state: the change and `iter-NN`; the path of the step and its
artifact; the files to read with their paths; the open IDs from `ledger.md`; the
gate command `--gate <step>`; what to hand off next and to whom.

## Collaboration rules

- One task — one lead role; the others join as reviewers.
- A handoff between roles is recorded as an artifact, not as a verbal "I fixed it".
- A divergence between requirements and implementation is recorded, not smoothed
  over.
- Roles do not weaken checks or expand scope without an explicit decision.
