#!/usr/bin/env python3
"""Validate feedback-loop artifacts for OpenSpec changes.

Usage:
    python3 scripts/verify-feedback.py --change <change> [--root .] [--final]
    python3 scripts/verify-feedback.py --all [--root .]
    python3 scripts/verify-feedback.py --path openspec/changes/<change>/feedback --final
    python3 scripts/verify-feedback.py --change <change> --gate frame|plan|build|verify|learn
    python3 scripts/verify-feedback.py --change <change> --gate apply
    python3 scripts/verify-feedback.py --change <change> --gate archive

Exit code 0 when there are no errors. Warnings do not fail the run.

``--all`` distinguishes three states of an active change:

- ``cycle``     — feedback/iter-NN exists; artifacts are validated in full.
- ``waiver``    — feedback/waiver.md exists; the trivial exception is validated.
- ``not-started`` — no feedback yet and no completed tasks.md items: a warning,
  not an error, so a freshly proposed change does not turn CI red.
- ``bypassed``  — tasks.md already has completed items but there is no feedback:
  an error, because the declared process was skipped.

``--gate apply`` is the gate before implementation starts: openspec 2.1.1 has no ``openspec apply`` command, implementation follows ``tasks.md`` and archiving is ``openspec archive <change> -y``. It
fails unless a completed
``00-frame.md``, a structurally valid ``ledger.md``, a substantive ``proposal.md``
and either a spec delta or ``skip_specs: true`` already exist — or a valid
trivial ``waiver.md`` exists, in which case the full cycle is not required.

``--gate frame|plan|build|verify|learn`` is a per-step gate: all previous steps
must be complete and the named step must be ``complete``. ``--gate archive`` is
exactly equivalent to ``--final`` so an archive can never be greener than the
final check.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import os
import re
import shutil
import tempfile
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath

# D-014: Tasks/Decisions/Risks tables are optional in step artifacts (still
# validated when present); ledger.md is their home. Build keeps its Tasks table:
# it carries the per-task evidence and commit.
STEP_SPECS = [
    {
        "id": "frame",
        "file": "00-frame.md",
        "role": "product-owner",
        "sections": [
            "Inputs Consumed",
            "Acceptance Criteria",
            "Step Gate",
        ],
    },
    {
        "id": "plan",
        "file": "10-plan.md",
        "role": "developer",
        "sections": [
            "Test Plan",
            "Step Gate",
        ],
    },
    {
        "id": "build",
        "file": "20-build.md",
        "role": "developer",
        "sections": [
            "Tasks",
            "Evidence",
            "Step Gate",
        ],
    },
    {
        "id": "verify",
        "file": "30-verify.md",
        "role": "tester",
        "sections": [
            "Verify Independence",
            "Criteria Traceability",
            "Evidence",
            "Step Gate",
        ],
    },
    {
        "id": "learn",
        "file": "40-learn.md",
        "role": "product-owner",
        # cheaper-process-bookkeeping D-005: learn is written in the archive
        # commit and is as short as the lite one; archived legacy learn files
        # without "## Acceptance" still validate (see validate_step).
        "sections": [
            "Acceptance",
            "Input for Next Cycle",
            "Step Gate",
        ],
    },
]

# Lite cycle (D-006): one brief replaces frame + plan, and learn is short.
BRIEF_SPEC = {
    "id": "brief",
    "file": "10-brief.md",
    "role": "product-owner+developer",
    "sections": [
        "Problem",
        "Acceptance Criteria",
        "Approach",
        "Test Plan",
        "Handoff to Build",
        "Step Gate",
    ],
}
LITE_LEARN_SPEC = {
    "id": "learn",
    "file": "40-learn.md",
    "role": "product-owner",
    "sections": ["Acceptance", "Input for Next Cycle", "Step Gate"],
}
LITE_STEP_SPECS = [BRIEF_SPEC, STEP_SPECS[2], STEP_SPECS[3], LITE_LEARN_SPEC]
CYCLE_MODES = ("trivial", "lite", "full")
# Paths whose change always needs the full cycle (D-004); overridable by
# ``x-sensitive-paths`` in openspec/config.yaml.
DEFAULT_SENSITIVE_PATHS = (
    "scripts/",
    ".githooks/",
    ".github/",
    ".agents/",
    "openspec/config.yaml",
    "openspec/dev-config.yaml",
    "Makefile",
)

STEP_STATUSES = {"draft", "in_progress", "complete", "blocked"}
# ``accepted``: deliberately not done; closed only with a D-/R- link (D-012).
TASK_STATUSES = {"open", "in_progress", "done", "deferred", "cancelled", "accepted"}
LINK_RE = re.compile(r"\b[DR]-\d{3,}\b")
DECISION_STATUSES = {"proposed", "accepted", "superseded"}
RISK_STATUSES = {"open", "mitigated", "accepted", "closed"}
# Metric definitions, not validation rules (D-017): the report counts the items
# still *carried* in a ledger, while the gate's open-item rule counts the items
# at risk of being *lost*. Two questions, two documented sets.
CARRIED_TASK_STATUSES = {"open", "in_progress"}
CARRIED_RISK_STATUSES = {"open", "mitigated"}
# Multi-stage verification: fixed stage ids and allowed verdicts (opt-in per
# change via ``x-verify-stages`` in .openspec.yaml).
STAGE_IDS = ("spec", "code", "security", "qa")
STAGE_VERDICTS = {"pass", "skip", "fail"}
STAGES_SECTION = "Verification stages"
STAGES_REQUIRED = {"Stage", "Role", "Verdict", "Evidence"}
ID_RE = re.compile(r"\b([TDR])-(\d{3,})\b")
# Project backlog ids (openspec/backlog.md): the home of items carried out of
# an archived change, so archived ledgers are never edited (D-010).
BL_ID_RE = re.compile(r"\b(BL-\d{3,})\b")
AC_ID_RE = re.compile(r"\b(AC-\d{1,4})\b", re.IGNORECASE)
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
# honest-trace-and-data-paths D-003: an AC declares ``scenario: none (<kind>:
# <reason>)`` or names one with ``scenario "<name>"``; its verify cell is then
# ``none (<kind>)`` or that scenario.
OPT_OUT_KINDS = ("doc", "repo", "process")
OPT_OUT_RE = re.compile(
    r"[—-]\s*scenario:\s*none\s*\((doc|repo|process):\s*\S.*\)\s*\.?\s*$", re.IGNORECASE
)
OPT_OUT_LOOSE_RE = re.compile(r"[—-]\s*scenario:\s*none\b", re.IGNORECASE)
NAMED_SCENARIO_RE = re.compile(r'scenario\s+"([^"]+)"', re.IGNORECASE)
NONE_CELL_RE = re.compile(r"none\s*\(\s*(\w+)\s*\)", re.IGNORECASE)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DECISION_ID_RE = re.compile(r"^D-\d{3,}$")
WAIVER_REASON_MIN_LENGTH = 20
# An ``updated`` later than now + this tolerance is a typo or a skewed clock,
# and it would make a stale verify look fresh (D-008).
FUTURE_TOLERANCE = timedelta(minutes=10)
BUILD_EVIDENCE_MIN_LENGTH = 8
STAGE_EVIDENCE_MIN_LENGTH = BUILD_EVIDENCE_MIN_LENGTH
# A row whose primary/descriptive cell is one of these is an explicit "none".
PLACEHOLDER_TOKENS = {"", "—", "–", "-", "none", "n/a", "na", "tbd", "null"}
# An explicit "none" marker may name what is absent ("no tasks", "No entries").
# Only a cell that *is* a marker counts: a sentence that merely starts with
# "No" ("No test for an empty name") describes a real item.
NONE_MARKER_RE = re.compile(
    r"^(?:no|none)"
    r"(?:\s+(?:task\w*|task|decision\w*|decision|risk\w*|input\w*|item\w*"
    r"|item\w*|entr\w*|task\w*|decision\w*|risk\w*|input\w*))?$"
)
# A template placeholder is a cell or frontmatter value that *is* a single
# angle-bracket token (``<change>``, ``<NN>``, ``<why …>``). Angle brackets
# inside a sentence are comparison signs or HTML in prose, not a template.
TEMPLATE_PLACEHOLDER_RE = re.compile(r"^<[^<>]{1,120}>$")
# The same token, anywhere inside a string: used for paths such as
# ``feedback/iter-<NN>/00-frame.md`` that only make sense once filled in.
PLACEHOLDER_TOKEN_RE = re.compile(r"<[^<>\s]{1,60}>")
# Which column decides whether a table row is real or an explicit "none" row.
SECTION_PRIMARY = {
    "Tasks": "Task",
    "Decisions": "Decision",
    "Risks": "Risk",
    "Inputs Consumed": "What",
    "Criteria Traceability": "Acceptance Criterion",
}
# Ordered gates a change must pass; archive === final.
STEP_GATES = ("frame", "plan", "build", "verify", "learn")

TASKS_REQUIRED = {"ID", "Task", "Owner", "Status"}
DECISIONS_REQUIRED = {"ID", "Decision", "Rationale", "Alternatives", "Status"}
RISKS_REQUIRED = {"ID", "Risk", "Likelihood", "Impact", "Mitigation", "Owner", "Status"}
INPUTS_REQUIRED = {"ID", "What", "How addressed"}
TRACE_REQUIRED = {
    "Acceptance Criterion",
    "Spec scenario",
    "Verification",
    "Result",
    "Evidence",
}
CHECKED_BOX_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\[([ xX])\]\s+")
SCENARIO_RE = re.compile(r"^#{3,6}\s+Scenario:\s*(.+?)\s*$", re.IGNORECASE)
TASKS_MD_RE = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(.+?)\s*$")
LEDGER_REQUIRED = {
    "Tasks": {"ID", "Owner", "Status"},
    "Decisions": {"ID", "Rationale", "Alternatives", "Status"},
    "Risks": {"ID", "Risk", "Likelihood", "Impact", "Mitigation", "Owner", "Status"},
}


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where: Path | str, message: str, *, code: str) -> None:
        """Record an error; ``code`` (``FB-NNN``) names the rule in SKILL.md."""
        self.errors.append(f"{where}: [{code}] {message}")

    def warning(self, where: Path | str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


def change_name_of(change_dir: Path | None) -> str | None:
    """Name of the active change directory, or None outside ``changes/``.

    Only active changes (direct children of ``openspec/changes``) are returned;
    a feedback directory given by ``--path`` and archived cycles are
    historical data and are not checked against their frontmatter.
    """
    if change_dir is None or change_dir.parent.name != "changes":
        return None
    return change_dir.name


def independence_facts(lines: list[str]) -> tuple[bool, bool]:
    """(the "did not participate" box is ticked, the description is substantive)."""
    joined = section_text(lines)
    confirmed = not re.search(r"\[[ ]\][^\n]*did not participate", joined)
    match = re.search(r"How is independence ensured[:：]\s*(.*)", joined)
    evidence = match.group(1).strip() if match else ""
    return confirmed, is_substantive(evidence, min_length=5)


def has_independence_context(verify_text: str) -> bool:
    """True when 30-verify.md documents a separate verification context.

    Reuses the strict-step logic: the independence checkbox is ticked AND the
    "How is independence ensured:" line carries a substantive description.
    """
    independence = parse_sections(verify_text).get("Verify Independence", [])
    if not independence:
        return False
    return all(independence_facts(independence))


def _yaml_lines(text: str) -> list[str]:
    """The frontmatter block, or the whole text when it has none."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return lines
    body: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        body.append(line)
    return body


def yaml_scalar(text: str, key: str) -> str | None:
    """The single-token value of ``<key>: value``, verbatim (quotes kept).

    ``key`` is a regex fragment the caller anchors itself: that is what keeps
    ``store`` at column 0 and ``skip_specs`` indentation-tolerant.
    """
    for line in _yaml_lines(text):
        match = re.match(rf"^{key}:\s*(\S+)\s*$", line)
        if match:
            return match.group(1)
    return None


def yaml_list(text: str, key: str, inline: bool = False) -> list[str]:
    """The block list under ``<key>:``; with ``inline`` also ``key: [a, b]``.

    Items lose their quotes and the list is closed by the first non-indented
    line. Only ``inline`` accepts the one-line forms.
    """
    values: list[str] = []
    collecting = False
    for line in _yaml_lines(text):
        match = re.match(rf"^{key}:\s*(.*?)\s*$", line)
        if match:
            value = match.group(1)
            if not value:
                collecting = True
                continue
            collecting = False
            if not inline:
                continue
            if value.startswith("[") and value.endswith("]"):
                values.extend(
                    item.strip().strip('"').strip("'")
                    for item in value[1:-1].split(",")
                    if item.strip()
                )
            else:
                values.append(value.strip().strip('"').strip("'"))
            continue
        if collecting:
            item = re.match(r"^\s*-\s*(.+?)\s*$", line)
            if item:
                values.append(item.group(1).strip().strip('"').strip("'"))
            elif line.strip() and not line.startswith((" ", "\t")):
                collecting = False
    return values


def parse_frontmatter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def parse_timestamp(value: str) -> datetime | None:
    """Parse an ISO 8601 date/date-time into an aware UTC datetime.

    ``YYYY-MM-DD`` means midnight UTC; a naive date-time is treated as UTC. A
    trailing ``Z`` is normalized to ``+00:00`` because ``datetime.fromisoformat``
    accepts the latter on Python 3.9. Returns ``None`` for an invalid value.
    """
    text = value.strip()
    if not text:
        return None
    if text[-1] in {"Z", "z"}:
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def utc_now() -> datetime:
    """The current UTC time; a function so tests can pin the clock."""
    return datetime.now(timezone.utc)


def validate_updated(
    result: Result,
    path: Path,
    frontmatter: dict[str, str],
    check_future: bool = False,
) -> None:
    """Report an ``updated`` value that is not ISO 8601 (missing is allowed).

    With ``check_future`` (active changes only: archives are historical) a value
    later than now + ``FUTURE_TOLERANCE`` is rejected as well.
    """
    raw = frontmatter.get("updated", "").strip()
    if not raw:
        return
    parsed = parse_timestamp(raw)
    if parsed is None:
        result.error(
            path,
            f"updated \"{raw}\" is not an ISO 8601 date/time"
            " (e.g. 2026-11-29T14:00Z)", code="FB-001"
        )
    elif check_future and parsed > utc_now() + FUTURE_TOLERANCE:
        result.error(
            path,
            f"updated \"{raw}\" is in the future (more than"
            f" {int(FUTURE_TOLERANCE.total_seconds() // 60)} min after now):"
            " use the current UTC time", code="FB-002"
        )


def parse_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            current = match.group(1)
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[`*_\[\]()]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .,:;—-")


def extract_criteria_entries(path: Path) -> list[tuple[str, str]]:
    """Return acceptance criteria as ``(AC-ID or "", text)`` pairs.

    The recommended format is ``- [ ] AC-1: <text>``. Stable IDs make
    traceability robust against paraphrasing; criteria without an ID fall back
    to normalized text matching for backward compatibility with old cycles.
    """
    sections = parse_sections(path.read_text(encoding="utf-8"))
    entries: list[tuple[str, str]] = []
    for line in sections.get("Acceptance Criteria", []):
        match = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+\[[ xX]\]\s+(.+?)\s*$", line)
        if not match:
            continue
        text = match.group(1).strip()
        ac = AC_ID_RE.search(text)
        if ac:
            ac_id = ac.group(1).upper()
            text = AC_ID_RE.sub("", text, count=1).lstrip(" :—-\t")
            entries.append((ac_id, text))
        else:
            entries.append(("", text))
    return entries


def criterion_declaration(text: str) -> tuple[str, str]:
    """("none", kind), ("named", scenario), ("malformed", "") or ("", "") for an AC text."""
    opt_out = OPT_OUT_RE.search(text)
    if opt_out:
        return "none", opt_out.group(1).lower()
    if OPT_OUT_LOOSE_RE.search(text):
        return "malformed", ""
    named = NAMED_SCENARIO_RE.search(text)
    if named:
        return "named", named.group(1)
    return "", ""


def ledger_decision_texts(feedback: Path) -> list[str]:
    """The Decision text of every accepted ``D-###`` row of the ledger (T-003).

    Only the Decision column counts, and only with status ``accepted``: an AC
    named in Alternatives, or in a superseded or proposed decision, does not
    justify a scenario opt-out.
    """
    ledger = feedback / "ledger.md"
    if not ledger.is_file():
        return []
    parsed = parse_table(parse_sections(ledger.read_text(encoding="utf-8")).get("Decisions", []))
    if parsed is None:
        return []
    header = [cell.strip().lower() for cell in parsed[0]]
    if "decision" not in header or "status" not in header:
        return []
    text_at, status_at = header.index("decision"), header.index("status")
    return [
        row[text_at] for row in non_empty_rows(parsed[1])
        if len(row) > max(text_at, status_at)
        and DECISION_ID_RE.match(row[0].strip())
        and row[status_at].strip().lower() == "accepted"
    ]


def validate_criteria_declarations(
    result: Result, frame: Path, feedback: Path, change_dir: Path | None
) -> None:
    """FB-096, FB-098, FB-099: scenario opt-outs in a frame or brief (D-003)."""
    criteria = extract_criteria_entries(frame)
    decisions = ledger_decision_texts(feedback)
    opt_outs = 0
    for ac_id, text in criteria:
        kind, _ = criterion_declaration(text)
        label = ac_id or text
        if kind == "malformed":
            result.error(
                frame,
                f"{label}: malformed opt-out; write `scenario: none (<kind>: <reason>)`"
                f" with <kind> one of {', '.join(OPT_OUT_KINDS)}", code="FB-099"
            )
        elif kind == "none":
            opt_outs += 1
            pattern = re.compile(rf"\b{re.escape(ac_id)}\b", re.IGNORECASE) if ac_id else None
            if pattern is None or not any(pattern.search(row) for row in decisions):
                result.error(
                    frame,
                    f"{label}: `scenario: none` needs a ledger D-### decision naming {label}",
                    code="FB-096",
                )
    specs = change_dir / "specs" if change_dir is not None else None
    has_delta = bool(specs and specs.is_dir() and any(specs.rglob("spec.md")))
    if has_delta and criteria and opt_outs == len(criteria):
        result.error(
            frame,
            "the change has a spec delta but every AC declares `scenario: none`:"
            " at least one AC must name a scenario", code="FB-098"
        )


def validate_trace_declarations(
    result: Result, frame: Path, verify_path: Path, trace_rows: list[dict[str, str]]
) -> None:
    """FB-097: a verify cell matches the AC's declaration (D-003, R-002)."""
    declared = {
        ac_id: criterion_declaration(text)
        for ac_id, text in extract_criteria_entries(frame) if ac_id
    }
    for row in trace_rows:
        ac = AC_ID_RE.fullmatch(row.get("Acceptance Criterion", "").strip())
        if not ac:
            continue
        ac_id = ac.group(1).upper()
        kind, value = declared.get(ac_id, ("", ""))
        cell = row.get("Spec scenario", "").strip()
        none_cell = NONE_CELL_RE.fullmatch(cell)
        problem = ""
        if kind == "none":
            if not none_cell or none_cell.group(1).lower() != value:
                problem = (
                    f"{ac_id} declares `scenario: none ({value}: ...)`: its Spec scenario"
                    f" cell must be `none ({value})`"
                )
            elif not (row.get("Verification", "").strip() and row.get("Evidence", "").strip()):
                problem = f"{ac_id} is traced as a check: Verification and Evidence are required"
        elif kind == "named" and (not cell or cell.lower().startswith("none")):
            problem = f"{ac_id} names scenario \"{value}\": trace it to that scenario, not a check"
        elif none_cell:
            problem = (
                f"{ac_id} is traced as `{cell}` but does not declare `scenario: none`"
                " in the frame/brief: missing scenario"
            )
        if problem:
            result.error(verify_path, problem, code="FB-097")


def is_placeholder(value: str) -> bool:
    """True for explicit "none" markers such as —, -, none, n/a.

    The marker must be the whole cell, optionally naming the category it
    describes ("no tasks", "No entries"). A descriptive sentence that merely
    begins with "No", or a dash-leading note such as "— see T-002", is
    real content, not a "none" row.
    """
    text = value.strip().lower()
    if text in PLACEHOLDER_TOKENS:
        return True
    return bool(NONE_MARKER_RE.match(text))


def is_unfilled_template(frontmatter: dict[str, str]) -> bool:
    """True when a step artifact still carries template placeholders.

    A freshly copied template has ``iteration: <NN>``, ``change: <change>``,
    ``author: <name>`` in its frontmatter. Such a file is a not-yet-started
    draft: the only actionable gate message is "the step is not complete", and a burst
    of placeholder errors would only hide it (the GAP-1 deadlock).
    """
    return any(
        TEMPLATE_PLACEHOLDER_RE.match(frontmatter.get(key, "").strip())
        for key in ("step", "iteration", "change", "author", "verifier", "facilitator")
    )


def unchecked_items(lines: list[str]) -> list[str]:
    """Return checkbox texts that are still open (``[ ]``)."""
    items: list[str] = []
    for line in lines:
        match = CHECKED_BOX_RE.match(line)
        if match and match.group(1) == " ":
            items.append(line.strip())
    return items


def section_text(lines: list[str]) -> str:
    return "\n".join(lines)


def parse_consumes(text: str) -> list[str]:
    """Parse the YAML list under the ``consumes:`` frontmatter key."""
    return yaml_list(text, "consumes")


def collect_scenarios(specs_dir: Path) -> set[str]:
    names: set[str] = set()
    if not specs_dir.is_dir():
        return names
    for path in specs_dir.rglob("*.md"):
        for line in path.read_text(encoding="utf-8").splitlines():
            match = SCENARIO_RE.match(line)
            if match:
                names.add(normalize(match.group(1)))
    return names


def parse_tasks_md(path: Path) -> tuple[int, int] | None:
    """Return (checked, unchecked) counts from an OpenSpec tasks.md, or None."""
    if not path.is_file():
        return None
    checked = unchecked = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        match = TASKS_MD_RE.match(line)
        if not match:
            continue
        if match.group(1).lower() == "x":
            checked += 1
        else:
            unchecked += 1
    return checked, unchecked


def change_checked_tasks(change_dir: Path | None) -> int:
    if change_dir is None:
        return 0
    parsed = parse_tasks_md(change_dir / "tasks.md")
    return parsed[0] if parsed else 0


def is_archived(path: Path) -> bool:
    return "archive" in path.parts


def backlog_ids(change_dir: Path | None) -> set[str] | None:
    """``BL-###`` ids of ``openspec/backlog.md``; None outside an active change.

    The backlog sits next to ``changes/``. An absent file means no ids.
    """
    if change_dir is None or change_name_of(change_dir) is None:
        return None
    path = change_dir.parent.parent / "backlog.md"
    if not path.is_file():
        return set()
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = table_cells(line)
        if cells:
            ids.update(BL_ID_RE.findall(cells[0]))
    return ids


def change_skip_specs(change_dir: Path | None) -> bool:
    """True when the change declares ``skip_specs: true`` in .openspec.yaml.

    Stock OpenSpec requires a spec delta (or this marker) for non-trivial
    changes; the framework honors the same marker so a docs/tooling change can
    pass ``openspec validate`` without a synthetic delta.
    """
    if change_dir is None:
        return False
    metadata = change_dir / ".openspec.yaml"
    if not metadata.is_file():
        return False
    value = yaml_scalar(
        metadata.read_text(encoding="utf-8"), r"[ \t]*skip_specs"
    )
    return value is not None and value.lower() == "true"


def change_cycle(change_dir: Path | None) -> str | None:
    """Declared ``x-cycle`` (lower-cased), or None when absent (= full, D-001)."""
    if change_dir is None:
        return None
    metadata = change_dir / ".openspec.yaml"
    if not metadata.is_file():
        return None
    value = yaml_scalar(metadata.read_text(encoding="utf-8"), r"[ \t]*x-cycle")
    return value.strip().strip('"').strip("'").lower() if value else None


def step_specs_for(mode: str | None) -> list[dict]:
    return LITE_STEP_SPECS if mode == "lite" else STEP_SPECS


def change_step_specs(change_dir: Path | None) -> list[dict]:
    """The step artifacts this change's cycle mode requires."""
    return step_specs_for(change_cycle(change_dir))


def gate_spec_index(step: str, specs: list[dict]) -> int:
    """Index of the artifact a gate checks; in lite frame/plan map to brief."""
    ids = [spec["id"] for spec in specs]
    if step in ids:
        return ids.index(step)
    if step in {"frame", "plan", "brief"} and "brief" in ids:
        return ids.index("brief")
    if step == "brief":
        raise ValueError("gate brief applies to x-cycle: lite only")
    return ids.index(step)


def sensitive_paths(openspec_dir: Path) -> tuple[str, ...]:
    """``x-sensitive-paths`` of openspec/config.yaml, or the default list."""
    for name in ("config.yaml", "config.yml"):
        config = openspec_dir / name
        if not config.is_file():
            continue
        text = config.read_text(encoding="utf-8")
        if re.search(r"^x-sensitive-paths:", text, re.MULTILINE):
            return tuple(yaml_list(text, "x-sensitive-paths", inline=True))
    return DEFAULT_SENSITIVE_PATHS


# honest-trace-and-data-paths D-006: a path with one of these suffixes, no
# suffix at all, or the executable bit is never dropped by x-sensitive-exclude.
CODE_EXTENSIONS = frozenset({
    ".py", ".sh", ".bash", ".zsh", ".fish", ".js", ".mjs", ".cjs", ".ts", ".rb",
    ".pl", ".php", ".ps1", ".go", ".rs", ".mk", ".yaml", ".yml", ".toml", ".json",
})


DEV_CONFIG = "dev-config.yaml"


def sensitive_excludes(openspec_dir: Path) -> tuple[str, ...]:
    """``x-sensitive-exclude`` globs; empty by default (D-004).

    Read from openspec/config.yaml (the user's setting) and from
    openspec/dev-config.yaml, a development-only file the release tree does not
    ship (scripts/release-exclude.txt), so this repository's own exclusions
    never reach a user project.
    """
    globs: list[str] = []
    for name in ("config.yaml", "config.yml", DEV_CONFIG):
        config = openspec_dir / name
        if config.is_file():
            text = config.read_text(encoding="utf-8")
            if re.search(r"^x-sensitive-exclude:", text, re.MULTILINE):
                globs.extend(yaml_list(text, "x-sensitive-exclude", inline=True))
    return tuple(dict.fromkeys(globs))


def segment_glob(path: str, pattern: str) -> bool:
    """D-005: per-segment fnmatch; ``*`` never crosses ``/`` and there is no ``**``."""
    parts, globs = path.split("/"), pattern.strip().strip("/").split("/")
    if "**" in pattern:
        return False
    return len(parts) == len(globs) and all(
        fnmatch.fnmatchcase(part, glob) for part, glob in zip(parts, globs)
    )


def commit_modes(repo: Path, shas: list[str]) -> dict[str, set[str]]:
    """New git modes per path in ``shas`` (``git show --raw``); empty without git."""
    if not shas:
        return {}
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), "show", "--raw", "--format=", *shas],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return {}
    modes: dict[str, set[str]] = {}
    for line in completed.stdout.splitlines():
        meta, _, names = line.partition("\t")
        fields = meta.split()
        if len(fields) >= 2 and fields[0].startswith(":") and names:
            modes.setdefault(names.split("\t")[-1], set()).add(fields[1])
    return modes


def is_code_path(repo: Path, path: str, modes: dict[str, set[str]]) -> bool:
    """D-006: code extension, no suffix, executable or symlink (git mode, else on disk).

    T-004: a symlink (mode 120000) can point at code whatever its suffix.
    """
    suffix = PurePosixPath(path).suffix.lower()
    if not suffix or suffix in CODE_EXTENSIONS:
        return True
    if path in modes:
        return bool(modes[path] & {"100755", "120000"})
    if os.path.islink(repo / path):
        return True
    return os.access(repo / path, os.X_OK)


def cited_commits(feedback: Path) -> list[str]:
    """SHAs in the Commit column of ledger.md and every 20-build.md Tasks table."""
    return cited_refs(feedback)[0]


def cited_refs(feedback: Path) -> tuple[list[str], list[str]]:
    """(SHAs, other references) in the Commit columns; others are e.g. PR links."""
    tables: list[list[str]] = []
    ledger = feedback / "ledger.md"
    if ledger.is_file():
        tables.append(parse_sections(ledger.read_text(encoding="utf-8")).get("Tasks", []))
    for _, directory in iteration_dirs(feedback) if feedback.is_dir() else []:
        build = directory / "20-build.md"
        if build.is_file():
            tables.append(parse_sections(build.read_text(encoding="utf-8")).get("Tasks", []))
    shas: list[str] = []
    others: list[str] = []
    for lines in tables:
        parsed = parse_table(lines)
        if parsed is None or "Commit" not in parsed[0]:
            continue
        index = parsed[0].index("Commit")
        for row in non_empty_rows(parsed[1]):
            for token in re.split(r"[\s,;]+", row_value(row, index)):
                token = token.strip("`()[]")
                if SHA_RE.fullmatch(token):
                    shas.append(token)
                elif token.lower() not in PLACEHOLDER_TOKENS:
                    others.append(token)
    return list(dict.fromkeys(shas)), list(dict.fromkeys(others))


def unresolved_commits(repo: Path, shas: list[str]) -> list[str]:
    """Cited SHAs that git cannot resolve to a commit here (all of them without git)."""
    missing: list[str] = []
    for sha in shas:
        try:
            completed = subprocess.run(
                ["git", "-C", str(repo), "cat-file", "-e", f"{sha}^{{commit}}"],
                capture_output=True,
                check=False,
            )
        except OSError:
            return list(shas)
        if completed.returncode != 0:
            missing.append(sha)
    return missing


def commit_paths(repo: Path, shas: list[str]) -> list[str] | None:
    """Files touched by ``shas`` (``git show --name-only``); None without git."""
    if not shas:
        return []
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), "show", "--name-only", "--format=", *shas],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def matches_sensitive(path: str, entries: tuple[str, ...]) -> str | None:
    for entry in entries:
        bare = entry.rstrip("/")
        if bare and (path == bare or path.startswith(bare + "/")):
            return entry
    return None


def minimum_cycle(change_dir: Path, feedback: Path) -> tuple[str, str]:
    """(minimum mode, the signal that sets it) from the spec delta and paths (D-005)."""
    openspec_dir = change_dir.parent.parent
    specs = change_dir / "specs"
    spec_files = sorted(specs.rglob("spec.md")) if specs.is_dir() else []
    mode, signal = "trivial", "no spec delta"
    for spec_file in spec_files:
        capability = spec_file.parent.relative_to(specs).as_posix()
        if not (openspec_dir / "specs" / capability).is_dir():
            return "full", f"new capability \"{capability}\""
        text = spec_file.read_text(encoding="utf-8")
        heading = re.search(
            r"^##\s+(MODIFIED|REMOVED|RENAMED)\s+Requirements", text, re.MULTILINE
        )
        if heading:
            return "full", f"{heading.group(1)} requirement in \"{capability}\""
        mode, signal = "lite", f"ADDED requirements only in \"{capability}\""
    repo = openspec_dir.parent
    shas = cited_commits(feedback)
    paths = commit_paths(repo, shas) or []
    entries = sensitive_paths(openspec_dir)
    excludes = sensitive_excludes(openspec_dir)
    modes = commit_modes(repo, shas) if excludes else {}
    for path in paths:
        entry = matches_sensitive(path, entries)
        if not entry:
            continue
        glob = next((g for g in excludes if segment_glob(path, g)), None)
        if glob is None:
            return "full", f"touched sensitive path \"{path}\" ({entry})"
        if is_code_path(repo, path, modes):
            return "full", (
                f"touched sensitive path \"{path}\" ({entry}; x-sensitive-exclude"
                f" \"{glob}\" ignored: code or executable)"
            )
    return mode, signal


def validate_cycle_mode(result: Result, feedback: Path, change_dir: Path | None) -> None:
    """Refuse a declared ``x-cycle`` lower than the computed minimum (AC-1, AC-2).

    Absent = full, which is never too low, so archives and undeclared changes
    are not touched. Archived changes are historical and are not re-sized.
    """
    declared = change_cycle(change_dir)
    if declared is None or change_dir is None:
        return
    metadata = change_dir / ".openspec.yaml"
    if declared not in CYCLE_MODES:
        result.error(
            metadata,
            f"x-cycle \"{declared}\" is not one of {', '.join(CYCLE_MODES)}", code="FB-003"
        )
        return
    if declared == "trivial" and not (feedback / "waiver.md").is_file():
        result.error(
            metadata,
            "x-cycle: trivial is the waiver path: create feedback/waiver.md", code="FB-004"
        )
    if is_archived(change_dir) or change_name_of(change_dir) is None:
        return
    if declared == "full":
        return
    if declared == "lite":
        shas, others = cited_refs(feedback)
        unresolved = unresolved_commits(change_dir.parent.parent.parent, shas) + others
        if unresolved:
            result.error(
                metadata,
                "x-cycle: lite cannot check sensitive paths: unresolved commit reference"
                f" {', '.join(unresolved)}; cite a SHA resolvable in this clone"
                " (unshallow it) or declare x-cycle: full", code="FB-091"
            )
    minimum, signal = minimum_cycle(change_dir, feedback)
    if CYCLE_MODES.index(declared) < CYCLE_MODES.index(minimum):
        result.error(
            metadata,
            f"x-cycle: {declared} is below the minimum for this change: {signal}"
            f" requires x-cycle: {minimum}", code="FB-005"
        )


def change_verify_stages(change_dir: Path | None) -> tuple[str, ...]:
    """Declared verification stages from ``.openspec.yaml`` (may be empty).

    The canonical key is ``x-verify-stages``: stock ``openspec validate`` warns
    about unrecognized keys and recommends the ``x-`` prefix for tool metadata.
    The bare ``verify_stages`` alias is accepted for readability.
    """
    if change_dir is None:
        return ()
    metadata = change_dir / ".openspec.yaml"
    if not metadata.is_file():
        return ()
    stages = yaml_list(
        metadata.read_text(encoding="utf-8"),
        r"[ \t]*(?:x-)?verify[-_]stages",
        inline=True,
    )
    return tuple(dict.fromkeys(stages))


def validate_stage_config(
    result: Result, change_dir: Path | None, stages: tuple[str, ...]
) -> None:
    """Reject declared stage ids outside the fixed vocabulary."""
    if change_dir is None:
        return
    for stage in stages:
        if stage.lower() not in STAGE_IDS:
            result.error(
                change_dir / ".openspec.yaml",
                f"unknown stage \"{stage}\" (allowed: {', '.join(STAGE_IDS)})", code="FB-006"
            )


FINGERPRINTED = ("00-frame.md", "10-plan.md", "10-brief.md", "20-build.md")
FINGERPRINT_RE = re.compile(r"^[0-9a-f]{16}$")
TREE_ID_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
UPDATED_LINE_RE = re.compile(r"^updated:.*(?:\n|$)", re.MULTILINE)
# D-006: paths outside the verified code state; feedback-only edits never stale.
TREE_EXCLUDED = (
    ":(glob)openspec/changes/*/feedback/**",
    "openspec/changes/archive",
    "openspec/specs",
    "openspec/backlog.md",
)


def verified_fingerprint(directory: Path) -> str:
    """16-hex SHA-256 of the verified step artifacts (D-003, design §2).

    For each present file in a fixed order: ``name\\0content\\0`` with CRLF
    normalised and the frontmatter ``updated:`` line removed, so only a real
    content change moves the value.
    """
    digest = hashlib.sha256()
    for name in FINGERPRINTED:
        path = directory / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if text.startswith("---\n"):
            end = text.find("\n---", 4)
            if end != -1:
                head = UPDATED_LINE_RE.sub("", text[: end + 1])
                text = head + text[end + 1 :]
        digest.update(name.encode() + b"\0" + text.encode("utf-8") + b"\0")
    return digest.hexdigest()[:16]


def verified_tree(start: Path) -> str | None:
    """Git tree id of the working tree minus feedback/archive/specs/backlog (D-006).

    A temporary index takes every tracked and untracked file (``.gitignore``
    honoured), so a dirty tree is fingerprinted as it is. None outside a git
    work tree.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE")}

    def git(*args: str, cwd: Path, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, check=False,
            env={**env, **(extra or {})},
        )

    try:
        top = git("rev-parse", "--show-toplevel", cwd=start)
    except OSError:
        return None
    if top.returncode != 0:
        return None
    root = Path(top.stdout.strip())
    index_path = git("rev-parse", "--git-path", "index", cwd=root).stdout.strip()
    with tempfile.TemporaryDirectory() as scratch:
        temp_index = Path(scratch) / "index"
        real_index = root / index_path if index_path else None
        if real_index is not None and real_index.is_file():
            # Seeding with the real index reuses its stat cache; add -A then
            # makes the content match the working tree exactly. copy2 keeps the
            # index mtime, which git's racy-entry check relies on: a fresh mtime
            # would let a same-size edit in the same second pass as unchanged.
            shutil.copy2(real_index, temp_index)
        extra = {"GIT_INDEX_FILE": str(temp_index)}
        steps = (
            ("add", "-A", "--", "."),
            ("rm", "--cached", "-r", "-q", "--ignore-unmatch", "--", *TREE_EXCLUDED),
            ("write-tree",),
        )
        completed = None
        for step in steps:
            completed = git(*step, cwd=root, extra=extra)
            if completed.returncode != 0:
                return None
    tree = completed.stdout.strip() if completed else ""
    return tree if TREE_ID_RE.match(tree) else None


def malformed_stamp(result: Result, verify: Path, key: str, value: str, kind: str) -> None:
    result.error(
        verify,
        f"{key} \"{value}\" is not {kind} — re-run verify-feedback.py --stamp-verify",
        code="FB-092",
    )


def unstamped(result: Result, verify: Path, reason: str) -> None:
    result.error(
        verify,
        f"{reason}: run verify-feedback.py --change <change> --stamp-verify in"
        " the git work tree (x-cycle changes cannot fall back to timestamps)",
        code="FB-094",
    )


def fingerprint_verdict(
    result: Result, directory: Path, verify_fm: dict[str, str], check_tree: bool
) -> bool:
    """Freshness of a stamped verify: recompute the stamp, ignore ``updated``."""
    verify = directory / "30-verify.md"
    stamp = verify_fm.get("verified-against", "").strip().strip('"').strip("'")
    fresh = True
    if not FINGERPRINT_RE.match(stamp):
        malformed_stamp(result, verify, "verified-against", stamp, "a 16-hex fingerprint")
        return False
    actual = verified_fingerprint(directory)
    if actual != stamp:
        result.error(
            verify,
            f"verify is stale: the verified artifacts changed (verified-against"
            f" {stamp}, now {actual}) — re-run verify, then --stamp-verify", code="FB-093"
        )
        fresh = False
    if not check_tree:
        return fresh
    raw_tree = verify_fm.get("verified-tree", "").strip().strip('"').strip("'")
    if not raw_tree:
        unstamped(result, verify, "verified-tree is missing: the verified code state is not stamped")
        return False
    if not TREE_ID_RE.match(raw_tree):
        malformed_stamp(result, verify, "verified-tree", raw_tree, "a git tree id")
        return False
    tree = verified_tree(directory)
    if tree is None:
        unstamped(result, verify, "verified-tree cannot be recomputed outside a git work tree")
        return False
    if tree != raw_tree:
        result.error(
            verify,
            f"verify is stale: the code changed after the stamp (verified-tree"
            f" {raw_tree}, now {tree}) — re-run verify, then --stamp-verify", code="FB-095"
        )
        fresh = False
    return fresh


def freshness_verdict(
    result: Result, directory: Path, change_dir: Path | None = None
) -> bool | None:
    """True = the completed verify is at or after every step it verified.

    False = stale; None = no completed verify or no usable ``updated``. The
    messages are recorded in ``result`` exactly as the gate reports them, so
    one rule serves the gate and the metrics report. A ``verified-against``
    stamp decides alone (D-001); ``verified-tree`` is checked only for an
    active change (``change_dir``), because archives moved with their code.
    """

    def frontmatter(name: str) -> dict[str, str]:
        path = directory / name
        if not path.is_file():
            return {}
        return parse_frontmatter(path.read_text(encoding="utf-8"))

    verify = directory / "30-verify.md"
    verify_fm = frontmatter("30-verify.md")
    if verify_fm.get("status", "").strip().lower() != "complete":
        return None
    if "verified-against" in verify_fm:
        active = change_dir is not None and not is_archived(change_dir)
        return fingerprint_verdict(result, directory, verify_fm, check_tree=active)
    if change_dir is not None and not is_archived(change_dir):
        # D-004: a change that declares x-cycle is new work and must be stamped.
        if change_cycle(change_dir) is not None:
            unstamped(result, verify, "the completed verify has no verified-against")
            return False
        result.warning(
            verify,
            "the completed verify has no verified-against: freshness falls back"
            " to updated timestamps (run --stamp-verify)",
        )
    raw_verify = verify_fm.get("updated", "").strip()
    verify_at = parse_timestamp(raw_verify)
    if verify_at is None:
        result.warning(
            verify,
            "the completed verify has no updated: freshness against earlier"
            " steps has not been checked",
        )
        return None
    stale = False
    reconfirmed_at = reconfirmation_time(directory, verify_fm)
    for name in ("00-frame.md", "10-plan.md", "10-brief.md", "20-build.md"):
        earlier = frontmatter(name)
        if earlier.get("status", "").strip().lower() != "complete":
            continue
        raw = earlier.get("updated", "").strip()
        if not raw:
            result.warning(
                directory / name,
                f"step {name} has no updated — freshness against verify"
                " is not checked",
            )
            continue
        earlier_at = parse_timestamp(raw)
        if earlier_at is None:
            # The format error is reported by validate_step already.
            continue
        if earlier_at > verify_at:
            # D-009: a frame/plan/brief edit after verify is covered by a scoped
            # re-confirmation of every AC; build never is (AC-6).
            if (
                name != "20-build.md"
                and reconfirmed_at is not None
                and earlier_at <= reconfirmed_at
            ):
                continue
            result.error(
                verify,
                f"verify is stale: {name} updated later ({raw} > {raw_verify})"
                " — re-run verify", code="FB-007"
            )
            stale = True
    return not stale


def set_frontmatter(text: str, values: dict[str, str]) -> str:
    """Set ``key: value`` lines in the leading frontmatter, appending absent keys."""
    if not text.startswith("---\n"):
        raise ValueError("no frontmatter")
    end = text.find("\n---", 4)
    if end == -1:
        raise ValueError("unterminated frontmatter")
    head, body = text[4 : end + 1], text[end + 1 :]
    for key, value in values.items():
        pattern = re.compile(rf"^{re.escape(key)}:.*$", re.MULTILINE)
        if pattern.search(head):
            head = pattern.sub(lambda _m: f"{key}: {value}", head, count=1)
        else:
            head += f"{key}: {value}\n"
    return "---\n" + head + body


def stamp_verify(change_dir: Path) -> int:
    """``--stamp-verify``: write the fingerprints into the latest 30-verify.md."""
    iterations = iteration_dirs(change_dir / "feedback")
    if not iterations:
        print(f"error: {change_dir / 'feedback'}: no iteration to stamp", file=sys.stderr)
        return 1
    _, latest = iterations[-1]
    verify = latest / "30-verify.md"
    if not verify.is_file():
        print(f"error: {verify}: create the verify artifact before stamping it", file=sys.stderr)
        return 1
    values = {
        "verified-against": verified_fingerprint(latest),
        "updated": utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    tree = verified_tree(change_dir)
    if tree is not None:
        values["verified-tree"] = tree
    text = verify.read_text(encoding="utf-8")
    try:
        text = set_frontmatter(text, values)
    except ValueError as error:
        print(f"error: {verify}: {error}", file=sys.stderr)
        return 1
    verify.write_text(text, encoding="utf-8")
    for key, value in values.items():
        print(f"{verify}: {key}: {value}")
    if tree is None:
        print(
            f"error: {verify}: not a git work tree — verified-tree was not written"
            " and the verify gate will fail (FB-094)", file=sys.stderr,
        )
        return 1
    return 0


STAMP_KEYS = ("verified-against", "verified-tree")


def append_table_row(text: str, heading: str, row: str) -> str:
    """Append ``row`` after the last table line of the ``## heading`` section."""
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line.strip() == f"## {heading}"), None)
    if start is None:
        raise ValueError(f"no \"## {heading}\" section")
    last = None
    for index in range(start + 1, len(lines)):
        if lines[index].startswith("## "):
            break
        if lines[index].lstrip().startswith("|"):
            last = index
    if last is None:
        raise ValueError(f"\"## {heading}\" has no table")
    lines.insert(last + 1, row)
    return "\n".join(lines)


def reopen_verify(change_dir: Path, reason: str) -> int:
    """``--reopen-verify``: reopen a complete verify for defect fixes (D-007).

    Sets ``status: in_progress``, drops the stamp, and records the reason as an
    accepted ledger decision plus a step-log row; nothing is written on refusal.
    """
    reason = " ".join(reason.split()).replace("|", "/")
    iterations = iteration_dirs(change_dir / "feedback") if (change_dir / "feedback").is_dir() else []
    if not iterations:
        print(f"error: {change_dir / 'feedback'}: no iteration to reopen", file=sys.stderr)
        return 1
    number, latest = iterations[-1]
    verify = latest / "30-verify.md"
    ledger = change_dir / "feedback" / "ledger.md"
    if not verify.is_file():
        print(f"error: {verify}: no verify artifact to reopen", file=sys.stderr)
        return 1
    text = verify.read_text(encoding="utf-8")
    status = parse_frontmatter(text).get("status", "").strip().lower()
    if status != "complete":
        print(
            f"error: {verify}: status is \"{status}\"; only a complete verify can be"
            " reopened", file=sys.stderr,
        )
        return 1
    if not ledger.is_file():
        print(f"error: {ledger}: no ledger to record the reopening", file=sys.stderr)
        return 1
    now = utc_now()
    try:
        text = set_frontmatter(
            text, {"status": "in_progress", "updated": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
        )
        end = text.find("\n---", 4)
        head = "\n".join(
            line for line in text[4:end].split("\n")
            if line.split(":", 1)[0].strip() not in STAMP_KEYS
        )
        text = "---\n" + head + text[end:]
        ledger_text = ledger.read_text(encoding="utf-8")
        used = [int(n) for n in re.findall(r"\bD-(\d{3,})\b", ledger_text)]
        decision = f"D-{(max(used) + 1 if used else 1):03d}"
        date = now.strftime("%Y-%m-%d")
        ledger_text = append_table_row(
            ledger_text, "Decisions",
            f"| {decision} | {number} | Reopen verify: {reason} | Defect fixes after a"
            f" stamped verify | Hand edit of 30-verify.md | accepted | verify | {date} | |",
        )
        ledger_text = append_table_row(
            ledger_text, "Step log",
            f"| {number} | verify | `{latest.name}/30-verify.md` | orchestrator |"
            f" in_progress | {date} | reopened: {decision} |",
        )
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    verify.write_text(text, encoding="utf-8")
    ledger.write_text(ledger_text, encoding="utf-8")
    print(f"{verify}: status: in_progress, stamp dropped")
    print(f"{ledger}: {decision} accepted — Reopen verify: {reason}")
    return 0


def reconfirmation_time(directory: Path, verify_fm: dict[str, str]) -> datetime | None:
    """``reconfirmed:`` of 30-verify.md when its re-confirmation is complete.

    Complete = the timestamp parses and ``## Re-confirmation`` names every AC of
    the frame (or brief). Otherwise None: the plain freshness rule applies.
    """
    raw = verify_fm.get("reconfirmed", "").strip()
    at = parse_timestamp(raw) if raw else None
    if at is None:
        return None
    sections = parse_sections((directory / "30-verify.md").read_text(encoding="utf-8"))
    named = {ac.upper() for ac in AC_ID_RE.findall(section_text(sections.get("Re-confirmation", [])))}
    criteria: set[str] = set()
    for name in ("00-frame.md", "10-brief.md"):
        if (directory / name).is_file():
            criteria.update(ac for ac, _ in extract_criteria_entries(directory / name) if ac)
    if not criteria or not criteria <= named:
        return None
    return at


def verify_pass(frontmatter: dict[str, str]) -> int | None:
    """``pass:`` of 30-verify.md (absent = 1); None for an invalid value."""
    raw = frontmatter.get("pass", "").strip()
    if not raw:
        return 1
    return int(raw) if raw.isdigit() and int(raw) >= 1 else None


MAX_VERIFY_PASSES = 2


def validate_verify_passes(
    result: Result,
    directory: Path,
    ledger_statuses: dict[str, str],
    final: bool,
) -> None:
    """D-007: a third verify pass needs a residue of accepted or carried IDs."""
    verify = directory / "30-verify.md"
    if not verify.is_file():
        return
    text = verify.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    if not (final or frontmatter.get("status", "").strip().lower() == "complete"):
        return
    passes = verify_pass(frontmatter)
    if passes is None:
        result.error(verify, f"pass \"{frontmatter.get('pass')}\" must be a positive integer", code="FB-008")
        return
    if passes <= MAX_VERIFY_PASSES:
        return
    residue = section_text(parse_sections(text).get("Residue", []))
    ids = sorted({f"{kind}-{number}" for kind, number in ID_RE.findall(residue)})
    if not ids:
        result.error(
            verify,
            f"verify pass {passes} exceeds the limit of {MAX_VERIFY_PASSES}: add a"
            " \"## Residue\" section listing the remaining items as accepted risks"
            " or carried to the next iteration", code="FB-009"
        )
        return
    learn = directory / "40-learn.md"
    learn_text = learn.read_text(encoding="utf-8") if learn.is_file() else ""
    for item in ids:
        if ledger_statuses.get(item) == "accepted" or item in learn_text:
            continue
        result.error(
            verify,
            f"verify pass {passes} exceeds the limit of {MAX_VERIFY_PASSES}: residue"
            f" {item} is neither accepted in ledger.md nor carried in 40-learn.md", code="FB-010"
        )


def validate_freshness(
    result: Result, directory: Path, change_dir: Path | None
) -> None:
    """Reject a completed verify that is older than the artifacts it verifies.

    Only active changes are checked: archived cycles and the reference example
    (``--path``) are historical data. A missing ``updated`` is a warning, so
    cycles created before this field existed stay valid.
    """
    if change_dir is None or is_archived(change_dir):
        return
    freshness_verdict(result, directory, change_dir)


def validate_coverage(
    result: Result,
    frame_path: Path,
    verify_path: Path,
    criteria: list[tuple[str, str]],
    trace_rows: list[dict[str, str]],
) -> None:
    if not criteria:
        result.error(frame_path, "frame has no acceptance criteria", code="FB-011")
        return

    # Collect trace references. A cell may be a stable ``AC-n`` id (preferred) or
    # the criterion text (legacy fallback); support both.
    trace_ids: set[str] = set()
    trace_texts: set[str] = set()
    for row in trace_rows:
        value = row.get("Acceptance Criterion", "")
        ac = AC_ID_RE.fullmatch(value.strip())
        if ac:
            trace_ids.add(ac.group(1).upper())
        else:
            normalized = normalize(value)
            if normalized:
                trace_texts.add(normalized)

    frame_ids = {ac_id for ac_id, _ in criteria if ac_id}
    frame_texts = {normalize(text) for _, text in criteria if text}

    for ac_id, text in criteria:
        by_id = bool(ac_id) and ac_id in trace_ids
        by_text = bool(text) and normalize(text) in trace_texts
        if not (by_id or by_text):
            label = f"{ac_id} ({text})" if ac_id else text
            result.error(
                verify_path,
                f"criterion is not traced in verify: \"{label}\"", code="FB-012"
            )

    for row in trace_rows:
        value = row.get("Acceptance Criterion", "")
        ac = AC_ID_RE.fullmatch(value.strip())
        if ac:
            if ac.group(1).upper() not in frame_ids:
                result.warning(verify_path, f"criterion outside frame in traceability: \"{value}\"")
        else:
            normalized = normalize(value)
            if normalized and normalized not in frame_texts:
                result.warning(verify_path, f"criterion outside frame in traceability: \"{value}\"")


def _escaped_at(text: str, index: int) -> bool:
    """True when ``text[index]`` is escaped by an odd run of backslashes."""
    count = 0
    cursor = index - 1
    while cursor >= 0 and text[cursor] == "\\":
        count += 1
        cursor -= 1
    return count % 2 == 1


def _split_cells(text: str) -> list[str]:
    """Split a table row on pipes that are real delimiters.

    A pipe inside a backtick code span is content, and ``\\|`` is an escaped
    literal pipe. A code span is delimited by a run of N backticks and closed by
    the next run of exactly N backticks, as in Markdown.
    """
    cells: list[str] = []
    current: list[str] = []
    code_delimiter = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "|":
            current.append("|")
            index += 2
            continue
        if char == "`":
            run = 1
            while index + run < len(text) and text[index + run] == "`":
                run += 1
            if code_delimiter == 0:
                code_delimiter = run
            elif code_delimiter == run:
                code_delimiter = 0
            current.append("`" * run)
            index += run
            continue
        if char == "|" and code_delimiter == 0:
            cells.append("".join(current))
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    cells.append("".join(current))
    return cells


def table_cells(line: str) -> list[str]:
    stripped = line.strip()
    cells = _split_cells(stripped)
    # A leading delimiter produces an empty first cell; a trailing unescaped
    # delimiter produces an empty last cell. Remove only those structural cells,
    # never a real empty column of a row written without a closing pipe.
    if stripped.startswith("|") and cells and cells[0] == "":
        cells = cells[1:]
    if (
        stripped.endswith("|")
        and not _escaped_at(stripped, len(stripped) - 1)
        and cells
        and cells[-1] == ""
    ):
        cells = cells[:-1]
    return [cell.strip() for cell in cells]


def is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def parse_table(
    lines: list[str],
    result: Result | None = None,
    where: Path | None = None,
    section: str | None = None,
) -> tuple[list[str], list[list[str]]] | None:
    """Parse the first markdown table in ``lines``.

    With ``result``, a row whose cell count differs from the header is reported:
    one malformed cell silently shifts every later column, so the validator must
    not read a value from the wrong place. Callers that only inspect the table
    (the metrics report) omit ``result`` and keep the old behavior.
    """
    raw = [line for line in lines if line.strip().startswith("|")]
    if len(raw) < 2:
        return None
    header = table_cells(raw[0])
    rows: list[list[str]] = []
    for line in raw[1:]:
        cells = table_cells(line)
        if is_separator(cells):
            continue
        if result is not None and len(cells) != len(header):
            result.error(
                where or "",
                f"section \"{section}\": row has {len(cells)} cells, header has"
                f" {len(header)} — a pipe inside a cell must be escaped as \\| or"
                " kept inside a backtick code span", code="FB-013"
            )
        rows.append(cells)
    return header, rows


def non_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    return [row for row in rows if any(cell.strip() for cell in row)]


def row_value(row: list[str], index: int | None) -> str:
    if index is None or index >= len(row):
        return ""
    return row[index].strip()


def parse_section_table(
    result: Result,
    where: Path,
    section: str,
    lines: list[str],
    required: set[str],
) -> tuple[list[str], list[list[str]]] | None:
    """Parse the section's first table and report a missing table or columns."""
    parsed = parse_table(lines, result, where, section)
    if parsed is None:
        result.error(where, f"section \"{section}\": table not found", code="FB-014")
        return None
    header, rows = parsed
    missing = required - set(header)
    if missing:
        result.error(
            where,
            f"section \"{section}\": no columns {', '.join(sorted(missing))}", code="FB-015"
        )
    return header, rows


def require_cells(
    result: Result,
    where: Path,
    section: str,
    locator: str,
    values: dict[str, str],
) -> None:
    """Report every empty required cell, naming where the row is.

    ``values`` is built by the caller, so the messages keep its order.
    """
    for name, value in values.items():
        if not value:
            result.error(
                where,
                f"section \"{section}\", {locator}: empty field \"{name}\"", code="FB-016"
            )


def validate_table(
    result: Result,
    where: Path,
    section: str,
    lines: list[str],
    required: set[str],
    strict: bool,
    require_rows: bool = True,
    primary: str | None = None,
    ignore_placeholder_rows: bool = False,
    informational: set[str] | None = None,
) -> list[dict[str, str]]:
    parsed = parse_section_table(result, where, section, lines, required)
    if parsed is None:
        return []
    header, rows = parsed
    index = {
        name: header.index(name)
        for name in required | (informational or set())
        if name in header
    }
    primary_index = header.index(primary) if primary and primary in header else None
    id_index = header.index("ID") if "ID" in header else None
    data_rows = non_empty_rows(rows)

    # Split real rows from explicit "none" rows (e.g. "— | No tasks | —").
    # The service columns (Iteration, Status, …) must not prevent an explicit
    # "none" row from being recognized, so only the descriptive column decides.
    # A placeholder row that still carries an ID is a half-filled template row:
    # an error in strict mode, a warning while the artifact is a draft.
    substantive: list[list[str]] = []
    saw_placeholder = False
    for number, row in enumerate(data_rows, start=1):
        if primary_index is not None and is_placeholder(row_value(row, primary_index)):
            saw_placeholder = True
            if ignore_placeholder_rows:
                # Waiver mode: an unfilled template row is expected in a
                # trivial change and must not turn into a warning wall.
                continue
            if id_index is not None and ID_RE.search(row_value(row, id_index)):
                message = (
                    f"section \"{section}\", line {number}: ID without description — "
                    "fill the column or remove the row"
                )
                if strict:
                    result.error(where, message, code="FB-017")
                else:
                    result.warning(where, message)
            continue
        substantive.append(row)

    if require_rows and strict and not substantive and not saw_placeholder:
        result.error(where, f"section \"{section}\": table is empty", code="FB-018")

    parsed_rows: list[dict[str, str]] = []
    for number, row in enumerate(substantive, start=1):
        values = {name: row_value(row, index.get(name)) for name in required}
        parsed_rows.append(values)
        if strict:
            require_cells(result, where, section, f"line {number}", values)
        # Informational columns are returned but never required: the ledger's
        # Step column decides which step is allowed to own an ID.
        for name in informational or set():
            if name in header:
                values[name] = row_value(row, index.get(name))
    return parsed_rows


def validate_status(
    result: Result,
    where: Path,
    section: str,
    rows: list[dict[str, str]],
    allowed: set[str],
) -> None:
    for number, row in enumerate(rows, start=1):
        status = row.get("Status", "").strip().lower()
        if status and status not in allowed:
            result.error(
                where,
                f"section \"{section}\", line {number}: invalid status \"{status}\"", code="FB-019"
            )


def validate_stage_table(
    result: Result,
    path: Path,
    lines: list[str],
    strict: bool,
    declared: tuple[str, ...],
) -> bool | None:
    """Validate the optional ``## Verification stages`` table.

    The section is opt-in: without ``x-verify-stages`` it is optional and its
    rows are not validated at all, so a real row (or an unfilled placeholder)
    produces neither an error nor a warning. With a declaration, every declared
    stage must be present; verdicts are ``pass``/``skip``/``fail``; ``fail`` is a
    blocker, ``pass`` needs evidence and ``skip`` needs a substantive reason.
    Undeclared extra stages are a warning.

    Returns the completeness verdict the metrics report reads (D-011): ``None``
    when nothing is declared, ``False`` when the table is missing or a declared
    stage has no verdict, ``True`` when every declared stage carries one. A
    ``fail`` verdict is therefore stage-complete and gate-failing.
    """
    if not declared:
        return None
    parsed = parse_section_table(result, path, STAGES_SECTION, lines, STAGES_REQUIRED)
    if parsed is None:
        return False
    header, rows = parsed
    index = {name: header.index(name) for name in STAGES_REQUIRED if name in header}
    stage_index = index.get("Stage")
    verdict_index = index.get("Verdict")
    evidence_index = index.get("Evidence")

    seen: list[str] = []
    seen_with_verdict: list[str] = []
    for row in non_empty_rows(rows):
        stage = row_value(row, stage_index).strip()
        if is_placeholder(stage):
            continue
        stage_id = stage.lower()
        verdict = row_value(row, verdict_index).strip().lower()
        evidence = row_value(row, evidence_index).strip()
        seen.append(stage_id)
        if verdict:
            seen_with_verdict.append(stage_id)
        if strict:
            require_cells(
                result,
                path,
                STAGES_SECTION,
                f'stage "{stage}"',
                {
                    "Role": row_value(row, index.get("Role")),
                    "Verdict": verdict,
                    "Evidence": evidence,
                },
            )
        if verdict and verdict not in STAGE_VERDICTS:
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                f"invalid verdict \"{verdict}\" (pass|skip|fail)", code="FB-020"
            )
        if verdict == "fail":
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": fail — blocker", code="FB-021"
            )
        elif verdict == "skip" and not is_substantive(
            evidence, min_length=STAGE_EVIDENCE_MIN_LENGTH
        ):
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                "justify the skip with a substantive reason", code="FB-022"
            )
        elif verdict == "pass" and not is_substantive(
            evidence, min_length=STAGE_EVIDENCE_MIN_LENGTH
        ):
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                "provide stage evidence", code="FB-023"
            )

    for stage_id in dict.fromkeys(seen):
        if seen.count(stage_id) > 1:
            result.error(
                path,
                f"section \"{STAGES_SECTION}\": duplicate stage \"{stage_id}\"", code="FB-024"
            )

    declared_ids = [stage.lower() for stage in declared]
    if declared_ids:
        for stage_id in declared_ids:
            if stage_id in seen:
                continue
            message = (
                f"section \"{STAGES_SECTION}\": no such stage \"{stage_id}\""
            )
            if strict:
                result.error(path, message, code="FB-025")
            else:
                result.warning(path, message)
        for stage_id in dict.fromkeys(seen):
            if stage_id not in declared_ids:
                result.warning(
                    path,
                    f"section \"{STAGES_SECTION}\": stage \"{stage_id}\" outside"
                    " the declared list x-verify-stages",
                )

    return all(stage_id in seen_with_verdict for stage_id in declared_ids)


def validate_step(
    result: Result,
    path: Path,
    spec: dict,
    final: bool,
    iteration: int | None,
    change_name: str | None = None,
    stages: tuple[str, ...] = (),
) -> tuple[dict[str, str], dict[str, list[dict[str, str]]]]:
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    if not frontmatter:
        result.error(path, "no YAML frontmatter", code="FB-026")
    sections = parse_sections(text)

    status = frontmatter.get("status", "").strip().lower()
    if not final and status == "draft" and is_unfilled_template(frontmatter):
        # A freshly copied step template: warn and stop. The step gate's own
        # "the step is not complete" is the actionable message; placeholder noise
        # (iteration <NN>, change <change>, sample done rows) would hide it.
        result.warning(
            path,
            "the step template was copied but not filled: fill frontmatter "
            "(iteration, change, author) and sections; the gate will check the step after "
            "status: complete",
        )
        return frontmatter, {}
    validate_updated(result, path, frontmatter, check_future=change_name is not None)
    if status not in STEP_STATUSES:
        result.error(path, f"invalid or missing status: \"{status}\"", code="FB-027")
    role = frontmatter.get("role", "").strip()
    if role != spec["role"]:
        result.error(path, f"role must be \"{spec['role']}\", specified \"{role}\"", code="FB-028")
    step_id = frontmatter.get("step", "").strip()
    if step_id != spec["id"]:
        result.error(path, f"step must be \"{spec['id']}\", specified \"{step_id}\"", code="FB-029")
    if iteration is not None:
        fm_iteration = frontmatter.get("iteration", "").strip()
        if not fm_iteration and final:
            result.error(path, "iteration not specified", code="FB-030")
        # Normalize leading zeros: the directory says iter-01, the frontmatter
        # may say "1" or "01" — both refer to iteration 1.
        normalized_iteration = fm_iteration.lstrip("0") or "0"
        if fm_iteration and normalized_iteration != str(iteration):
            result.error(
                path,
                f"iteration must be \"{iteration}\", specified \"{fm_iteration}\"", code="FB-031"
            )
    if change_name is not None:
        fm_change = frontmatter.get("change", "").strip()
        if not fm_change:
            result.error(path, f"change not specified (expected \"{change_name}\")", code="FB-032")
        elif fm_change != change_name:
            result.error(
                path,
                f"change \"{fm_change}\" does not match the directory \"{change_name}\" "
                "(a copied artifact?)", code="FB-033"
            )

    for section in spec["sections"]:
        if spec["id"] == "learn" and section == "Acceptance" and is_archived(path):
            continue
        if section not in sections:
            result.error(path, f"missing mandatory section \"{section}\"", code="FB-034")

    strict = final or status == "complete"
    rows: dict[str, list[dict[str, str]]] = {}
    # D-014: a slim artifact names the ledger IDs it changed on one line
    # instead of repeating the T/D/R tables.
    changed = [
        {"ID": f"{kind}-{number}"}
        for match in CHANGED_IDS_RE.finditer(text)
        for kind, number in ID_RE.findall(match.group(1))
    ]
    if changed:
        rows["changed"] = changed

    if spec["id"] == "verify":
        stage_lines = sections.get(STAGES_SECTION)
        if stages and stage_lines is None and strict:
            result.error(
                path,
                f"declared x-verify-stages, but no section \"{STAGES_SECTION}\"", code="FB-035"
            )
        if stage_lines is not None:
            validate_stage_table(result, path, stage_lines, strict, stages)

    if spec["id"] == "build" and strict:
        author = frontmatter.get("author", "").strip()
        if not author:
            result.error(path, "author not specified (Build author)", code="FB-036")

    if "Inputs Consumed" in sections:
        rows["inputs"] = validate_table(
            result,
            path,
            "Inputs Consumed",
            sections["Inputs Consumed"],
            INPUTS_REQUIRED,
            strict,
            require_rows=spec["id"] != "frame",
            primary=SECTION_PRIMARY["Inputs Consumed"],
        )
    if "Tasks" in sections:
        rows["tasks"] = validate_table(
            result, path, "Tasks", sections["Tasks"], TASKS_REQUIRED, strict,
            primary=SECTION_PRIMARY["Tasks"],
        )
        validate_status(result, path, "Tasks", rows["tasks"], TASK_STATUSES)
    if "Decisions" in sections:
        rows["decisions"] = validate_table(
            result, path, "Decisions", sections["Decisions"], DECISIONS_REQUIRED, strict,
            primary=SECTION_PRIMARY["Decisions"],
        )
        validate_status(result, path, "Decisions", rows["decisions"], DECISION_STATUSES)
    if "Risks" in sections:
        rows["risks"] = validate_table(
            result, path, "Risks", sections["Risks"], RISKS_REQUIRED, strict,
            primary=SECTION_PRIMARY["Risks"],
        )
        validate_status(result, path, "Risks", rows["risks"], RISK_STATUSES)

    if spec["id"] == "verify" and "Criteria Traceability" in sections:
        trace = validate_table(
            result,
            path,
            "Criteria Traceability",
            sections["Criteria Traceability"],
            TRACE_REQUIRED,
            strict,
            primary=SECTION_PRIMARY["Criteria Traceability"],
        )
        rows["trace"] = trace

    if spec["id"] == "build" and strict and "Tasks" in sections:
        # Done-row evidence/commit checks are meaningful only for a finished
        # (or final) build: a draft may still carry the template's sample
        # "done" row (GAP-1).
        parsed = parse_table(sections["Tasks"], result, path, "Tasks")
        if parsed is None:
            result.error(path, "section \"Tasks\": table not found", code="FB-037")
        else:
            header, raw_rows = parsed
            for column in ("Evidence", "Commit"):
                if column not in header:
                    result.error(path, f"section \"Tasks\": no column \"{column}\"", code="FB-038")
            if "Evidence" in header and "Commit" in header and "Status" in header:
                evidence_index = header.index("Evidence")
                commit_index = header.index("Commit")
                status_index = header.index("Status")
                for row in raw_rows:
                    if row_value(row, status_index).lower() != "done":
                        continue
                    evidence = row_value(row, evidence_index)
                    commit = row_value(row, commit_index)
                    if not is_substantive(evidence, min_length=BUILD_EVIDENCE_MIN_LENGTH):
                        result.error(
                            path,
                            "task done without substantive evidence "
                            "(need a command and result, not \"OK\")", code="FB-039"
                        )
                    if not commit:
                        result.error(
                            path,
                            "task done without commit — every done task carries a"
                            " commit; a task whose deliverable is a feedback artifact"
                            " is not a task", code="FB-040"
                        )
                    elif not is_commit_ref(commit):
                        result.error(
                            path,
                            f"commit \"{commit}\" must be a SHA or a link to a PR/commit"
                            " — every done task carries a commit, and a task whose"
                            " deliverable is a feedback artifact is not a task", code="FB-041"
                        )

    if spec["id"] == "verify":
        independent = frontmatter.get("independent", "").strip().lower()
        verifier = frontmatter.get("verifier", "").strip()
        if strict and independent != "true":
            result.error(path, "the completed verification requires independent: true", code="FB-042")
        if strict and not verifier:
            result.error(path, "verifier not specified", code="FB-043")
        independence = sections.get("Verify Independence", [])
        if strict and independence:
            confirmed, described = independence_facts(independence)
            if not confirmed:
                result.error(
                    path,
                    "independence is not confirmed: confirm the verifier did not participate in Build", code="FB-044"
                )
            if not described:
                result.error(
                    path,
                    "describe how independence is ensured (separate session, agent, or human)", code="FB-045"
                )

    if status == "complete" and "Step Gate" in sections:
        open_boxes = unchecked_items(sections["Step Gate"])
        if open_boxes:
            result.error(
                path,
                f"status: complete, but not all gate items are closed: {len(open_boxes)}", code="FB-046"
            )

    if spec["id"] in {"frame", "brief"} and final and "Acceptance Criteria" in sections:
        # D-011: an AC accepted in 40-learn.md "## Acceptance" needs no tick, so
        # the frame stays untouched after verify. Legacy ticks still count.
        accepted = learn_accepted_criteria(path.parent / "40-learn.md")
        open_criteria = [
            line
            for line in unchecked_items(sections["Acceptance Criteria"])
            if not (
                (match := AC_ID_RE.search(line)) and match.group(1).upper() in accepted
            )
        ]
        if open_criteria:
            result.error(
                path,
                f"in the final check not all acceptance criteria are marked: {len(open_criteria)}"
                " — list them as `AC-n: accepted` in 40-learn.md \"## Acceptance\"", code="FB-047"
            )

    return frontmatter, rows


ACCEPTANCE_LINE_RE = re.compile(
    r"^\s*(?:[-*+]\s+)?(?:\[[xX ]\]\s+)?(AC-\d{1,4})\s*[:—-]\s*accepted\b",
    re.IGNORECASE,
)


def learn_accepted_criteria(learn: Path) -> set[str]:
    """AC ids listed as ``AC-n: accepted`` in 40-learn.md ``## Acceptance``."""
    if not learn.is_file():
        return set()
    lines = parse_sections(learn.read_text(encoding="utf-8")).get("Acceptance", [])
    return {
        match.group(1).upper()
        for line in lines
        if (match := ACCEPTANCE_LINE_RE.match(line))
    }


# ``Changed IDs: T-001, D-002`` — the rest of the line names ledger IDs (D-014).
CHANGED_IDS_RE = re.compile(r"Changed IDs\**\s*:([^\n]*)")


def collect_ids(rows_by_step: dict[str, dict[str, list[dict[str, str]]]]) -> set[str]:
    ids: set[str] = set()
    for rows in rows_by_step.values():
        for table in ("tasks", "decisions", "risks", "changed"):
            for row in rows.get(table, []):
                for match in ID_RE.findall(row.get("ID", "")):
                    ids.add(f"{match[0]}-{match[1]}")
    return ids


def is_substantive(text: str, min_length: int = WAIVER_REASON_MIN_LENGTH) -> bool:
    """True for real content, not filler or an unfilled template.

    Only a template placeholder (a short angle-bracket token such as
    ``<change>``) marks a template. Angle brackets used as comparison signs,
    e.g. "timeout < 3 s", are ordinary prose and stay substantive.
    """
    value = text.strip()
    if len(value) < min_length:
        return False
    if TEMPLATE_PLACEHOLDER_RE.match(value):
        return False
    if value.lower() in {"todo", "tbd", "n/a", "na", "-", "—"}:
        return False
    return True


def is_commit_ref(value: str) -> bool:
    """True for a hex SHA or an explicit PR/commit reference.

    A hex-looking substring inside a sentence is not a reference: the cell must
    be a SHA or carry a recognizable PR/commit marker.
    """
    text = value.strip().strip("`")
    if SHA_RE.fullmatch(text):
        return True
    return bool(re.search(r"#[0-9]+|/pull/[0-9]+|/commit/[0-9a-fA-F]{7,40}", text))


def validate_ledger(
    result: Result, path: Path, final: bool, tolerate_placeholder_rows: bool = False
) -> tuple[set[str], dict[str, str], dict[str, str], dict[str, str]]:
    if not path.is_file():
        result.error(path, "ledger.md not found", code="FB-048")
        return set(), {}, {}, {}
    text = path.read_text(encoding="utf-8")
    sections = parse_sections(text)
    ids: set[str] = set()
    decisions: dict[str, str] = {}
    statuses: dict[str, str] = {}
    step_by_id: dict[str, str] = {}
    for section, required in LEDGER_REQUIRED.items():
        if section not in sections:
            result.error(path, f"no section \"{section}\"", code="FB-049")
            continue
        rows = validate_table(
            result,
            path,
            section,
            sections[section],
            required,
            final,
            primary=SECTION_PRIMARY.get(section),
            ignore_placeholder_rows=tolerate_placeholder_rows,
            informational={"Step"},
        )
        for number, row in enumerate(rows, start=1):
            match = ID_RE.search(row.get("ID", ""))
            if not match:
                result.error(path, f"section \"{section}\", line {number}: no valid ID", code="FB-050")
                continue
            item_id = f"{match.group(1)}-{match.group(2)}"
            if item_id in ids:
                result.error(path, f"duplicate ID {item_id}", code="FB-051")
            ids.add(item_id)
            status = row.get("Status", "").lower()
            statuses[item_id] = status
            step_by_id[item_id] = row.get("Step", "").strip().lower()
            allowed = {
                "Tasks": TASK_STATUSES,
                "Decisions": DECISION_STATUSES,
                "Risks": RISK_STATUSES,
            }[section]
            if status and status not in allowed:
                result.error(
                    path,
                    f"section \"{section}\", line {number}: invalid status \"{status}\"", code="FB-052"
                )
            if section == "Decisions":
                decisions[item_id] = status
            if section == "Tasks" and status == "accepted" and final:
                validate_accepted_link(result, path, sections[section], item_id)
    return ids, decisions, statuses, step_by_id


def validate_accepted_link(
    result: Result, path: Path, lines: list[str], item_id: str
) -> None:
    """An ``accepted`` task is closed only with a D-/R- id in its own row."""
    for line in lines:
        cells = table_cells(line) if line.strip().startswith("|") else []
        if cells and ID_RE.search(cells[0]) and item_id in cells[0]:
            if not any(LINK_RE.search(cell) for cell in cells[1:]):
                result.error(
                    path,
                    f"task {item_id} is accepted without a D-### or R-### link"
                    " in its row: name the decision or risk that accepts it", code="FB-053"
                )
            return


def validate_waiver(result: Result, path: Path, change_dir: Path | None) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    for key in ("owner", "date", "reason", "decision"):
        if not frontmatter.get(key):
            result.error(path, f"waiver: field not filled \"{key}\"", code="FB-054")
    date = frontmatter.get("date", "").strip()
    if date and not DATE_RE.match(date):
        result.error(path, "waiver: date must be in format YYYY-MM-DD", code="FB-055")
    if not is_substantive(frontmatter.get("reason", "")):
        result.error(
            path,
            "waiver: reason must be substantive (no placeholders like <...>)", code="FB-056"
        )
    decision = frontmatter.get("decision", "").strip()
    if decision and not DECISION_ID_RE.match(decision):
        result.error(path, "waiver: decision must reference a D-### decision", code="FB-057")
    if frontmatter.get("status", "").lower() != "accepted":
        result.error(path, "waiver: status must be accepted", code="FB-058")
    if frontmatter.get("behavior_change", "").strip().lower() != "false":
        result.error(path, "waiver: behavior_change: false required", code="FB-059")
    if change_dir is not None:
        specs = change_dir / "specs"
        has_delta = specs.is_dir() and any(specs.rglob("*.md"))
        if has_delta:
            result.error(path, "waiver: cannot apply with changed specs/", code="FB-060")
        elif (change_dir / ".openspec.yaml").is_file() or (change_dir / "proposal.md").is_file():
            # Real OpenSpec change: stock `openspec validate` needs a delta or the
            # `skip_specs: true` marker, so a waiver without it would fail stock.
            if not change_skip_specs(change_dir):
                result.error(
                    path,
                    "waiver: add `skip_specs: true` to .openspec.yaml, "
                    "otherwise `openspec validate` requires a spec delta", code="FB-061"
                )
    return True


def iteration_dirs(feedback: Path) -> list[tuple[int, Path]]:
    dirs: list[tuple[int, Path]] = []
    for child in feedback.iterdir():
        if not child.is_dir():
            continue
        match = re.fullmatch(r"iter-(\d{2,})", child.name)
        if match:
            dirs.append((int(match.group(1)), child))
    return sorted(dirs)


def _validate_waiver_ledger(result: Result, feedback: Path, final: bool) -> None:
    waiver_path = feedback / "waiver.md"
    frontmatter = parse_frontmatter(waiver_path.read_text(encoding="utf-8"))
    # A trivial change may legitimately keep the ledger's template rows: they
    # are noise here, not an unfinished full cycle.
    _, decisions, _, _ = validate_ledger(
        result, feedback / "ledger.md", final, tolerate_placeholder_rows=True
    )
    decision = frontmatter.get("decision", "").strip()
    if decision and DECISION_ID_RE.match(decision):
        if decision not in decisions:
            result.error(
                waiver_path,
                f"waiver: decision {decision} is not present in ledger.md", code="FB-062"
            )
        elif decisions[decision] != "accepted":
            result.error(
                waiver_path,
                f"waiver: decision {decision} must be accepted in ledger.md", code="FB-063"
            )
    if any(
        any(
            (directory / spec["file"]).is_file()
            for spec in [*STEP_SPECS, BRIEF_SPEC]
        )
        for _, directory in iteration_dirs(feedback)
    ):
        result.error(
            waiver_path,
            "waiver cannot be combined with full-cycle steps"
            " — remove waiver or step artifacts", code="FB-064"
        )


def validate_feedback(
    result: Result,
    feedback: Path,
    final: bool,
    change_dir: Path | None = None,
    lenient: bool = False,
    gate_step: str | None = None,
) -> None:
    if not feedback.is_dir():
        if lenient:
            if missing_feedback_mode(change_dir) == "bypassed":
                result.error(
                    feedback,
                    "process bypassed: in tasks.md there are closed tasks, but feedback/"
                    " not created — start from 00-frame.md", code="FB-065"
                )
            else:
                result.warning(
                    feedback,
                    "feedback-loop not started: create feedback/iter-01/00-frame.md"
                    " or feedback/waiver.md for a trivial change",
                )
            return
        result.error(
            feedback,
            "feedback directory not found; create a cycle or feedback/waiver.md", code="FB-066"
        )
        return

    validate_cycle_mode(result, feedback, change_dir)
    specs_for_change = change_step_specs(change_dir)
    first_step = specs_for_change[0]["id"]
    if validate_waiver(result, feedback / "waiver.md", change_dir):
        _validate_waiver_ledger(result, feedback, final)
        result.warning(feedback, "change marked waiver: steps not checked")
        return

    ledger_ids, _, ledger_statuses, _ = validate_ledger(
        result, feedback / "ledger.md", final
    )
    iterations = iteration_dirs(feedback)
    if not iterations:
        flat = [
            feedback / spec["file"]
            for spec in specs_for_change
            if (feedback / spec["file"]).is_file()
        ]
        if flat:
            iterations = [(1, feedback)]
        else:
            result.error(feedback, "no single iter-NN iteration", code="FB-067")
            return

    all_step_ids: set[str] = set()
    input_ids: set[str] = set()
    backlog_inputs: dict[str, Path] = {}
    statuses_by_iteration: dict[int, list[tuple[str, str, Path]]] = {}
    change_name = change_name_of(change_dir)
    stages = (
        ()
        if change_dir is None or is_archived(change_dir)
        else change_verify_stages(change_dir)
    )
    if stages:
        validate_stage_config(result, change_dir, stages)
    for iteration, directory in iterations:
        statuses: list[tuple[str, str, Path]] = []
        rows_by_step: dict[str, dict[str, list[dict[str, str]]]] = {}
        for spec in specs_for_change:
            path = directory / spec["file"]
            if not path.is_file():
                if final or spec["id"] == first_step:
                    result.error(path, "mandatory step artifact missing", code="FB-068")
                else:
                    result.warning(path, "step artifact not created yet")
                statuses.append((spec["id"], "missing", path))
                continue
            frontmatter, rows = validate_step(
                result, path, spec, final, iteration, change_name=change_name, stages=stages
            )
            rows_by_step[spec["id"]] = rows
            status = frontmatter.get("status", "").lower()
            statuses.append((spec["id"], status, path))
            # Reconcile IDs only for finished steps: a draft may still carry
            # example rows from the template (phantom T-/D-/R- IDs, GAP-1).
            step_input_ids: list[str] = []
            if final or status == "complete":
                all_step_ids.update(collect_ids({spec["id"]: rows}))
                step_input_ids = [
                    f"{kind}-{number}"
                    for row in rows.get("inputs", [])
                    for kind, number in ID_RE.findall(row.get("ID", ""))
                ]
                input_ids.update(step_input_ids)
                for row in rows.get("inputs", []):
                    for item in BL_ID_RE.findall(row.get("ID", "")):
                        backlog_inputs.setdefault(item, path)
                        step_input_ids.append(item)
            # cheaper-process-bookkeeping D-006: only a frame that opens a
            # later iteration must account for the previous open items.
            if (
                spec["id"] == first_step
                and iteration != iterations[0][0]
                and "Inputs Consumed" in spec["sections"]
                and status == "complete"
                and not step_input_ids
            ):
                result.error(
                    path,
                    "\"Inputs Consumed\" does not reference any ID: the next"
                    " iteration must account for the previous open items", code="FB-069"
                )
            if (
                change_dir is not None
                and "changes" in change_dir.parts
                and not is_archived(change_dir)
            ):
                validate_consumes(result, path, frontmatter, change_dir)
        statuses_by_iteration[iteration] = statuses
        validate_freshness(result, directory, change_dir)
        validate_verify_passes(result, directory, ledger_statuses, final)

        build = directory / "20-build.md"
        verify = directory / "30-verify.md"
        plan = directory / ("10-brief.md" if first_step == "brief" else "10-plan.md")
        status_by_id = {step: st for step, st, _ in statuses}
        # Independence matters once the verification claims to be finished;
        # a draft verify with placeholder frontmatter must not trigger the
        # author/verifier equality check (GAP-1).
        if build.is_file() and verify.is_file() and (
            final or status_by_id.get("verify") == "complete"
        ):
            verify_text = verify.read_text(encoding="utf-8")
            author = parse_frontmatter(build.read_text(encoding="utf-8")).get("author", "").strip()
            verifier = parse_frontmatter(verify_text).get("verifier", "").strip()
            # Matching author/verifier strings are only a lower bound: the same
            # tool may legitimately verify its own build from a separate
            # context, which 30-verify.md must describe substantively.
            independence_context = has_independence_context(verify_text)
            if author and verifier and author == verifier:
                if independence_context:
                    result.warning(
                        verify,
                        "author/verifier match compensated by describing "
                        "a separate verification context",
                    )
                else:
                    result.error(
                        verify,
                        "verifier matches the Build author; describe a separate "
                        "verification context (separate session/agent/human)", code="FB-070"
                    )
            if plan.is_file():
                plan_author = parse_frontmatter(plan.read_text(encoding="utf-8")).get("author", "").strip()
                if plan_author and verifier and plan_author == verifier:
                    if independence_context:
                        result.warning(
                            verify,
                            "plan author/verifier match compensated by describing "
                            "a separate verification context",
                        )
                    else:
                        result.error(
                            verify,
                            "verifier matches the Plan author; describe a separate "
                            "verification context (separate session/agent/human)", code="FB-071"
                        )

        frame = directory / ("10-brief.md" if first_step == "brief" else "00-frame.md")
        if frame.is_file() and verify.is_file() and (
            final or status_by_id.get("verify") == "complete"
        ):
            trace_rows = rows_by_step.get("verify", {}).get("trace", [])
            validate_coverage(
                result,
                frame,
                verify,
                extract_criteria_entries(frame),
                trace_rows,
            )
            validate_trace_declarations(result, frame, verify, trace_rows)
            if change_dir is not None:
                validate_scenarios(result, verify, trace_rows, change_dir)
        if frame.is_file() and status_by_id.get(first_step) == "complete":
            validate_criteria_declarations(result, frame, feedback, change_dir)

    for iteration, statuses in statuses_by_iteration.items():
        seen_incomplete = False
        for step, status, path in statuses:
            if status == "missing":
                seen_incomplete = True
                continue
            if status == "complete" and seen_incomplete:
                result.error(path, f"step {step} completed earlier than the previous", code="FB-072")
            if status == "in_progress" and seen_incomplete:
                result.warning(path, f"step {step} started before the previous is done")
            if status != "complete":
                seen_incomplete = True
        if final:
            for step, status, path in statuses:
                if status != "complete":
                    result.error(path, f"in the final check step {step} is not complete", code="FB-073")

    # cheaper-process-bookkeeping D-006: a ledger ID absent from the steps is
    # no longer an error (FB-075 retired); the open-item check covers it.
    for item in sorted(all_step_ids - ledger_ids):
        result.error(feedback / "ledger.md", f"ID {item} exists in steps but is absent from ledger", code="FB-074")
    for item in sorted(input_ids - ledger_ids):
        result.error(
            feedback / "ledger.md",
            f"\"Inputs Consumed\" references {item}, which is not present in ledger", code="FB-076"
        )

    known_backlog = backlog_ids(change_dir)
    if known_backlog is not None:
        for item in sorted(set(backlog_inputs) - known_backlog):
            result.error(
                backlog_inputs[item],
                f"\"Inputs Consumed\" references {item}, which is not present in"
                " openspec/backlog.md", code="FB-077"
            )

    validate_open_items(result, feedback, ledger_statuses, final)
    validate_tasks_reconciliation(result, feedback, change_dir, ledger_statuses, final)


STEP_ARTIFACT_RE = re.compile(r"feedback/iter-\d+/\d{2}-(frame|plan|brief|build|verify|learn)\.md$")
# Artifacts the stock schema may create later: missing now, expected soon.
KNOWN_CHANGE_ARTIFACTS = {"proposal.md", "design.md", "tasks.md", "README.md"}


def is_expected_artifact(consumed: str) -> bool:
    """True when ``consumed`` names a change artifact or a step artifact."""
    cleaned = consumed.rstrip("/")
    name = cleaned.rsplit("/", 1)[-1]
    if STEP_ARTIFACT_RE.search(consumed):
        return True
    if name in KNOWN_CHANGE_ARTIFACTS and "/" not in cleaned:
        return True
    return cleaned == "specs" or cleaned.startswith("specs/")


def validate_consumes(
    result: Result,
    path: Path,
    frontmatter: dict[str, str],
    change_dir: Path,
) -> None:
    """Warn about ``consumes:`` paths that do not resolve.

    Two different causes get two different messages, because they call for
    different reactions: a step artifact that does not exist yet is expected
    until that step starts, while any other missing path is a broken link.
    Archived cycles are not checked at all (their paths are historical data).
    """
    text = path.read_text(encoding="utf-8")
    for consumed in parse_consumes(text):
        if PLACEHOLDER_TOKEN_RE.search(consumed) or consumed.endswith("/"):
            continue
        if (change_dir / consumed).exists() or Path(consumed).exists():
            continue
        if is_expected_artifact(consumed):
            result.warning(
                path,
                f"consumes references a step artifact not yet created \"{consumed}\""
                " — this is expected until the corresponding step is started",
            )
        else:
            result.warning(
                path,
                f"consumes references a path that does not resolve in this"
                f" change: \"{consumed}\"",
            )


def validate_scenarios(
    result: Result,
    verify_path: Path,
    trace_rows: list[dict[str, str]],
    change_dir: Path,
) -> None:
    specs_dir = change_dir / "specs"
    if not specs_dir.is_dir():
        return
    scenarios = collect_scenarios(specs_dir)
    if not scenarios:
        return
    for row in trace_rows:
        reference = row.get("Spec scenario", "").strip()
        if not reference or NONE_CELL_RE.fullmatch(reference):
            continue
        normalized = normalize(reference)
        if normalized not in scenarios:
            result.error(
                verify_path,
                f"spec scenario not found in specs/: \"{reference}\"", code="FB-078"
            )


def validate_open_items(
    result: Result,
    feedback: Path,
    ledger_statuses: dict[str, str],
    final: bool,
) -> None:
    """Invariant 7: open items must not be lost at the end of the cycle."""
    if not final:
        return
    open_ids = {
        item_id
        for item_id, status in ledger_statuses.items()
        if status in {"open", "in_progress"}
    }
    if not open_ids:
        return
    learn_text = ""
    for _, directory in iteration_dirs(feedback):
        learn = directory / "40-learn.md"
        if learn.is_file():
            learn_text += learn.read_text(encoding="utf-8")
    for item in sorted(open_ids):
        if item not in learn_text:
            result.error(
                feedback / "ledger.md",
                f"open item {item} is lost: move it to 40-learn.md"
                " or close it with a status", code="FB-079"
            )


def validate_tasks_reconciliation(
    result: Result,
    feedback: Path,
    change_dir: Path | None,
    ledger_statuses: dict[str, str],
    final: bool,
) -> None:
    """Reconcile OpenSpec tasks.md with the feedback ledger (two state models)."""
    if change_dir is None or is_archived(change_dir):
        # Archived cycles are historical data: their tasks.md may legitimately
        # be finer-grained than the ledger (several subtasks per ledger task),
        # so the count reconciliation is noise there.
        return
    parsed = parse_tasks_md(change_dir / "tasks.md")
    if parsed is None:
        return
    checked, unchecked = parsed
    if checked > 0:
        has_build = any(
            (directory / "20-build.md").is_file()
            for _, directory in iteration_dirs(feedback)
        ) or (feedback / "20-build.md").is_file()
        if not has_build:
            result.error(
                change_dir / "tasks.md",
                "in tasks.md there are closed tasks but the Build step is not created", code="FB-080"
            )
        done_ledger = sum(1 for status in ledger_statuses.values() if status == "done")
        if checked > done_ledger:
            result.warning(
                change_dir / "tasks.md",
                f"in tasks.md {checked} tasks are marked, more than done in ledger"
                f" ({done_ledger})",
            )
    if final and unchecked > 0:
        result.error(
            change_dir / "tasks.md",
            f"in the final check tasks.md contains unclosed tasks: {unchecked}", code="FB-081"
        )

def build_evidence_summary(build: Path) -> tuple[int, int]:
    """(done tasks, done tasks reproducible under the gate's criteria)."""
    sections = parse_sections(build.read_text(encoding="utf-8"))
    parsed = parse_table(sections.get("Tasks", []))
    if parsed is None:
        return 0, 0
    header, rows = parsed
    needed = {"Status", "Evidence", "Commit"}
    if not needed <= set(header):
        return 0, 0
    status_index = header.index("Status")
    evidence_index = header.index("Evidence")
    commit_index = header.index("Commit")
    done = reproducible = 0
    for row in non_empty_rows(rows):
        if row_value(row, status_index).lower() != "done":
            continue
        done += 1
        evidence = row_value(row, evidence_index)
        commit = row_value(row, commit_index)
        if is_substantive(
            evidence, min_length=BUILD_EVIDENCE_MIN_LENGTH
        ) and is_commit_ref(commit):
            reproducible += 1
    return done, reproducible


def traceability_counts(frame: Path, verify: Path) -> tuple[int, int]:
    """(acceptance criteria, criteria traced in verify)."""
    criteria = extract_criteria_entries(frame)
    sections = parse_sections(verify.read_text(encoding="utf-8"))
    parsed = parse_table(sections.get("Criteria Traceability", []))
    trace_ids: set[str] = set()
    traced_text: set[str] = set()
    if parsed is not None:
        header, rows = parsed
        if "Acceptance Criterion" in header:
            index = header.index("Acceptance Criterion")
            for row in non_empty_rows(rows):
                value = row_value(row, index)
                ac = AC_ID_RE.fullmatch(value.strip())
                if ac:
                    trace_ids.add(ac.group(1).upper())
                    continue
                normalized = normalize(value)
                if normalized:
                    traced_text.add(normalized)
    traced_count = sum(
        1
        for ac_id, text in criteria
        if (ac_id and ac_id in trace_ids) or normalize(text) in traced_text
    )
    return len(criteria), traced_count


def _count_status(lines: list[str], statuses: set[str]) -> int:
    parsed = parse_table(lines)
    if parsed is None:
        return 0
    header, rows = parsed
    if "Status" not in header:
        return 0
    index = header.index("Status")
    return sum(
        1
        for row in non_empty_rows(rows)
        if row_value(row, index).lower() in statuses
    )


def ledger_counts(feedback: Path) -> tuple[int, int]:
    """(carried tasks, carried risks) in the change's ledger."""
    path = feedback / "ledger.md"
    if not path.is_file():
        return 0, 0
    sections = parse_sections(path.read_text(encoding="utf-8"))
    return (
        _count_status(sections.get("Tasks", []), CARRIED_TASK_STATUSES),
        _count_status(sections.get("Risks", []), CARRIED_RISK_STATUSES),
    )


def missing_feedback_mode(change_dir: Path | None) -> str:
    """How a change without ``feedback/`` is classified."""
    return "bypassed" if change_checked_tasks(change_dir) > 0 else "not-started"


def archived_feedback_dirs(changes: Path) -> list[tuple[Path, Path]]:
    archive = changes / "archive"
    if not archive.is_dir():
        return []
    return [
        (feedback, feedback.parent)
        for feedback in sorted(archive.rglob("feedback"))
        if feedback.is_dir()
    ]


def declared_store(root: Path) -> str | None:
    """Return the ``store:`` value declared by the project, if any.

    Only a top-level key counts: the CLI resolves a project through a
    registered store when ``openspec/config.yaml`` declares one, and then the
    change directory lives outside ``<root>/openspec/changes``.
    """
    for name in ("config.yaml", "config.yml"):
        config = root / "openspec" / name
        if not config.is_file():
            continue
        store = yaml_scalar(config.read_text(encoding="utf-8"), "store")
        if store is not None:
            return store
    return None


def refuse_store_mode(result: Result, root: Path) -> bool:
    """Report store mode as unsupported. Returns True when a store is declared."""
    store = declared_store(root)
    if store is None:
        return False
    result.error(
        root / "openspec" / "config.yaml",
        f"project declares store \"{store}\": the validator looks for the cycle in"
        " <root>/openspec/changes and cannot resolve store; use"
        " --path <path to feedback> or remove store: from the config", code="FB-082"
    )
    return True


def resolve_feedback(args: argparse.Namespace) -> list[tuple[Path, Path | None]]:
    if args.path:
        path = Path(args.path)
        change_dir = path.parent if path.name == "feedback" else None
        return [(path, change_dir)]
    root = Path(args.root)
    changes = root / "openspec" / "changes"
    if args.archived_only:
        return archived_feedback_dirs(changes)
    if args.change:
        change_dir = changes / args.change
        return [(change_dir / "feedback", change_dir)]
    if args.all:
        targets: list[tuple[Path, Path | None]] = []
        if changes.is_dir():
            targets.extend(
                (child / "feedback", child)
                for child in sorted(changes.iterdir())
                if child.is_dir() and child.name != "archive"
            )
        if args.include_archive:
            targets.extend(archived_feedback_dirs(changes))
        return targets
    raise SystemExit("specify --change, --all or --path")


def validate_gate_apply(
    result: Result, feedback: Path, change_dir: Path | None = None
) -> None:
    """Gate before the Build step: a completed frame, a ledger, and valid inputs.

    Openspec 2.1.1 has no ``openspec apply`` command (implementation follows
    ``tasks.md`` manually), so this gate guards the start of implementation.
    The full frame gate runs first (``validate_gate_step`` with ``frame``), so
    apply can never be greener than the frame gate: a frame that is complete
    in name only fails here too. Besides the feedback artifact, a change must
    be structurally valid for the stock CLI: a non-trivial proposal and either
    a spec delta or an explicit ``skip_specs: true`` marker. A valid trivial
    waiver replaces the full cycle.
    """
    if not feedback.is_dir():
        result.error(
            feedback,
            "feedback-loop not started: apply needs feedback/iter-01/00-frame.md"
            " (see .agents/skills/feedback-loop) or waiver.md for trivial", code="FB-083"
        )
        return
    waiver_path = feedback / "waiver.md"
    if waiver_path.is_file():
        # Trivial path: the full cycle is not required; field errors are
        # reported by validate_waiver itself (naming the missing field).
        validate_cycle_mode(result, feedback, change_dir)
        if validate_waiver(result, waiver_path, change_dir):
            _validate_waiver_ledger(result, feedback, final=False)
        return
    # Cycle path: apply must never be greener than the frame gate (GAP-2),
    # so run the full frame gate — artifact validation with draft tolerance
    # plus the frame-complete requirement. This subsumes the ledger structure
    # check and the iteration/frame presence checks.
    validate_gate_step(result, feedback, "frame", change_dir)

    if change_dir is None or is_archived(change_dir):
        return
    proposal = change_dir / "proposal.md"
    if not proposal.is_file() or not is_substantive(
        proposal.read_text(encoding="utf-8"), min_length=20
    ):
        result.error(
            proposal,
            "apply requires a substantive proposal.md (problem and change)", code="FB-084"
        )
    specs = change_dir / "specs"
    has_delta = specs.is_dir() and any(specs.rglob("*.md"))
    if not has_delta and not change_skip_specs(change_dir):
        result.error(
            change_dir / ".openspec.yaml",
            "apply requires specs/ with a delta or `skip_specs: true` in .openspec.yaml", code="FB-085"
        )
    # The stock apply workflow follows tasks.md: a change without it gives the
    # agent nothing to implement and archives as "No tasks".
    tasks = change_dir / "tasks.md"
    parsed_tasks = parse_tasks_md(tasks)
    if parsed_tasks is None or sum(parsed_tasks) == 0:
        result.error(
            tasks,
            "apply requires tasks.md with at least one item `- [ ] T-001: …`"
            " — the stock apply works on it", code="FB-086"
        )


def validate_archive_learn(result: Result, feedback: Path) -> None:
    """--gate archive: the last iteration's learn exists, is complete, accepts every AC.

    cheaper-process-bookkeeping D-005: Learn is written by the product owner in
    the archive commit, so archiving without it must name the missing learn.
    """
    if (feedback / "waiver.md").is_file():
        return
    iterations = iteration_dirs(feedback) if feedback.is_dir() else []
    if not iterations:
        return
    learn = iterations[-1][1] / "40-learn.md"
    problem = ""
    if not learn.is_file():
        problem = "40-learn.md is missing"
    else:
        status = parse_frontmatter(learn.read_text(encoding="utf-8")).get("status", "").strip().lower()
        if status != "complete":
            problem = f"40-learn.md has status \"{status}\", not complete"
    if not problem:
        criteria: set[str] = set()
        accepted: set[str] = set()
        for _, directory in iterations:
            for name in ("00-frame.md", "10-brief.md"):
                if (directory / name).is_file():
                    criteria.update(ac for ac, _ in extract_criteria_entries(directory / name) if ac)
            accepted |= learn_accepted_criteria(directory / "40-learn.md")
        missing = sorted(criteria - accepted, key=lambda ac: int(ac.split("-")[1]))
        if missing:
            problem = (
                f"{', '.join(missing)} not listed as `AC-n: accepted` in"
                " 40-learn.md \"## Acceptance\""
            )
    if problem:
        result.error(
            learn,
            f"archive needs the learn step: {problem} — the product owner writes"
            " it (Acceptance, Input for Next Cycle, Step Gate) in the archive commit",
            code="FB-100",
        )


def validate_gate_step(
    result: Result,
    feedback: Path,
    step: str,
    change_dir: Path | None,
) -> None:
    """Gate for a single step: all previous steps complete and this step complete."""
    validate_feedback(result, feedback, final=False, change_dir=change_dir, gate_step=step)
    specs = change_step_specs(change_dir)
    try:
        index = gate_spec_index(step, specs)
    except ValueError as error:
        result.error(change_dir / ".openspec.yaml" if change_dir else feedback, str(error), code="FB-087")
        return
    iterations = iteration_dirs(feedback)
    if not iterations:
        return
    _, latest = iterations[-1]
    path = latest / specs[index]["file"]
    if not path.is_file():
        result.error(path, f"gate {step}: step artifact missing", code="FB-088")
        return
    status = parse_frontmatter(path.read_text(encoding="utf-8")).get("status", "").strip().lower()
    if status != "complete":
        result.error(path, f"gate {step}: the step is not complete (status: {status or 'missing'})", code="FB-089")
    # Plan owns design.md: a completed 10-plan.md without it documents decisions
    # that nowhere exist, and the stock schema expects the artifact.
    if (
        step == "plan"
        and specs is STEP_SPECS
        and change_dir is not None
        and not is_archived(change_dir)
        and not (change_dir / "design.md").is_file()
    ):
        result.error(
            change_dir / "design.md",
            "gate plan requires design.md: it belongs to the Plan step"
            " (create it or declare a waiver for a trivial change)", code="FB-090"
        )



def emit(
    result: Result,
    success: str | None = None,
    *,
    count_warnings: bool = False,
    show_warnings: bool = True,
) -> int:
    """Print the recorded findings and return the process exit code.

    Warnings go to stdout, errors to stderr, then the summary line; the helper
    owns the count so the call sites cannot drift apart. ``success`` is printed
    only when there are no errors.
    """
    if show_warnings:
        for warning in result.warnings:
            print(f"warning: {warning}")
    for error in result.errors:
        print(f"error: {error}", file=sys.stderr)
    if result.errors:
        if count_warnings:
            print(f"\n{len(result.errors)} error(s), {len(result.warnings)} warning(s)")
        else:
            print(f"\n{len(result.errors)} error(s)")
        return 1
    if success is not None:
        print(success)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate feedback-loop artifacts")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--change", help="change name in openspec/changes")
    target.add_argument("--all", action="store_true", help="all active changes")
    target.add_argument(
        "--archived-only",
        action="store_true",
        help="only archived changes, in strict mode (historical data)",
    )
    target.add_argument("--path", help="path to the feedback directory")
    parser.add_argument("--root", default=".", help="project root")
    parser.add_argument("--final", action="store_true", help="final check before archive")
    parser.add_argument(
        "--include-archive",
        action="store_true",
        help="with --all, also check archived changes",
    )
    parser.add_argument(
        "--gate",
        choices=[*STEP_GATES, "brief", "apply", "archive"],
        help=(
            "gate: frame|plan|build|verify|learn require a completed step and all "
            "earlier ones; apply requires a completed frame and valid inputs; "
            "archive is equivalent to --final"
        ),
    )
    parser.add_argument(
        "--stamp-verify",
        action="store_true",
        help=(
            "with --change, write verified-against, verified-tree and updated"
            " into the latest 30-verify.md (do not edit those fields by hand)"
        ),
    )
    parser.add_argument(
        "--reopen-verify",
        action="store_true",
        help=(
            "with --change and --reason, reopen a complete 30-verify.md for defect"
            " fixes: status in_progress, stamp dropped, reason recorded in the ledger"
        ),
    )
    parser.add_argument("--reason", help="why --reopen-verify reopens the verify")
    args = parser.parse_args()

    if args.reopen_verify:
        if not args.change or args.gate or args.final or args.stamp_verify:
            parser.error("--reopen-verify requires --change and no --gate/--final/--stamp-verify")
        if not args.reason or not args.reason.strip():
            parser.error("--reopen-verify requires --reason <text>")
        return reopen_verify(Path(args.root) / "openspec" / "changes" / args.change, args.reason)
    if args.reason:
        parser.error("--reason is only used with --reopen-verify")

    if args.stamp_verify:
        if not args.change or args.gate or args.final:
            parser.error("--stamp-verify requires --change and no --gate/--final")
        return stamp_verify(Path(args.root) / "openspec" / "changes" / args.change)

    if args.gate == "archive":
        args.final = True

    if args.archived_only:
        # Archived cycles are historical data, but a half-finished archive is
        # still a broken cycle: check them in strict mode without dragging
        # active, in-progress changes into --final.
        args.final = True

    if args.gate in (*STEP_GATES, "brief", "apply"):
        if not args.change:
            parser.error(f"--gate {args.gate} requires --change")
        changes = Path(args.root) / "openspec" / "changes"
        change_dir = changes / args.change
        feedback = change_dir / "feedback"
        result = Result()
        print(f"Checking {args.gate} gate for {feedback}")
        if refuse_store_mode(result, Path(args.root)):
            return emit(result, show_warnings=False)
        if args.gate == "apply":
            validate_gate_apply(result, feedback, change_dir)
        else:
            validate_gate_step(result, feedback, args.gate, change_dir)
        return emit(result, f"OK: {args.gate} gate passed")

    targets = resolve_feedback(args)

    if not args.path:
        store_result = Result()
        if refuse_store_mode(store_result, Path(args.root)):
            return emit(store_result, show_warnings=False)

    if not targets:
        print("No changes with feedback found.")
        return 0

    lenient = bool(args.all) and not args.final
    result = Result()
    for feedback, change_dir in targets:
        print(f"Checking {feedback}")
        validate_feedback(result, feedback, args.final, change_dir, lenient=lenient)
        if args.gate == "archive":
            validate_archive_learn(result, feedback)

    return emit(
        result,
        f"\nOK ({len(result.warnings)} warning(s))",
        count_warnings=True,
    )


if __name__ == "__main__":
    sys.exit(main())
