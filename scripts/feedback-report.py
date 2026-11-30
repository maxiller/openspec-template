#!/usr/bin/env python3
"""Report feedback-loop metrics for OpenSpec changes.

Reuses the checks from ``verify-feedback.py`` and turns them into product
metrics (report card): completeness, traceability, evidence reproducibility,
self-verification, waiver rate and time-to-verify.

Usage:
    python3 scripts/feedback-report.py --all [--root .] [--include-archive]
    python3 scripts/feedback-report.py --path examples/feedback
    python3 scripts/feedback-report.py --all --json

Exit code 0 unless the report itself cannot run. Metric findings are data,
not failures; use ``verify-feedback.py`` for pass/fail gating.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("verify-feedback.py")
_spec = importlib.util.spec_from_file_location("verify_feedback", MODULE_PATH)
assert _spec and _spec.loader
vf = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = vf
_spec.loader.exec_module(vf)


def discover_feedback(args: argparse.Namespace) -> list[Path]:
    if args.path:
        path = Path(args.path)
        return [path] if path.is_dir() else []
    root = Path(args.root)
    changes = root / "openspec" / "changes"
    if not changes.is_dir():
        return []
    targets: list[Path] = []
    if args.change:
        targets.append(changes / args.change / "feedback")
    else:
        for child in sorted(changes.iterdir()):
            if child.is_dir() and child.name != "archive":
                targets.append(child / "feedback")
        if args.include_archive:
            archive = changes / "archive"
            if archive.is_dir():
                targets.extend(sorted(archive.rglob("feedback")))
    return targets


def step_status(path: Path) -> str:
    return vf.parse_frontmatter(path.read_text(encoding="utf-8")).get("status", "").strip().lower()


def ledger_open_items(feedback: Path) -> tuple[int, int]:
    path = feedback / "ledger.md"
    if not path.is_file():
        return 0, 0
    sections = vf.parse_sections(path.read_text(encoding="utf-8"))
    tasks_open = _count_status(
        sections.get("Задачи", []), {"open", "in_progress"}
    )
    risks_open = _count_status(sections.get("Риски", []), {"open", "mitigated"})
    return tasks_open, risks_open


def _count_status(lines: list[str], open_statuses: set[str]) -> int:
    parsed = vf.parse_table(lines)
    if parsed is None:
        return 0
    header, rows = parsed
    if "Статус" not in header:
        return 0
    index = header.index("Статус")
    return sum(
        1
        for row in vf.non_empty_rows(rows)
        if vf.row_value(row, index).lower() in open_statuses
    )


def build_evidence(build: Path) -> tuple[int, int]:
    """Return (done tasks, done tasks with evidence and commit)."""
    sections = vf.parse_sections(build.read_text(encoding="utf-8"))
    parsed = vf.parse_table(sections.get("Задачи", []))
    if parsed is None:
        return 0, 0
    header, rows = parsed
    needed = {"Статус", "Доказательство", "Commit"}
    if not needed <= set(header):
        return 0, 0
    status_i = header.index("Статус")
    evidence_i = header.index("Доказательство")
    commit_i = header.index("Commit")
    done = reproducible = 0
    for row in vf.non_empty_rows(rows):
        if vf.row_value(row, status_i).lower() != "done":
            continue
        done += 1
        if vf.row_value(row, evidence_i) and vf.row_value(row, commit_i):
            reproducible += 1
    return done, reproducible


def traceability(frame: Path, verify: Path) -> tuple[int, int]:
    """Return (acceptance criteria, criteria traced in verify)."""
    criteria = vf.extract_criteria_entries(frame)
    sections = vf.parse_sections(verify.read_text(encoding="utf-8"))
    parsed = vf.parse_table(sections.get("Трассировка критериев", []))
    trace_ids: set[str] = set()
    traced_text: set[str] = set()
    if parsed is not None:
        header, rows = parsed
        if "Критерий приёмки" in header:
            index = header.index("Критерий приёмки")
            for row in vf.non_empty_rows(rows):
                value = vf.row_value(row, index)
                ac = vf.AC_ID_RE.fullmatch(value.strip())
                if ac:
                    trace_ids.add(ac.group(1).upper())
                    continue
                normalized = vf.normalize(value)
                if normalized:
                    traced_text.add(normalized)
    traced_count = sum(
        1
        for ac_id, text in criteria
        if (ac_id and ac_id in trace_ids) or vf.normalize(text) in traced_text
    )
    return len(criteria), traced_count


def time_to_verify_days(feedback: Path) -> int | None:
    path = feedback / "ledger.md"
    if not path.is_file():
        return None
    sections = vf.parse_sections(path.read_text(encoding="utf-8"))
    parsed = vf.parse_table(sections.get("Журнал шагов", []))
    if parsed is None:
        return None
    header, rows = parsed
    if not {"Шаг", "Статус", "Дата"} <= set(header):
        return None
    step_i = header.index("Шаг")
    status_i = header.index("Статус")
    date_i = header.index("Дата")
    dates: dict[str, date] = {}
    for row in vf.non_empty_rows(rows):
        if vf.row_value(row, status_i).lower() != "complete":
            continue
        step = vf.row_value(row, step_i).lower()
        try:
            dates[step] = date.fromisoformat(vf.row_value(row, date_i))
        except ValueError:
            continue
    if "build" in dates and "verify" in dates and dates["verify"] >= dates["build"]:
        return (dates["verify"] - dates["build"]).days
    return None


def analyze(feedback: Path) -> dict:
    change_dir = feedback.parent if feedback.name == "feedback" else None
    if not feedback.is_dir():
        checked = vf.change_checked_tasks(change_dir)
        return {
            "name": feedback.parent.name if feedback.name == "feedback" else str(feedback),
            "path": str(feedback),
            "mode": "bypassed" if checked else "not-started",
            "validator_passed": not checked,
            "ready_to_archive": False,
            "errors": 1 if checked else 0,
            "warnings": 0 if checked else 1,
            "iterations": 0,
            "steps_total": 0,
            "steps_complete": 0,
            "self_verifications": 0,
            "criteria_total": 0,
            "criteria_traced": 0,
            "evidence_done": 0,
            "evidence_reproducible": 0,
            "tasks_open": 0,
            "risks_open": 0,
            "time_to_verify_days": None,
        }

    result = vf.Result()
    vf.validate_feedback(result, feedback, False, change_dir)
    archive_result = vf.Result()
    vf.validate_feedback(archive_result, feedback, True, change_dir)

    waiver = (feedback / "waiver.md").is_file()
    iterations = vf.iteration_dirs(feedback)
    steps_total = steps_complete = 0
    self_verifications = 0
    evidence_done = evidence_ok = 0
    last_pair: tuple[Path, Path] | None = None

    for _, directory in iterations:
        for spec in vf.STEP_SPECS:
            path = directory / spec["file"]
            if not path.is_file():
                continue
            steps_total += 1
            if step_status(path) == "complete":
                steps_complete += 1
        build = directory / "20-build.md"
        verify = directory / "30-verify.md"
        if build.is_file():
            done, ok = build_evidence(build)
            evidence_done += done
            evidence_ok += ok
        if build.is_file() and verify.is_file():
            author = vf.parse_frontmatter(build.read_text(encoding="utf-8")).get("author", "").strip()
            verifier = vf.parse_frontmatter(verify.read_text(encoding="utf-8")).get("verifier", "").strip()
            if author and verifier and author == verifier:
                self_verifications += 1
            frame = directory / "00-frame.md"
            if frame.is_file():
                last_pair = (frame, verify)

    criteria_total = criteria_traced = 0
    if last_pair is not None:
        criteria_total, criteria_traced = traceability(*last_pair)

    tasks_open, risks_open = ledger_open_items(feedback)

    return {
        "name": feedback.parent.name if feedback.name == "feedback" else str(feedback),
        "path": str(feedback),
        "mode": "waiver" if waiver else "cycle",
        "validator_passed": not result.errors,
        "ready_to_archive": not archive_result.errors,
        "errors": len(result.errors),
        "warnings": len(result.warnings),
        "iterations": len(iterations),
        "steps_total": steps_total,
        "steps_complete": steps_complete,
        "self_verifications": self_verifications,
        "criteria_total": criteria_total,
        "criteria_traced": criteria_traced,
        "evidence_done": evidence_done,
        "evidence_reproducible": evidence_ok,
        "tasks_open": tasks_open,
        "risks_open": risks_open,
        "time_to_verify_days": time_to_verify_days(feedback),
    }


def rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 3) if denominator else None


def summarize(changes: list[dict]) -> dict:
    total = len(changes)
    waivers = sum(1 for change in changes if change["mode"] == "waiver")
    passed = sum(1 for change in changes if change["validator_passed"])
    ready = sum(1 for change in changes if change.get("ready_to_archive"))
    not_started = sum(1 for change in changes if change["mode"] in {"not-started", "bypassed"})
    self_checks = sum(change["self_verifications"] for change in changes)
    criteria_total = sum(change["criteria_total"] for change in changes)
    criteria_traced = sum(change["criteria_traced"] for change in changes)
    evidence_done = sum(change["evidence_done"] for change in changes)
    evidence_ok = sum(change["evidence_reproducible"] for change in changes)
    ttvs = [c["time_to_verify_days"] for c in changes if c["time_to_verify_days"] is not None]
    return {
        "changes": total,
        "waivers": waivers,
        "not_started": not_started,
        "ready_to_archive": ready,
        "waiver_rate": rate(waivers, total),
        "validator_pass_rate": rate(passed, total),
        "self_verifications": self_checks,
        "traceability_rate": rate(criteria_traced, criteria_total),
        "evidence_rate": rate(evidence_ok, evidence_done),
        "tasks_open": sum(change["tasks_open"] for change in changes),
        "risks_open": sum(change["risks_open"] for change in changes),
        "time_to_verify_avg": round(sum(ttvs) / len(ttvs), 2) if ttvs else None,
    }


def format_percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


def print_human(changes: list[dict], summary: dict) -> None:
    print("Per change:")
    header = (
        f"{'change':<28} {'mode':<7} {'valid':<6} {'steps':<7}"
        f" {'trace':<9} {'evidence':<11} {'self':<5} {'open':<9} {'ttv':<4}"
    )
    print(header)
    print("-" * len(header))
    for change in changes:
        steps = f"{change['steps_complete']}/{change['steps_total']}"
        trace = f"{change['criteria_traced']}/{change['criteria_total']}"
        evidence = f"{change['evidence_reproducible']}/{change['evidence_done']}"
        opened = f"{change['tasks_open']}/{change['risks_open']}"
        ttv = "n/a" if change["time_to_verify_days"] is None else str(change["time_to_verify_days"])
        print(
            f"{change['name']:<28} {change['mode']:<7} "
            f"{'pass' if change['validator_passed'] else 'fail':<6} {steps:<7}"
            f" {trace:<9} {evidence:<11} {change['self_verifications']:<5} {opened:<9} {ttv:<4}"
        )
    print()
    print("Summary:")
    print(f"  changes:                {summary['changes']}")
    print(f"  not started / bypassed: {summary.get('not_started', 0)}")
    print(f"  ready to archive:       {summary.get('ready_to_archive', 0)}")
    print(f"  waiver rate:            {format_percent(summary['waiver_rate'])} ({summary['waivers']})")
    print(f"  validator pass rate:    {format_percent(summary['validator_pass_rate'])}")
    print(f"  criteria traceability:  {format_percent(summary['traceability_rate'])}")
    print(f"  evidence reproducib.:   {format_percent(summary['evidence_rate'])}")
    print(f"  self-verifications:     {summary['self_verifications']} (target 0)")
    print(f"  open tasks / risks:     {summary['tasks_open']} / {summary['risks_open']}")
    ttv = summary["time_to_verify_avg"]
    print(f"  time to verify (avg d): {'n/a' if ttv is None else ttv}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Report feedback-loop metrics")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--change", help="имя изменения в openspec/changes")
    target.add_argument("--all", action="store_true", help="все активные изменения")
    target.add_argument("--path", help="путь к каталогу feedback")
    parser.add_argument("--root", default=".", help="корень проекта")
    parser.add_argument("--include-archive", action="store_true", help="с --all также архивные изменения")
    parser.add_argument("--json", action="store_true", help="вывести отчёт в JSON")
    args = parser.parse_args()

    targets = discover_feedback(args)
    if not targets:
        print("No feedback found.")
        return 0

    changes = [analyze(feedback) for feedback in targets]
    summary = summarize(changes)

    if args.json:
        print(json.dumps({"changes": changes, "summary": summary}, ensure_ascii=False, indent=2))
    else:
        print_human(changes, summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
