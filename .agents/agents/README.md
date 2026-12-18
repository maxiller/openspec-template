# Agent roles

Canonical role charters for working with OpenSpec. They define the area of
responsibility, the rules, and the boundaries, but do not replace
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

## Process

The steps, the per-step subagent delegation, and the handoff contract are in
`.agents/skills/feedback-loop/SKILL.md`. Tool and practice ideas per role are in
`docs/roles-reference.md`.

## Collaboration rules

- One task — one lead role; the others join as reviewers.
- A handoff between roles is recorded as an artifact, not as a verbal "I fixed it".
- A divergence between requirements and implementation is recorded, not smoothed
  over.
- Roles do not weaken checks or expand scope without an explicit decision.
