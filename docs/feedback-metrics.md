> [Read in Russian: feedback-metrics.ru.md](feedback-metrics.ru.md)

# Feedback-loop metrics

Pilot: 3–5 equivalent changes before and after adopting P0/P1. Measured on
archived changes so that current work is not affected.

## Metrics

| Metric | Definition | Source | Target |
| --- | --- | --- | --- |
| Ledger completeness | Share of changes whose steps, IDs and required fields are filled in; denominator: all changes | report (`validator_pass_rate`) | ≥ 90% |
| Criteria traceability | Share of acceptance criteria traced in verify; denominator: all criteria in the frame | report (`traceability_rate`: `criteria_traced` / `criteria_total`) | 100% |
| Evidence reproducibility | Share of `done` tasks with substantive evidence and a commit reference; denominator: done tasks | report (`evidence_rate`: `evidence_reproducible` / `evidence_done`) | 100% |
| Process bypass | Share of `bypassed` changes (closed tasks without `feedback/`) and waivers without a `trivial` basis; denominator: all changes | report (`not_started`, `waiver_rate`) | 0% |
| Self-confirmation | Share of verifies where the verifier matched the author of Build/Plan; denominator: all changes | report (`self_verifications`) | 0% |
| Archive readiness | Share of changes that pass `--final`; denominator: all changes | report (`ready_to_archive`) | Growing |
| Time to verify | Time from Build complete to Verify complete; denominator: changes with both stamps | report (`time_to_verify_avg`) | Not growing |
| Verify freshness | Share of completed verifies that are not older than the frame/plan/build they verified; denominator: changes with a usable completed verify (`n/a` outside it) | report (`verify_freshness_rate`: `verify_freshness_fresh` / `verify_freshness_checked`) | 100% |
| Stage completeness | Share of changes with `x-verify-stages` where every declared stage has a verdict; denominator: changes that declare stages (`n/a` outside it) | report (`stage_completeness_rate`: `stage_completeness_complete` / `stage_completeness_declared`) | 100% |
| Post-release defects | Defects found outside the loop, per change | manual — measured outside the tool by definition | Decreasing |

## How to collect

- Automatically: `python3 scripts/feedback-report.py --all --include-archive`
  (or `--json` for machine processing). The report computes ledger completeness,
  criteria traceability, evidence reproducibility, self-confirmation, the waiver
  share, the share of `not-started`/`bypassed`, archive readiness
  (`ready_to_archive`), time to verify, verify freshness and stage completeness.
  Validity is computed without `--final`, so an unfinished change does not look
  "broken".
- Strict form and gate checks: `python3 scripts/verify-feedback.py --all --include-archive`.
- Freshness and stages are also gated: `--gate verify` fails if a stamped
  verify no longer matches its `verified-against`/`verified-tree` fingerprints
  (an unstamped one: if its `updated` is older than build/plan/frame), and if a declared stage is missing or
  has `fail`/an unjustified `skip`. The report reads the same rules and applies
  them to archived cycles too, so the two metrics have a denominator there.
- Step gate: `python3 scripts/verify-feedback.py --change <change> --gate <step>`
  (`frame|plan|build|verify|learn`).
- Gate before `apply`: `python3 scripts/verify-feedback.py --change <change> --gate apply`.
- Gate before archiving: `--gate archive` (equals `--final`).
- Manually: spot-check 2–3 changes for evidence reproducibility.
- Record the pilot results in a table with the columns "before", "after", and
  "conclusion".

### Fields in `--json`

The envelope holds `changes` (one object per change) and `summary`. Per change:
`name`, `path`, `mode`, `validator_passed`, `ready_to_archive`, `errors`,
`warnings`, `iterations`, `steps_total`, `steps_complete`, `self_verifications`,
`criteria_total`, `criteria_traced`, `evidence_done`, `evidence_reproducible`,
`tasks_open`, `risks_open`, `time_to_verify_days`, `verify_fresh`,
`stages_complete`. A metric that has no denominator is `null` in both outputs,
printed as `n/a`.

In the summary every share is a `*_rate` (0–1, or `null` when the denominator
is empty): `waiver_rate`, `validator_pass_rate`, `traceability_rate`,
`evidence_rate`, `verify_freshness_rate`, `stage_completeness_rate`. The counts
beside them are `changes`, `waivers`, `not_started`, `ready_to_archive`,
`self_verifications`, `tasks_open`, `risks_open`, `verify_freshness_fresh`,
`verify_freshness_checked`, `stage_completeness_complete`,
`stage_completeness_declared`, `time_to_verify_avg`.

## Baseline

Capture the first automatic report before adopting the changes and keep it next
to the pilot results — that is the "before". Example run over every cycle, archive included:

```sh
python3 scripts/feedback-report.py --all --include-archive
```

## Pilot success criterion

The process counts as adopted when ledger completeness is ≥ 90%, traceability is
100%, self-confirmation is 0%, and process bypass is explained by waivers.
