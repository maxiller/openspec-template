#!/usr/bin/env python3
"""Validate feedback-loop artifacts for OpenSpec changes.

Usage:
    python3 scripts/verify-feedback.py --change <change> [--root .] [--final]
    python3 scripts/verify-feedback.py --all [--root .]
    python3 scripts/verify-feedback.py --path examples/feedback --final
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
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

STEP_SPECS = [
    {
        "id": "frame",
        "file": "00-frame.md",
        "role": "product-owner",
        "sections": [
            "Inputs Consumed",
            "Tasks",
            "Decisions",
            "Risks",
            "Acceptance Criteria",
            "Step Gate",
        ],
    },
    {
        "id": "plan",
        "file": "10-plan.md",
        "role": "developer",
        "sections": [
            "Inputs Consumed",
            "Tasks",
            "Decisions",
            "Risks",
            "Test Plan",
            "Step Gate",
        ],
    },
    {
        "id": "build",
        "file": "20-build.md",
        "role": "developer",
        "sections": [
            "Inputs Consumed",
            "Tasks",
            "Decisions",
            "Risks",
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
            "Inputs Consumed",
            "Criteria Traceability",
            "Tasks",
            "Decisions",
            "Risks",
            "Evidence",
            "Step Gate",
        ],
    },
    {
        "id": "learn",
        "file": "40-learn.md",
        "role": "product-owner",
        "sections": [
            "Inputs Consumed",
            "Tasks",
            "Decisions",
            "Risks",
            "Input for Next Cycle",
            "Step Gate",
        ],
    },
]

STEP_STATUSES = {"draft", "in_progress", "complete", "blocked"}
TASK_STATUSES = {"open", "in_progress", "done", "deferred", "cancelled"}
DECISION_STATUSES = {"proposed", "accepted", "superseded"}
RISK_STATUSES = {"open", "mitigated", "accepted", "closed"}
# Multi-stage verification: fixed stage ids and allowed verdicts (opt-in per
# change via ``x-verify-stages`` in .openspec.yaml).
STAGE_IDS = ("spec", "code", "security", "qa")
STAGE_VERDICTS = {"pass", "skip", "fail"}
STAGES_SECTION = "Verification stages"
STAGES_REQUIRED = {"Stage", "Role", "Verdict", "Evidence"}
ID_RE = re.compile(r"\b([TDR])-(\d{3,})\b")
AC_ID_RE = re.compile(r"\b(AC-\d{1,4})\b", re.IGNORECASE)
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DECISION_ID_RE = re.compile(r"^D-\d{3,}$")
WAIVER_REASON_MIN_LENGTH = 20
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

    def error(self, where: Path | str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warning(self, where: Path | str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


def change_name_of(change_dir: Path | None) -> str | None:
    """Name of the active change directory, or None outside ``changes/``.

    Only active changes (direct children of ``openspec/changes``) are returned;
    the reference example (``examples/feedback``) and archived cycles are
    historical data and are not checked against their frontmatter.
    """
    if change_dir is None or change_dir.parent.name != "changes":
        return None
    return change_dir.name


def has_independence_context(verify_text: str) -> bool:
    """True when 30-verify.md documents a separate verification context.

    Reuses the strict-step logic: the independence checkbox is ticked AND the
    "How is independence ensured:" line carries a substantive description
    (a separate session, agent, or human verifier).
    """
    sections = parse_sections(verify_text)
    independence = sections.get("Verify Independence", [])
    if not independence:
        return False
    joined = section_text(independence)
    if re.search(r"\[[ ]\][^\n]*did not participate", joined):
        return False
    match = re.search(r"How is independence ensured[:：]\s*(.*)", joined)
    evidence = match.group(1).strip() if match else ""
    return is_substantive(evidence, min_length=5)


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


def validate_updated(result: Result, path: Path, frontmatter: dict[str, str]) -> None:
    """Report an ``updated`` value that is not ISO 8601 (missing is allowed)."""
    raw = frontmatter.get("updated", "").strip()
    if raw and parse_timestamp(raw) is None:
        result.error(
            path,
            f"updated \"{raw}\" is not an ISO 8601 date/time"
            " (e.g. 2026-11-29T14:00Z)",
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


def extract_criteria(path: Path) -> list[str]:
    return [text for _, text in extract_criteria_entries(path)]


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
    lines = text.splitlines()
    consumes: list[str] = []
    collecting = False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if re.match(r"^consumes:\s*$", line):
            collecting = True
            continue
        if collecting:
            match = re.match(r"^\s+-\s+(.+?)\s*$", line)
            if match:
                consumes.append(match.group(1).strip().strip('"').strip("'"))
            elif line.strip() and not line.startswith((" ", "\t")):
                collecting = False
    return consumes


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
    for line in metadata.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\s*skip_specs:\s*true\s*$", line, re.IGNORECASE):
            return True
    return False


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
    stages: list[str] = []
    collecting = False
    for line in metadata.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*(?:x-)?verify[-_]stages:\s*(.*?)\s*$", line)
        if match:
            value = match.group(1)
            if not value:
                collecting = True
                continue
            collecting = False
            if value.startswith("[") and value.endswith("]"):
                # The inline YAML list form (`x-verify-stages: [qa, code]`).
                # Missing it would make a real declaration look absent, and the
                # opt-in stage rule would silently validate nothing.
                stages.extend(
                    item.strip().strip('"').strip("'")
                    for item in value[1:-1].split(",")
                    if item.strip()
                )
            else:
                stages.append(value.strip().strip('"').strip("'"))
            continue
        if collecting:
            item = re.match(r"^\s*-\s*(.+?)\s*$", line)
            if item:
                stages.append(item.group(1).strip().strip('"').strip("'"))
            elif line.strip() and not line.startswith((" ", "\t")):
                collecting = False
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
                f"unknown stage \"{stage}\" (allowed: {', '.join(STAGE_IDS)})",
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

    def frontmatter(name: str) -> dict[str, str]:
        path = directory / name
        if not path.is_file():
            return {}
        return parse_frontmatter(path.read_text(encoding="utf-8"))

    verify = directory / "30-verify.md"
    verify_fm = frontmatter("30-verify.md")
    if verify_fm.get("status", "").strip().lower() != "complete":
        return
    raw_verify = verify_fm.get("updated", "").strip()
    verify_at = parse_timestamp(raw_verify)
    if verify_at is None:
        result.warning(
            verify,
            "the completed verify has no updated: freshness against earlier"
            " steps has not been checked",
        )
        return
    for name in ("00-frame.md", "10-plan.md", "20-build.md"):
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
            result.error(
                verify,
                f"verify is stale: {name} updated later ({raw} > {raw_verify})"
                " — re-run verify",
            )


def validate_coverage(
    result: Result,
    frame_path: Path,
    verify_path: Path,
    criteria: list[tuple[str, str]],
    trace_rows: list[dict[str, str]],
) -> None:
    if not criteria:
        result.error(frame_path, "frame has no acceptance criteria")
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
                f"criterion is not traced in verify: \"{label}\"",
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
                " kept inside a backtick code span",
            )
        rows.append(cells)
    return header, rows


def non_empty_rows(rows: list[list[str]]) -> list[list[str]]:
    return [row for row in rows if any(cell.strip() for cell in row)]


def row_value(row: list[str], index: int | None) -> str:
    if index is None or index >= len(row):
        return ""
    return row[index].strip()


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
    parsed = parse_table(lines, result, where, section)
    if parsed is None:
        result.error(where, f"section \"{section}\": table not found")
        return []
    header, rows = parsed
    missing = required - set(header)
    if missing:
        result.error(
            where,
            f"section \"{section}\": no columns {', '.join(sorted(missing))}",
        )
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
                    result.error(where, message)
                else:
                    result.warning(where, message)
            continue
        substantive.append(row)

    if require_rows and strict and not substantive and not saw_placeholder:
        result.error(where, f"section \"{section}\": table is empty")

    parsed_rows: list[dict[str, str]] = []
    for number, row in enumerate(substantive, start=1):
        values = {name: row_value(row, index.get(name)) for name in required}
        parsed_rows.append(values)
        if strict:
            for name in required:
                if not values.get(name):
                    result.error(
                        where,
                        f"section \"{section}\", line {number}: empty field \"{name}\"",
                    )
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
                f"section \"{section}\", line {number}: invalid status \"{status}\"",
            )


def validate_stage_table(
    result: Result,
    path: Path,
    lines: list[str],
    strict: bool,
    declared: tuple[str, ...],
) -> None:
    """Validate the optional ``## Verification stages`` table.

    The section is opt-in: without ``x-verify-stages`` it is optional and its
    rows are not validated at all, so a real row (or an unfilled placeholder)
    produces neither an error nor a warning. With a declaration, every declared
    stage must be present; verdicts are ``pass``/``skip``/``fail``; ``fail`` is a
    blocker, ``pass`` needs evidence and ``skip`` needs a substantive reason.
    Undeclared extra stages are a warning.
    """
    if not declared:
        return
    parsed = parse_table(lines, result, path, STAGES_SECTION)
    if parsed is None:
        result.error(path, f"section \"{STAGES_SECTION}\": table not found")
        return
    header, rows = parsed
    missing = STAGES_REQUIRED - set(header)
    if missing:
        result.error(
            path,
            f"section \"{STAGES_SECTION}\": no columns {', '.join(sorted(missing))}",
        )
    index = {name: header.index(name) for name in STAGES_REQUIRED if name in header}
    stage_index = index.get("Stage")
    verdict_index = index.get("Verdict")
    evidence_index = index.get("Evidence")

    seen: list[str] = []
    for row in non_empty_rows(rows):
        stage = row_value(row, stage_index).strip()
        if is_placeholder(stage):
            continue
        stage_id = stage.lower()
        verdict = row_value(row, verdict_index).strip().lower()
        evidence = row_value(row, evidence_index).strip()
        seen.append(stage_id)
        if strict:
            for name, value in (
                ("Role", row_value(row, index.get("Role"))),
                ("Verdict", verdict),
                ("Evidence", evidence),
            ):
                if not value:
                    result.error(
                        path,
                        f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                        f"empty field \"{name}\"",
                    )
        if verdict and verdict not in STAGE_VERDICTS:
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                f"invalid verdict \"{verdict}\" (pass|skip|fail)",
            )
        if verdict == "fail":
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": fail — blocker",
            )
        elif verdict == "skip" and not is_substantive(
            evidence, min_length=STAGE_EVIDENCE_MIN_LENGTH
        ):
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                "justify the skip with a substantive reason",
            )
        elif verdict == "pass" and not is_substantive(
            evidence, min_length=STAGE_EVIDENCE_MIN_LENGTH
        ):
            result.error(
                path,
                f"section \"{STAGES_SECTION}\", stage \"{stage}\": "
                "provide stage evidence",
            )

    for stage_id in dict.fromkeys(seen):
        if seen.count(stage_id) > 1:
            result.error(
                path,
                f"section \"{STAGES_SECTION}\": duplicate stage \"{stage_id}\"",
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
                result.error(path, message)
            else:
                result.warning(path, message)
        for stage_id in dict.fromkeys(seen):
            if stage_id not in declared_ids:
                result.warning(
                    path,
                    f"section \"{STAGES_SECTION}\": stage \"{stage_id}\" outside"
                    " the declared list x-verify-stages",
                )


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
        result.error(path, "no YAML frontmatter")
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
    validate_updated(result, path, frontmatter)
    if status not in STEP_STATUSES:
        result.error(path, f"invalid or missing status: \"{status}\"")
    role = frontmatter.get("role", "").strip()
    if role != spec["role"]:
        result.error(path, f"role must be \"{spec['role']}\", specified \"{role}\"")
    step_id = frontmatter.get("step", "").strip()
    if step_id != spec["id"]:
        result.error(path, f"step must be \"{spec['id']}\", specified \"{step_id}\"")
    if iteration is not None:
        fm_iteration = frontmatter.get("iteration", "").strip()
        if not fm_iteration and final:
            result.error(path, "iteration not specified")
        # Normalize leading zeros: the directory says iter-01, the frontmatter
        # may say "1" or "01" — both refer to iteration 1.
        normalized_iteration = fm_iteration.lstrip("0") or "0"
        if fm_iteration and normalized_iteration != str(iteration):
            result.error(
                path,
                f"iteration must be \"{iteration}\", specified \"{fm_iteration}\"",
            )
    if change_name is not None:
        fm_change = frontmatter.get("change", "").strip()
        if not fm_change:
            result.error(path, f"change not specified (expected \"{change_name}\")")
        elif fm_change != change_name:
            result.error(
                path,
                f"change \"{fm_change}\" does not match the directory \"{change_name}\" "
                "(a copied artifact?)",
            )

    for section in spec["sections"]:
        if section not in sections:
            result.error(path, f"missing mandatory section \"{section}\"")

    strict = final or status == "complete"
    rows: dict[str, list[dict[str, str]]] = {}

    if spec["id"] == "verify":
        stage_lines = sections.get(STAGES_SECTION)
        if stages and stage_lines is None and strict:
            result.error(
                path,
                f"declared x-verify-stages, but no section \"{STAGES_SECTION}\"",
            )
        if stage_lines is not None:
            validate_stage_table(result, path, stage_lines, strict, stages)

    if spec["id"] == "build" and strict:
        author = frontmatter.get("author", "").strip()
        if not author:
            result.error(path, "author not specified (Build author)")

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
            result.error(path, "section \"Tasks\": table not found")
        else:
            header, raw_rows = parsed
            for column in ("Evidence", "Commit"):
                if column not in header:
                    result.error(path, f"section \"Tasks\": no column \"{column}\"")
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
                            "(need a command and result, not \"OK\")",
                        )
                    if not commit:
                        result.error(
                            path,
                            "task done without commit — every done task carries a"
                            " commit; a task whose deliverable is a feedback artifact"
                            " is not a task",
                        )
                    elif not is_commit_ref(commit):
                        result.error(
                            path,
                            f"commit \"{commit}\" must be a SHA or a link to a PR/commit"
                            " — every done task carries a commit, and a task whose"
                            " deliverable is a feedback artifact is not a task",
                        )

    if spec["id"] == "verify":
        independent = frontmatter.get("independent", "").strip().lower()
        verifier = frontmatter.get("verifier", "").strip()
        if strict and independent != "true":
            result.error(path, "the completed verification requires independent: true")
        if strict and not verifier:
            result.error(path, "verifier not specified")
        independence = sections.get("Verify Independence", [])
        if strict and independence:
            joined = section_text(independence)
            if re.search(r"\[[ ]\][^\n]*did not participate", joined):
                result.error(
                    path,
                    "independence is not confirmed: confirm the verifier did not participate in Build",
                )
            match = re.search(
                r"How is independence ensured[:：]\s*(.*)", joined
            )
            evidence = match.group(1).strip() if match else ""
            if not is_substantive(evidence, min_length=5):
                result.error(
                    path,
                    "describe how independence is ensured (separate session, agent, or human)",
                )

    if status == "complete" and "Step Gate" in sections:
        open_boxes = unchecked_items(sections["Step Gate"])
        if open_boxes:
            result.error(
                path,
                f"status: complete, but not all gate items are closed: {len(open_boxes)}",
            )

    if spec["id"] == "frame" and final and "Acceptance Criteria" in sections:
        open_criteria = unchecked_items(sections["Acceptance Criteria"])
        if open_criteria:
            result.error(
                path,
                f"in the final check not all acceptance criteria are marked: {len(open_criteria)}",
            )

    return frontmatter, rows


def collect_ids(rows_by_step: dict[str, dict[str, list[dict[str, str]]]]) -> set[str]:
    ids: set[str] = set()
    for rows in rows_by_step.values():
        for table in ("tasks", "decisions", "risks"):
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
        result.error(path, "ledger.md not found")
        return set(), {}, {}, {}
    text = path.read_text(encoding="utf-8")
    sections = parse_sections(text)
    ids: set[str] = set()
    decisions: dict[str, str] = {}
    statuses: dict[str, str] = {}
    step_by_id: dict[str, str] = {}
    for section, required in LEDGER_REQUIRED.items():
        if section not in sections:
            result.error(path, f"no section \"{section}\"")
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
                result.error(path, f"section \"{section}\", line {number}: no valid ID")
                continue
            item_id = f"{match.group(1)}-{match.group(2)}"
            if item_id in ids:
                result.error(path, f"duplicate ID {item_id}")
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
                    f"section \"{section}\", line {number}: invalid status \"{status}\"",
                )
            if section == "Decisions":
                decisions[item_id] = status
    return ids, decisions, statuses, step_by_id


def validate_waiver(result: Result, path: Path, change_dir: Path | None) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    for key in ("owner", "date", "reason", "decision"):
        if not frontmatter.get(key):
            result.error(path, f"waiver: field not filled \"{key}\"")
    date = frontmatter.get("date", "").strip()
    if date and not DATE_RE.match(date):
        result.error(path, "waiver: date must be in format YYYY-MM-DD")
    if not is_substantive(frontmatter.get("reason", "")):
        result.error(
            path,
            "waiver: reason must be substantive (no placeholders like <...>)",
        )
    decision = frontmatter.get("decision", "").strip()
    if decision and not DECISION_ID_RE.match(decision):
        result.error(path, "waiver: decision must reference a D-### decision")
    if frontmatter.get("status", "").lower() != "accepted":
        result.error(path, "waiver: status must be accepted")
    if frontmatter.get("behavior_change", "").strip().lower() != "false":
        result.error(path, "waiver: behavior_change: false required")
    if change_dir is not None:
        specs = change_dir / "specs"
        has_delta = specs.is_dir() and any(specs.rglob("*.md"))
        if has_delta:
            result.error(path, "waiver: cannot apply with changed specs/")
        elif (change_dir / ".openspec.yaml").is_file() or (change_dir / "proposal.md").is_file():
            # Real OpenSpec change: stock `openspec validate` needs a delta or the
            # `skip_specs: true` marker, so a waiver without it would fail stock.
            if not change_skip_specs(change_dir):
                result.error(
                    path,
                    "waiver: add `skip_specs: true` to .openspec.yaml, "
                    "otherwise `openspec validate` requires a spec delta",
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
                f"waiver: decision {decision} is not present in ledger.md",
            )
        elif decisions[decision] != "accepted":
            result.error(
                waiver_path,
                f"waiver: decision {decision} must be accepted in ledger.md",
            )
    if any(
        any((directory / spec["file"]).is_file() for spec in STEP_SPECS)
        for _, directory in iteration_dirs(feedback)
    ):
        result.error(
            waiver_path,
            "waiver cannot be combined with full-cycle steps"
            " — remove waiver or step artifacts",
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
            checked = change_checked_tasks(change_dir)
            if checked > 0:
                result.error(
                    feedback,
                    "process bypassed: in tasks.md there are closed tasks, but feedback/"
                    " not created — start from 00-frame.md",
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
            "feedback directory not found; create a cycle or feedback/waiver.md",
        )
        return

    if validate_waiver(result, feedback / "waiver.md", change_dir):
        _validate_waiver_ledger(result, feedback, final)
        result.warning(feedback, "change marked waiver: steps not checked")
        return

    ledger_ids, _, ledger_statuses, ledger_steps = validate_ledger(
        result, feedback / "ledger.md", final
    )
    iterations = iteration_dirs(feedback)
    if not iterations:
        flat = [feedback / spec["file"] for spec in STEP_SPECS if (feedback / spec["file"]).is_file()]
        if flat:
            iterations = [(1, feedback)]
        else:
            result.error(feedback, "no single iter-NN iteration")
            return

    all_step_ids: set[str] = set()
    input_ids: set[str] = set()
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
        for spec in STEP_SPECS:
            path = directory / spec["file"]
            if not path.is_file():
                if final or spec["id"] == "frame":
                    result.error(path, "mandatory step artifact missing")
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
            if spec["id"] != "frame" and status == "complete" and not step_input_ids:
                result.error(
                    path,
                    "\"Inputs Consumed\" does not reference any ID: the next step"
                    " must account for the previous open items",
                )
            if (
                change_dir is not None
                and "changes" in change_dir.parts
                and not is_archived(change_dir)
            ):
                validate_consumes(result, path, frontmatter, change_dir)
        statuses_by_iteration[iteration] = statuses
        validate_freshness(result, directory, change_dir)

        build = directory / "20-build.md"
        verify = directory / "30-verify.md"
        plan = directory / "10-plan.md"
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
                        "verification context (separate session/agent/human)",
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
                            "verification context (separate session/agent/human)",
                        )

        frame = directory / "00-frame.md"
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
            if change_dir is not None:
                validate_scenarios(result, verify, trace_rows, change_dir)

    for iteration, statuses in statuses_by_iteration.items():
        seen_incomplete = False
        for step, status, path in statuses:
            if status == "missing":
                seen_incomplete = True
                continue
            if status == "complete" and seen_incomplete:
                result.error(path, f"step {step} completed earlier than the previous")
            if status == "in_progress" and seen_incomplete:
                result.warning(path, f"step {step} started before the previous is done")
            if status != "complete":
                seen_incomplete = True
        if final:
            for step, status, path in statuses:
                if status != "complete":
                    result.error(path, f"in the final check step {step} is not complete")

    # Best known state of each step artifact across iterations: an ID is checked
    # against a step only once that step has a complete artifact.
    artifact_state: dict[str, str] = {}
    for statuses in statuses_by_iteration.values():
        for step, status, _ in statuses:
            if status == "complete":
                artifact_state[step] = "complete"
            elif status != "missing" and artifact_state.get(step) != "complete":
                artifact_state[step] = "incomplete"

    missing_in_ledger = sorted(all_step_ids - ledger_ids)
    missing_in_steps = sorted(ledger_ids - all_step_ids)
    for item in missing_in_ledger:
        result.error(feedback / "ledger.md", f"ID {item} exists in steps but is absent from ledger")
    for item in missing_in_steps:
        step = ledger_steps.get(item, "")
        if gate_step is not None and step in STEP_GATES and artifact_state.get(step) != "complete":
            # At a step gate, a plan may name future work. The ID is checked
            # once the step that owns it produces a complete artifact.
            result.warning(
                feedback / "ledger.md",
                f"ID {item} names step \"{step}\", which has no complete artifact"
                " yet — the ID will be checked once that step exists",
            )
        else:
            result.error(feedback / "ledger.md", f"ID {item} exists in ledger but is absent from steps")
    for item in sorted(input_ids - ledger_ids):
        result.error(
            feedback / "ledger.md",
            f"\"Inputs Consumed\" references {item}, which is not present in ledger",
        )

    validate_open_items(result, feedback, ledger_statuses, final)
    validate_tasks_reconciliation(result, feedback, change_dir, ledger_statuses, final)


STEP_ARTIFACT_RE = re.compile(r"feedback/iter-\d+/\d{2}-(frame|plan|build|verify|learn)\.md$")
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
        if not reference:
            continue
        normalized = normalize(reference)
        if normalized not in scenarios:
            result.error(
                verify_path,
                f"spec scenario not found in specs/: \"{reference}\"",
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
                " or close it with a status",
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
                "in tasks.md there are closed tasks but the Build step is not created",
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
            f"in the final check tasks.md contains unclosed tasks: {unchecked}",
        )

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
        for line in config.read_text(encoding="utf-8").splitlines():
            match = re.match(r"^store:\s*(\S+)\s*$", line)
            if match:
                return match.group(1)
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
        " --path <path to feedback> or remove store: from the config",
    )
    return True


def resolve_feedback(args: argparse.Namespace) -> list[tuple[Path, Path | None]]:
    if args.path:
        path = Path(args.path)
        change_dir = path.parent if path.name == "feedback" else None
        return [(path, change_dir)]
    root = Path(args.root)
    changes = root / "openspec" / "changes"
    if getattr(args, "archived_only", False):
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
            " (see .agents/skills/feedback-loop) or waiver.md for trivial",
        )
        return
    waiver_path = feedback / "waiver.md"
    if waiver_path.is_file():
        # Trivial path: the full cycle is not required; field errors are
        # reported by validate_waiver itself (naming the missing field).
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
            "apply requires a substantive proposal.md (problem and change)",
        )
    specs = change_dir / "specs"
    has_delta = specs.is_dir() and any(specs.rglob("*.md"))
    if not has_delta and not change_skip_specs(change_dir):
        result.error(
            change_dir / ".openspec.yaml",
            "apply requires specs/ with a delta or `skip_specs: true` in .openspec.yaml",
        )
    # The stock apply workflow follows tasks.md: a change without it gives the
    # agent nothing to implement and archives as "No tasks".
    tasks = change_dir / "tasks.md"
    parsed_tasks = parse_tasks_md(tasks)
    if parsed_tasks is None or sum(parsed_tasks) == 0:
        result.error(
            tasks,
            "apply requires tasks.md with at least one item `- [ ] T-001: …`"
            " — the stock apply works on it",
        )


def validate_gate_step(
    result: Result,
    feedback: Path,
    step: str,
    change_dir: Path | None,
) -> None:
    """Gate for a single step: all previous steps complete and this step complete."""
    validate_feedback(result, feedback, final=False, change_dir=change_dir, gate_step=step)
    if step not in STEP_GATES:
        return
    index = STEP_GATES.index(step)
    iterations = iteration_dirs(feedback)
    if not iterations:
        return
    _, latest = iterations[-1]
    path = latest / STEP_SPECS[index]["file"]
    if not path.is_file():
        result.error(path, f"gate {step}: step artifact missing")
        return
    status = parse_frontmatter(path.read_text(encoding="utf-8")).get("status", "").strip().lower()
    if status != "complete":
        result.error(path, f"gate {step}: the step is not complete (status: {status or 'missing'})")
    # Plan owns design.md: a completed 10-plan.md without it documents decisions
    # that nowhere exist, and the stock schema expects the artifact.
    if (
        step == "plan"
        and change_dir is not None
        and not is_archived(change_dir)
        and not (change_dir / "design.md").is_file()
    ):
        result.error(
            change_dir / "design.md",
            "gate plan requires design.md: it belongs to the Plan step"
            " (create it or declare a waiver for a trivial change)",
        )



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
        choices=[*STEP_GATES, "apply", "archive"],
        help=(
            "gate: frame|plan|build|verify|learn require a completed step and all "
            "earlier ones; apply requires a completed frame and valid inputs; "
            "archive is equivalent to --final"
        ),
    )
    args = parser.parse_args()

    if args.gate == "archive":
        args.final = True

    if getattr(args, "archived_only", False):
        # Archived cycles are historical data, but a half-finished archive is
        # still a broken cycle: check them in strict mode without dragging
        # active, in-progress changes into --final.
        args.final = True

    if args.gate in (*STEP_GATES, "apply"):
        if not args.change:
            parser.error(f"--gate {args.gate} requires --change")
        changes = Path(args.root) / "openspec" / "changes"
        change_dir = changes / args.change
        feedback = change_dir / "feedback"
        result = Result()
        print(f"Checking {args.gate} gate for {feedback}")
        if refuse_store_mode(result, Path(args.root)):
            for error in result.errors:
                print(f"error: {error}", file=sys.stderr)
            print(f"\n{len(result.errors)} error(s)")
            return 1
        if args.gate == "apply":
            validate_gate_apply(result, feedback, change_dir)
        else:
            validate_gate_step(result, feedback, args.gate, change_dir)
        for warning in result.warnings:
            print(f"warning: {warning}")
        for error in result.errors:
            print(f"error: {error}", file=sys.stderr)
        if result.errors:
            print(f"\n{len(result.errors)} error(s)")
            return 1
        print(f"OK: {args.gate} gate passed")
        return 0

    targets = resolve_feedback(args)

    if not args.path:
        store_result = Result()
        if refuse_store_mode(store_result, Path(args.root)):
            for error in store_result.errors:
                print(f"error: {error}", file=sys.stderr)
            print(f"\n{len(store_result.errors)} error(s)")
            return 1

    if not targets:
        print("No changes with feedback found.")
        return 0

    lenient = bool(args.all) and not args.final
    result = Result()
    for feedback, change_dir in targets:
        print(f"Checking {feedback}")
        validate_feedback(result, feedback, args.final, change_dir, lenient=lenient)

    for warning in result.warnings:
        print(f"warning: {warning}")
    for error in result.errors:
        print(f"error: {error}", file=sys.stderr)

    if result.errors:
        print(f"\n{len(result.errors)} error(s), {len(result.warnings)} warning(s)")
        return 1
    print(f"\nOK ({len(result.warnings)} warning(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
