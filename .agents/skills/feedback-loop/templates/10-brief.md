---
step: brief
iteration: <NN>
change: <change>
role: product-owner+developer
author: <name>
status: draft
updated:
consumes:
  - proposal.md
  - specs/
---

# Brief (x-cycle: lite, replaces frame + plan): <change>

## Problem

<What is wrong today and for whom; one short paragraph.>

## Acceptance Criteria

- [ ] AC-1: <verifiable criterion> — scenario "<Scenario name>".
No scenario (doc/repo/process only): end the AC with `— scenario: none (<kind>: <reason>)`, plus a ledger D-### naming it.

## Approach

<Files to change and how; tasks T-### live in ledger.md only.>

## Test Plan

- <Command or check per AC.>

## Handoff to Build

Changed IDs: T-001 (ledger tasks this brief adds). Read: proposal.md, specs/, ledger.md.

## Step Gate

- [ ] Every AC names a spec scenario and a check.
- [ ] Tasks are in `ledger.md` with a definition of done.
