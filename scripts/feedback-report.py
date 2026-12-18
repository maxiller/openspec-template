#!/usr/bin/env python3
"""Report feedback-loop metrics for OpenSpec changes.

Reuses the checks from ``verify-feedback.py`` and turns them into product
metrics (report card): completeness, traceability, evidence reproducibility,
self-verification, waiver rate and time-to-verify.

Usage:
    python3 scripts/feedback-report.py --all [--root .] [--include-archive]
    python3 scripts/feedback-report.py --path openspec/changes/<change>/feedback
    python3 scripts/feedback-report.py --all --json

Exit code 0 unless the report itself cannot run. Metric findings are data,
not failures; use ``verify-feedback.py`` for pass/fail gating.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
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


def time_to_verify_days(feedback: Path) -> int | None:
    path = feedback / "ledger.md"
    if not path.is_file():
        return None
    sections = vf.parse_sections(path.read_text(encoding="utf-8"))
    parsed = vf.parse_table(sections.get("Step log", []))
    if parsed is None:
        return None
    header, rows = parsed
    if not {"Step", "Status", "Date"} <= set(header):
        return None
    step_i = header.index("Step")
    status_i = header.index("Status")
    date_i = header.index("Date")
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


def stage_completeness(change_dir: Path | None, directory: Path) -> bool | None:
    """The validator's stage-table verdict for one change (D-011)."""
    declared = vf.change_verify_stages(change_dir)
    if not declared:
        return None
    verify = directory / "30-verify.md"
    lines: list[str] = []
    if verify.is_file():
        lines = (
            vf.parse_sections(verify.read_text(encoding="utf-8")).get(
                vf.STAGES_SECTION, []
            )
            or []
        )
    return vf.validate_stage_table(vf.Result(), verify, lines, True, declared)


def _git(cwd: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    return completed.stdout if completed.returncode == 0 else None


def artifact_lines(feedback: Path, change_dir: Path | None) -> int:
    """Lines of feedback/** plus proposal, design, tasks and specs/** (D-015)."""
    files = [path for path in feedback.rglob("*.md")] if feedback.is_dir() else []
    if change_dir is not None:
        files += [change_dir / name for name in ("proposal.md", "design.md", "tasks.md")]
        if (change_dir / "specs").is_dir():
            files += list((change_dir / "specs").rglob("*.md"))
    return sum(
        len(path.read_text(encoding="utf-8").splitlines()) for path in files if path.is_file()
    )


def code_lines(feedback: Path, change_dir: Path | None) -> int | None:
    """Added + deleted lines of the cited commits outside the change directory.

    None when no commit is cited or git cannot resolve any of them.
    """
    shas = vf.cited_commits(feedback) if feedback.is_dir() else []
    if not shas or change_dir is None:
        return None
    top = _git(change_dir, "rev-parse", "--show-toplevel")
    if top is None:
        return None
    name = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", change_dir.name)
    own = (f"openspec/changes/{name}/", f"openspec/changes/archive/{change_dir.name}/")
    total = 0
    resolved = False
    for sha in shas:
        out = _git(Path(top.strip()), "show", "--numstat", "--format=", sha)
        if out is None:
            continue
        resolved = True
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) != 3 or not parts[0].isdigit() or not parts[1].isdigit():
                continue
            if parts[2].startswith(own):
                continue
            total += int(parts[0]) + int(parts[1])
    return total if resolved else None


def verify_passes(feedback: Path) -> int | None:
    """Highest ``pass:`` over the iterations' completed verify artifacts."""
    passes: list[int] = []
    for _, directory in vf.iteration_dirs(feedback) if feedback.is_dir() else []:
        verify = directory / "30-verify.md"
        if not verify.is_file():
            continue
        frontmatter = vf.parse_frontmatter(verify.read_text(encoding="utf-8"))
        if frontmatter.get("status", "").strip().lower() != "complete":
            continue
        value = vf.verify_pass(frontmatter)
        if value is not None:
            passes.append(value)
    return max(passes) if passes else None


def cost_metrics(feedback: Path, change_dir: Path | None) -> dict:
    artifacts = artifact_lines(feedback, change_dir)
    code = code_lines(feedback, change_dir)
    return {
        "artifact_lines": artifacts,
        "code_lines": code,
        "artifact_code_ratio": round(artifacts / code, 1) if code else None,
        "verify_passes": verify_passes(feedback),
    }


def analyze(feedback: Path) -> dict:
    data = _analyze(feedback)
    change_dir = feedback.parent if feedback.name == "feedback" else None
    data.update(cost_metrics(feedback, change_dir))
    return data


def _analyze(feedback: Path) -> dict:
    change_dir = feedback.parent if feedback.name == "feedback" else None
    if not feedback.is_dir():
        # No feedback/: the mode and the counts are the validator's lenient
        # rule, run here instead of restated as constants (D-018).
        result = vf.Result()
        vf.validate_feedback(result, feedback, False, change_dir, lenient=True)
        return {
            "name": feedback.parent.name if feedback.name == "feedback" else str(feedback),
            "path": str(feedback),
            "mode": vf.missing_feedback_mode(change_dir),
            "validator_passed": not result.errors,
            "ready_to_archive": False,
            "errors": len(result.errors),
            "warnings": len(result.warnings),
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
            "verify_fresh": vf.freshness_verdict(vf.Result(), feedback),
            "stages_complete": stage_completeness(change_dir, feedback),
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
        for spec in vf.change_step_specs(change_dir):
            path = directory / spec["file"]
            if not path.is_file():
                continue
            steps_total += 1
            if step_status(path) == "complete":
                steps_complete += 1
        build = directory / "20-build.md"
        verify = directory / "30-verify.md"
        if build.is_file():
            done, ok = vf.build_evidence_summary(build)
            evidence_done += done
            evidence_ok += ok
        if build.is_file() and verify.is_file():
            author = vf.parse_frontmatter(build.read_text(encoding="utf-8")).get("author", "").strip()
            verifier = vf.parse_frontmatter(verify.read_text(encoding="utf-8")).get("verifier", "").strip()
            if author and verifier and author == verifier:
                self_verifications += 1
            frame = directory / "00-frame.md"
            if not frame.is_file():
                frame = directory / "10-brief.md"
            if frame.is_file():
                last_pair = (frame, verify)

    criteria_total = criteria_traced = 0
    if last_pair is not None:
        criteria_total, criteria_traced = vf.traceability_counts(*last_pair)

    tasks_open, risks_open = vf.ledger_counts(feedback)
    latest = iterations[-1][1] if iterations else feedback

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
        "verify_fresh": vf.freshness_verdict(vf.Result(), latest),
        "stages_complete": stage_completeness(change_dir, latest),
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
    fresh_values = [change.get("verify_fresh") for change in changes]
    fresh_checked = sum(1 for value in fresh_values if value is not None)
    fresh = sum(1 for value in fresh_values if value is True)
    stage_values = [change.get("stages_complete") for change in changes]
    stages_declared = sum(1 for value in stage_values if value is not None)
    stages_complete = sum(1 for value in stage_values if value is True)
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
        "verify_freshness_rate": rate(fresh, fresh_checked),
        "verify_freshness_fresh": fresh,
        "verify_freshness_checked": fresh_checked,
        "stage_completeness_rate": rate(stages_complete, stages_declared),
        "stage_completeness_complete": stages_complete,
        "stage_completeness_declared": stages_declared,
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
    print("Freshness and stages:")
    stage_header = f"  {'change':<28} {'freshness':<12} {'stages':<10}"
    print(stage_header)
    print("  " + "-" * 28 + " " + "-" * 10 + "  " + "-" * 10)
    for change in changes:
        fresh = (
            "n/a"
            if change.get("verify_fresh") is None
            else ("fresh" if change["verify_fresh"] else "stale")
        )
        stages = (
            "n/a"
            if change.get("stages_complete") is None
            else ("complete" if change["stages_complete"] else "incomplete")
        )
        print(f"  {change['name']:<28} {fresh:<12} {stages:<10}")
    print()
    print("Cost (artifact lines / code lines of cited commits):")
    cost_header = f"  {'change':<28} {'artifacts':<10} {'code':<8} {'ratio':<7} {'passes':<6}"
    print(cost_header)
    print("  " + "-" * (len(cost_header) - 2))
    for change in changes:
        code = change.get("code_lines")
        ratio = change.get("artifact_code_ratio")
        passes = change.get("verify_passes")
        print(
            f"  {change['name']:<28} {change.get('artifact_lines', 0):<10}"
            f" {'n/a' if code is None else code:<8} {'n/a' if ratio is None else ratio:<7}"
            f" {'n/a' if passes is None else passes:<6}"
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
    print(
        "  verify freshness:       "
        f"{format_percent(summary.get('verify_freshness_rate'))}"
        f" ({summary.get('verify_freshness_fresh', 0)} of"
        f" {summary.get('verify_freshness_checked', 0)})"
    )
    print(
        "  stage completeness:     "
        f"{format_percent(summary.get('stage_completeness_rate'))}"
        f" ({summary.get('stage_completeness_complete', 0)} of"
        f" {summary.get('stage_completeness_declared', 0)})"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Report feedback-loop metrics")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--change", help="change name in openspec/changes")
    target.add_argument("--all", action="store_true", help="all active changes")
    target.add_argument("--path", help="path to the feedback directory")
    parser.add_argument("--root", default=".", help="project root")
    parser.add_argument("--include-archive", action="store_true", help="with --all, also archived changes")
    parser.add_argument("--json", action="store_true", help="output the report as JSON")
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
