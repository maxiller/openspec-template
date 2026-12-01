> [Read in Russian: feedback-metrics.ru.md](feedback-metrics.ru.md)

# Feedback-loop metrics

Pilot: 3–5 equivalent changes before and after adopting P0/P1. Measured on
archived changes so that current work is not affected.

## Metrics

| Metric | Definition | Target |
| --- | --- | --- |
| Ledger completeness | Share of changes where all steps, IDs, and required fields are filled in | ≥ 90% |
| Criteria traceability | Share of acceptance criteria that have a spec scenario, a check, and a result | 100% |
| Evidence reproducibility | Share of `done` tasks with a commit and a command/link | 100% |
| Process bypass | Share of `bypassed` changes (closed tasks without `feedback/`) and waivers without a `trivial` basis | 0% |
| Self-confirmation | Share of verifies where the verifier matched the author of Build/Plan | 0% |
| Archive readiness | Share of changes that pass `--final` | Growing |
| Time to verify | Time from Build complete to Verify complete | Not growing |
| Verify freshness | Share of completed verifies that are not older than the frame/plan/build they verified | 100% |
| Stage completeness | Share of changes with `x-verify-stages` where all declared stages have a verdict | 100% |
| Post-release defects | Defects found outside the loop, per change | Decreasing |

## How to collect

- Automatically: `python3 scripts/feedback-report.py --all --include-archive`
  (or `--json` for machine processing). The report computes ledger completeness,
  criteria traceability, evidence reproducibility, self-confirmation, the waiver
  share, the share of `not-started`/`bypassed`, archive readiness
  (`ready_to_archive`), and time to verify. Validity is computed without
  `--final`, so an unfinished change does not look "broken".
- Strict form and gate checks: `python3 scripts/verify-feedback.py --all --include-archive`.
- Freshness and stages are machine-visible in the gates: `--gate verify` fails if
  the verify `updated` is older than build/plan/frame, and if a declared stage is
  missing or has `fail`/an unjustified `skip`.
- Step gate: `python3 scripts/verify-feedback.py --change <change> --gate <step>`
  (`frame|plan|build|verify|learn`).
- Gate before `apply`: `python3 scripts/verify-feedback.py --change <change> --gate apply`.
- Gate before archiving: `--gate archive` (equals `--final`).
- Manually: spot-check 2–3 changes for evidence reproducibility.
- Record the pilot results in a table with the columns "before", "after", and
  "conclusion".

## Baseline

Capture the first automatic report before adopting the changes and keep it next
to the pilot results — that is the "before". Example run on the reference loop:

```sh
python3 scripts/feedback-report.py --path examples/feedback
```

## Pilot success criterion

The process counts as adopted when ledger completeness is ≥ 90%, traceability is
100%, self-confirmation is 0%, and process bypass is explained by waivers.
