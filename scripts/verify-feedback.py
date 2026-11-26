#!/usr/bin/env python3
"""Validate feedback-loop artifacts for OpenSpec changes.

Usage:
    python3 scripts/verify-feedback.py --change <change> [--root .] [--final]
    python3 scripts/verify-feedback.py --all [--root .]
    python3 scripts/verify-feedback.py --path examples/feedback --final

Exit code 0 when there are no errors. Warnings do not fail the run.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

STEP_SPECS = [
    {
        "id": "frame",
        "file": "00-frame.md",
        "role": "product-owner",
        "sections": [
            "Учтённые входы",
            "Задачи",
            "Решения",
            "Риски",
            "Критерии приёмки",
            "Гейт шага",
        ],
    },
    {
        "id": "plan",
        "file": "10-plan.md",
        "role": "developer",
        "sections": [
            "Учтённые входы",
            "Задачи",
            "Решения",
            "Риски",
            "План проверки",
            "Гейт шага",
        ],
    },
    {
        "id": "build",
        "file": "20-build.md",
        "role": "developer",
        "sections": [
            "Учтённые входы",
            "Задачи",
            "Решения",
            "Риски",
            "Доказательства",
            "Гейт шага",
        ],
    },
    {
        "id": "verify",
        "file": "30-verify.md",
        "role": "tester",
        "sections": [
            "Независимость проверки",
            "Учтённые входы",
            "Трассировка критериев",
            "Задачи",
            "Решения",
            "Риски",
            "Доказательства",
            "Гейт шага",
        ],
    },
    {
        "id": "learn",
        "file": "40-learn.md",
        "role": "product-owner",
        "sections": [
            "Учтённые входы",
            "Задачи",
            "Решения",
            "Риски",
            "Вход для следующего цикла",
            "Гейт шага",
        ],
    },
]

STEP_STATUSES = {"draft", "in_progress", "complete", "blocked"}
TASK_STATUSES = {"open", "in_progress", "done", "deferred", "cancelled"}
DECISION_STATUSES = {"proposed", "accepted", "superseded"}
RISK_STATUSES = {"open", "mitigated", "accepted", "closed"}
ID_RE = re.compile(r"\b([TDR])-(\d{3,})\b")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DECISION_ID_RE = re.compile(r"^D-\d{3,}$")
WAIVER_REASON_MIN_LENGTH = 20

TASKS_REQUIRED = {"ID", "Задача", "Владелец", "Статус"}
DECISIONS_REQUIRED = {"ID", "Решение", "Обоснование", "Альтернативы", "Статус"}
RISKS_REQUIRED = {"ID", "Риск", "Вероятность", "Влияние", "Смягчение", "Владелец", "Статус"}
INPUTS_REQUIRED = {"ID", "Что", "Как учтено"}
TRACE_REQUIRED = {"Критерий приёмки", "Проверка", "Результат", "Доказательство"}
LEDGER_REQUIRED = {
    "Задачи": {"ID", "Владелец", "Статус"},
    "Решения": {"ID", "Обоснование", "Альтернативы", "Статус"},
    "Риски": {"ID", "Риск", "Вероятность", "Влияние", "Смягчение", "Владелец", "Статус"},
}


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where: Path | str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warning(self, where: Path | str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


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


def extract_criteria(path: Path) -> list[str]:
    sections = parse_sections(path.read_text(encoding="utf-8"))
    criteria: list[str] = []
    for line in sections.get("Критерии приёмки", []):
        match = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+\[[ xX]\]\s+(.+?)\s*$", line)
        if match:
            criteria.append(match.group(1).strip())
    return criteria


def validate_coverage(
    result: Result,
    frame_path: Path,
    verify_path: Path,
    criteria: list[str],
    trace_rows: list[dict[str, str]],
) -> None:
    if not criteria:
        result.error(frame_path, "в frame нет критериев приёмки")
        return
    trace = [normalize(row.get("Критерий приёмки", "")) for row in trace_rows]
    trace_set = {item for item in trace if item}
    for criterion in criteria:
        if normalize(criterion) not in trace_set:
            result.error(
                verify_path,
                f"критерий не прослеживается в verify: «{criterion}»",
            )
    frame_set = {normalize(criterion) for criterion in criteria}
    for row in trace_rows:
        value = row.get("Критерий приёмки", "")
        normalized = normalize(value)
        if normalized and normalized not in frame_set:
            result.warning(verify_path, f"в трассировке критерий вне frame: «{value}»")


def table_cells(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def parse_table(lines: list[str]) -> tuple[list[str], list[list[str]]] | None:
    raw = [line for line in lines if line.strip().startswith("|")]
    if len(raw) < 2:
        return None
    header = table_cells(raw[0])
    rows: list[list[str]] = []
    for line in raw[1:]:
        cells = table_cells(line)
        if is_separator(cells):
            continue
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
) -> list[dict[str, str]]:
    parsed = parse_table(lines)
    if parsed is None:
        result.error(where, f"секция «{section}»: таблица не найдена")
        return []
    header, rows = parsed
    missing = required - set(header)
    if missing:
        result.error(
            where,
            f"секция «{section}»: нет колонок {', '.join(sorted(missing))}",
        )
    index = {name: header.index(name) for name in required if name in header}
    data_rows = non_empty_rows(rows)
    if require_rows and strict and not data_rows:
        result.error(where, f"секция «{section}»: таблица пуста")
    parsed_rows: list[dict[str, str]] = []
    for number, row in enumerate(data_rows, start=1):
        values = {name: row_value(row, index.get(name)) for name in required}
        parsed_rows.append(values)
        if strict:
            for name, value in values.items():
                if not value:
                    result.error(
                        where,
                        f"секция «{section}», строка {number}: пустое поле «{name}»",
                    )
    return parsed_rows


def validate_status(
    result: Result,
    where: Path,
    section: str,
    rows: list[dict[str, str]],
    allowed: set[str],
) -> None:
    for number, row in enumerate(rows, start=1):
        status = row.get("Статус", "").strip().lower()
        if status and status not in allowed:
            result.error(
                where,
                f"секция «{section}», строка {number}: недопустимый статус «{status}»",
            )


def validate_step(
    result: Result,
    path: Path,
    spec: dict,
    final: bool,
    iteration: int | None,
) -> tuple[dict[str, str], dict[str, list[dict[str, str]]]]:
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    if not frontmatter:
        result.error(path, "нет YAML frontmatter")
    sections = parse_sections(text)

    status = frontmatter.get("status", "").strip().lower()
    if status not in STEP_STATUSES:
        result.error(path, f"недопустимый или отсутствующий status: «{status}»")
    role = frontmatter.get("role", "").strip()
    if role != spec["role"]:
        result.error(path, f"role должна быть «{spec['role']}», указано «{role}»")
    step_id = frontmatter.get("step", "").strip()
    if step_id != spec["id"]:
        result.error(path, f"step должна быть «{spec['id']}», указано «{step_id}»")
    if iteration is not None:
        fm_iteration = frontmatter.get("iteration", "").strip()
        if not fm_iteration and final:
            result.error(path, "не указана iteration")
        if fm_iteration and fm_iteration != str(iteration):
            result.error(
                path,
                f"iteration должна быть «{iteration}», указано «{fm_iteration}»",
            )

    for section in spec["sections"]:
        if section not in sections:
            result.error(path, f"нет обязательной секции «{section}»")

    strict = final or status == "complete"
    rows: dict[str, list[dict[str, str]]] = {}

    if spec["id"] == "build" and strict:
        author = frontmatter.get("author", "").strip()
        if not author:
            result.error(path, "не указан author (автор Build)")

    if "Учтённые входы" in sections:
        rows["inputs"] = validate_table(
            result,
            path,
            "Учтённые входы",
            sections["Учтённые входы"],
            INPUTS_REQUIRED,
            strict,
            require_rows=spec["id"] != "frame",
        )
    if "Задачи" in sections:
        rows["tasks"] = validate_table(
            result, path, "Задачи", sections["Задачи"], TASKS_REQUIRED, strict
        )
        validate_status(result, path, "Задачи", rows["tasks"], TASK_STATUSES)
    if "Решения" in sections:
        rows["decisions"] = validate_table(
            result, path, "Решения", sections["Решения"], DECISIONS_REQUIRED, strict
        )
        validate_status(result, path, "Решения", rows["decisions"], DECISION_STATUSES)
    if "Риски" in sections:
        rows["risks"] = validate_table(
            result, path, "Риски", sections["Риски"], RISKS_REQUIRED, strict
        )
        validate_status(result, path, "Риски", rows["risks"], RISK_STATUSES)

    if spec["id"] == "verify" and "Трассировка критериев" in sections:
        trace = validate_table(
            result,
            path,
            "Трассировка критериев",
            sections["Трассировка критериев"],
            TRACE_REQUIRED,
            strict,
        )
        rows["trace"] = trace

    if spec["id"] == "build" and "Задачи" in sections:
        parsed = parse_table(sections["Задачи"])
        if parsed is None:
            result.error(path, "секция «Задачи»: таблица не найдена")
        else:
            header, raw_rows = parsed
            for column in ("Доказательство", "Commit"):
                if column not in header:
                    result.error(path, f"секция «Задачи»: нет колонки «{column}»")
            if "Доказательство" in header and "Commit" in header and "Статус" in header:
                evidence_index = header.index("Доказательство")
                commit_index = header.index("Commit")
                status_index = header.index("Статус")
                for row in raw_rows:
                    if row_value(row, status_index).lower() == "done":
                        if not row_value(row, evidence_index):
                            result.error(path, "задача done без доказательства")
                        if not row_value(row, commit_index):
                            result.error(path, "задача done без коммита")

    if spec["id"] == "verify":
        independent = frontmatter.get("independent", "").strip().lower()
        verifier = frontmatter.get("verifier", "").strip()
        if strict and independent != "true":
            result.error(path, "для завершённой проверки требуется independent: true")
        if strict and not verifier:
            result.error(path, "не указан verifier")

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
    value = text.strip()
    if len(value) < min_length:
        return False
    if "<" in value or ">" in value:
        return False
    if value.lower() in {"todo", "tbd", "n/a", "na", "-", "—"}:
        return False
    return True


def validate_ledger(
    result: Result, path: Path, final: bool
) -> tuple[set[str], dict[str, str]]:
    if not path.is_file():
        result.error(path, "ledger.md не найден")
        return set(), {}
    text = path.read_text(encoding="utf-8")
    sections = parse_sections(text)
    ids: set[str] = set()
    decisions: dict[str, str] = {}
    for section, required in LEDGER_REQUIRED.items():
        if section not in sections:
            result.error(path, f"нет секции «{section}»")
            continue
        rows = validate_table(result, path, section, sections[section], required, final)
        for number, row in enumerate(rows, start=1):
            match = ID_RE.search(row.get("ID", ""))
            if not match:
                result.error(path, f"секция «{section}», строка {number}: нет корректного ID")
                continue
            item_id = f"{match.group(1)}-{match.group(2)}"
            if item_id in ids:
                result.error(path, f"дубликат ID {item_id}")
            ids.add(item_id)
            status = row.get("Статус", "").lower()
            allowed = {
                "Задачи": TASK_STATUSES,
                "Решения": DECISION_STATUSES,
                "Риски": RISK_STATUSES,
            }[section]
            if status and status not in allowed:
                result.error(
                    path,
                    f"секция «{section}», строка {number}: недопустимый статус «{status}»",
                )
            if section == "Решения":
                decisions[item_id] = status
    return ids, decisions


def validate_waiver(result: Result, path: Path, change_dir: Path | None) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    frontmatter = parse_frontmatter(text)
    for key in ("owner", "date", "reason", "decision"):
        if not frontmatter.get(key):
            result.error(path, f"waiver: не заполнено поле «{key}»")
    date = frontmatter.get("date", "").strip()
    if date and not DATE_RE.match(date):
        result.error(path, "waiver: date должен быть в формате YYYY-MM-DD")
    if not is_substantive(frontmatter.get("reason", "")):
        result.error(
            path,
            "waiver: reason должен быть содержательным (без заглушек вида <...>)",
        )
    decision = frontmatter.get("decision", "").strip()
    if decision and not DECISION_ID_RE.match(decision):
        result.error(path, "waiver: decision должен ссылаться на решение вида D-###")
    if frontmatter.get("status", "").lower() != "accepted":
        result.error(path, "waiver: status должен быть accepted")
    if frontmatter.get("behavior_change", "").strip().lower() != "false":
        result.error(path, "waiver: требуется behavior_change: false")
    if change_dir is not None:
        specs = change_dir / "specs"
        if specs.is_dir() and any(specs.rglob("*.md")):
            result.error(path, "waiver: нельзя применять при изменённых specs/")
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
    _, decisions = validate_ledger(result, feedback / "ledger.md", final)
    decision = frontmatter.get("decision", "").strip()
    if decision and DECISION_ID_RE.match(decision):
        if decision not in decisions:
            result.error(
                waiver_path,
                f"waiver: решение {decision} отсутствует в ledger.md",
            )
        elif decisions[decision] != "accepted":
            result.error(
                waiver_path,
                f"waiver: решение {decision} должно быть accepted в ledger.md",
            )
    if any(
        any((directory / spec["file"]).is_file() for spec in STEP_SPECS)
        for _, directory in iteration_dirs(feedback)
    ):
        result.error(
            waiver_path,
            "waiver нельзя совмещать с шагами полного цикла"
            " — уберите waiver или артефакты шагов",
        )


def validate_feedback(
    result: Result,
    feedback: Path,
    final: bool,
    change_dir: Path | None = None,
) -> None:
    if not feedback.is_dir():
        result.error(
            feedback,
            "каталог feedback не найден; создайте цикл или feedback/waiver.md",
        )
        return

    if validate_waiver(result, feedback / "waiver.md", change_dir):
        _validate_waiver_ledger(result, feedback, final)
        result.warning(feedback, "изменение помечено waiver: шаги не проверяются")
        return

    ledger_ids, _ = validate_ledger(result, feedback / "ledger.md", final)
    iterations = iteration_dirs(feedback)
    if not iterations:
        flat = [feedback / spec["file"] for spec in STEP_SPECS if (feedback / spec["file"]).is_file()]
        if flat:
            iterations = [(1, feedback)]
        elif final:
            result.error(feedback, "нет ни одной итерации iter-NN")
            return
        else:
            result.error(feedback, "нет ни одной итерации iter-NN")
            return

    all_step_ids: set[str] = set()
    statuses_by_iteration: dict[int, list[tuple[str, str, Path]]] = {}
    for iteration, directory in iterations:
        statuses: list[tuple[str, str, Path]] = []
        rows_by_step: dict[str, dict[str, list[dict[str, str]]]] = {}
        for spec in STEP_SPECS:
            path = directory / spec["file"]
            if not path.is_file():
                if final or spec["id"] == "frame":
                    result.error(path, "обязательный артефакт шага отсутствует")
                else:
                    result.warning(path, "артефакт шага ещё не создан")
                statuses.append((spec["id"], "missing", path))
                continue
            frontmatter, rows = validate_step(result, path, spec, final, iteration)
            rows_by_step[spec["id"]] = rows
            statuses.append((spec["id"], frontmatter.get("status", "").lower(), path))
            all_step_ids.update(collect_ids({spec["id"]: rows}))
        statuses_by_iteration[iteration] = statuses

        build = directory / "20-build.md"
        verify = directory / "30-verify.md"
        if build.is_file() and verify.is_file():
            author = parse_frontmatter(build.read_text(encoding="utf-8")).get("author", "").strip()
            verifier = parse_frontmatter(verify.read_text(encoding="utf-8")).get("verifier", "").strip()
            if author and verifier and author == verifier:
                result.error(
                    verify,
                    "верификатор совпадает с автором Build; проверка не независима",
                )

        frame = directory / "00-frame.md"
        status_by_id = {step: status for step, status, _ in statuses}
        if frame.is_file() and verify.is_file() and (
            final or status_by_id.get("verify") == "complete"
        ):
            validate_coverage(
                result,
                frame,
                verify,
                extract_criteria(frame),
                rows_by_step.get("verify", {}).get("trace", []),
            )

    for iteration, statuses in statuses_by_iteration.items():
        seen_incomplete = False
        for step, status, path in statuses:
            if status == "missing":
                seen_incomplete = True
                continue
            if status == "complete" and seen_incomplete:
                result.error(path, f"шаг {step} завершён раньше предыдущего")
            if status != "complete":
                seen_incomplete = True
        if final:
            for step, status, path in statuses:
                if status != "complete":
                    result.error(path, f"в финальной проверке шаг {step} не complete")

    missing_in_ledger = sorted(all_step_ids - ledger_ids)
    missing_in_steps = sorted(ledger_ids - all_step_ids)
    for item in missing_in_ledger:
        result.error(feedback / "ledger.md", f"ID {item} есть в шагах, но отсутствует в ledger")
    for item in missing_in_steps:
        result.error(feedback / "ledger.md", f"ID {item} есть в ledger, но отсутствует в шагах")


def archived_feedback_dirs(changes: Path) -> list[tuple[Path, Path]]:
    archive = changes / "archive"
    if not archive.is_dir():
        return []
    return [
        (feedback, feedback.parent)
        for feedback in sorted(archive.rglob("feedback"))
        if feedback.is_dir()
    ]


def resolve_feedback(args: argparse.Namespace) -> list[tuple[Path, Path | None]]:
    if args.path:
        path = Path(args.path)
        change_dir = path.parent if path.name == "feedback" else None
        return [(path, change_dir)]
    root = Path(args.root)
    changes = root / "openspec" / "changes"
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
    raise SystemExit("укажите --change, --all или --path")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate feedback-loop artifacts")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--change", help="имя изменения в openspec/changes")
    target.add_argument("--all", action="store_true", help="все активные изменения")
    target.add_argument("--path", help="путь к каталогу feedback")
    parser.add_argument("--root", default=".", help="корень проекта")
    parser.add_argument("--final", action="store_true", help="финальная проверка перед архивом")
    parser.add_argument(
        "--include-archive",
        action="store_true",
        help="с --all также проверять архивные изменения",
    )
    args = parser.parse_args()

    targets = resolve_feedback(args)
    if not targets:
        print("No changes with feedback found.")
        return 0

    result = Result()
    for feedback, change_dir in targets:
        print(f"Checking {feedback}")
        validate_feedback(result, feedback, args.final, change_dir)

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
