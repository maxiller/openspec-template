from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "verify-feedback.py"

spec = importlib.util.spec_from_file_location("verify_feedback", MODULE_PATH)
assert spec and spec.loader
verify_feedback = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = verify_feedback
spec.loader.exec_module(verify_feedback)


class FeedbackValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.feedback = self.root / "feedback"
        shutil.copytree(ROOT / "examples" / "feedback", self.feedback)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def replace(self, relative: str, old: str, new: str) -> None:
        path = self.feedback / relative
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def validate(self, final: bool = True, change_dir: Path | None = None):
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(result, self.feedback, final, change_dir)
        return result

    def assert_error(self, result, fragment: str) -> None:
        self.assertTrue(
            any(fragment in error for error in result.errors),
            f"ожидалась ошибка «{fragment}», получено: {result.errors}",
        )

    def assert_warning(self, result, fragment: str) -> None:
        self.assertTrue(
            any(fragment in warning for warning in result.warnings),
            f"ожидалось предупреждение «{fragment}», получено: {result.warnings}",
        )

    def test_example_is_valid(self) -> None:
        result = self.validate()
        self.assertEqual(result.errors, [])

    def test_coverage_requires_each_criterion(self) -> None:
        self.replace(
            "iter-01/30-verify.md",
            "| AC-1 | Request reset creates a one-time token",
            "| AC-99 | Request reset creates a one-time token",
        )
        result = self.validate()
        self.assert_error(result, "критерий не прослеживается")
        self.assert_warning(result, "критерий вне frame")

    def test_build_author_is_required(self) -> None:
        self.replace("iter-01/20-build.md", "author: Developer\n", "")
        result = self.validate()
        self.assert_error(result, "не указан author")

    def test_self_verification_is_rejected(self) -> None:
        self.replace(
            "iter-01/30-verify.md",
            "verifier: Independent Tester",
            "verifier: Developer",
        )
        result = self.validate()
        self.assert_error(result, "верификатор совпадает с автором Build")

    def test_missing_ledger_id_is_rejected(self) -> None:
        self.replace("ledger.md", "| T-005 | 1 |", "| T-900 | 1 |")
        result = self.validate()
        self.assert_error(result, "ID T-005 есть в шагах")
        self.assert_error(result, "ID T-900 есть в ledger")

    def test_step_order_is_enforced(self) -> None:
        self.replace("iter-01/00-frame.md", "status: complete", "status: draft")
        result = self.validate(final=False)
        self.assert_error(result, "завершён раньше предыдущего")

    def write_waiver(self, remove_iterations: bool = True, **fields) -> None:
        if remove_iterations and (self.feedback / "iter-01").is_dir():
            shutil.rmtree(self.feedback / "iter-01")
        data = {
            "type": "waiver",
            "change": "docs-typo",
            "status": "accepted",
            "behavior_change": "false",
            "owner": "Product Owner",
            "date": "2026-11-25",
            "reason": "Исправлена опечатка в README без изменения поведения",
            "decision": "D-001",
        }
        data.update(fields)
        lines = ["---"]
        for key, value in data.items():
            if value is None:
                continue
            lines.append(f"{key}: {value}")
        lines.append("---")
        (self.feedback / "waiver.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_waiver_requires_behavior_change_false(self) -> None:
        self.write_waiver(behavior_change="true")
        result = self.validate()
        self.assert_error(result, "behavior_change: false")

    def test_waiver_rejects_changed_specs(self) -> None:
        self.write_waiver()
        change_dir = self.root / "change"
        (change_dir / "specs" / "auth").mkdir(parents=True)
        (change_dir / "specs" / "auth" / "spec.md").write_text("# Spec\n", encoding="utf-8")
        result = self.validate(change_dir=change_dir)
        self.assert_error(result, "нельзя применять при изменённых specs")

    def test_waiver_trivial_is_accepted(self) -> None:
        self.write_waiver()
        result = self.validate()
        self.assertEqual(result.errors, [])
        self.assertTrue(result.warnings)

    def test_waiver_requires_decision_reference(self) -> None:
        self.write_waiver(decision=None)
        result = self.validate()
        self.assert_error(result, "не заполнено поле «decision»")

    def test_waiver_reason_must_be_substantive(self) -> None:
        self.write_waiver(reason="<почему изменение не требует цикла>")
        result = self.validate()
        self.assert_error(result, "reason должен быть содержательным")

    def test_waiver_decision_must_exist_in_ledger(self) -> None:
        self.write_waiver(decision="D-999")
        result = self.validate()
        self.assert_error(result, "решение D-999 отсутствует в ledger")

    def test_waiver_decision_must_be_accepted(self) -> None:
        self.replace(
            "ledger.md",
            "| D-001 | 1 | TTL токена 15 минут | Ограничивает окно перебора | 5 и 60 минут | accepted |",
            "| D-001 | 1 | TTL токена 15 минут | Ограничивает окно перебора | 5 и 60 минут | proposed |",
        )
        self.write_waiver(decision="D-001")
        result = self.validate()
        self.assert_error(result, "решение D-001 должно быть accepted")

    def test_waiver_cannot_coexist_with_steps(self) -> None:
        self.write_waiver(remove_iterations=False)
        result = self.validate()
        self.assert_error(result, "waiver нельзя совмещать с шагами полного цикла")

    def test_unchecked_gate_is_rejected(self) -> None:
        self.replace(
            "iter-01/20-build.md",
            "- [x] Все задачи плана закрыты",
            "- [ ] Все задачи плана закрыты",
        )
        result = self.validate()
        self.assert_error(result, "не закрыты пункты гейта")

    def test_unchecked_criteria_is_rejected_on_final(self) -> None:
        self.replace(
            "iter-01/00-frame.md",
            "- [x] AC-1:",
            "- [ ] AC-1:",
        )
        result = self.validate(final=True)
        self.assert_error(result, "не все критерии приёмки отмечены")

    def test_unknown_input_id_is_rejected(self) -> None:
        self.replace(
            "iter-01/10-plan.md",
            "| T-001 | Критерии сброса |",
            "| T-999 | Критерии сброса |",
        )
        result = self.validate()
        self.assert_error(result, "«Учтённые входы» ссылается на T-999")

    def test_verify_independence_checkbox_and_evidence(self) -> None:
        self.replace(
            "iter-01/30-verify.md",
            "- [x] Верификатор не участвовал в Build этого изменения.",
            "- [ ] Верификатор не участвовал в Build этого изменения.",
        )
        result = self.validate()
        self.assert_error(result, "не отмечена независимость")

    def test_missing_feedback_is_warning_when_lenient(self) -> None:
        shutil.rmtree(self.feedback)
        change_dir = self.root / "openspec" / "changes" / "fresh"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text("- [ ] 1.1 Do it\n", encoding="utf-8")
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", False, change_dir, lenient=True
        )
        self.assertEqual(result.errors, [])
        self.assert_warning(result, "feedback-loop не начат")

    def test_started_change_without_feedback_is_bypass(self) -> None:
        shutil.rmtree(self.feedback)
        change_dir = self.root / "openspec" / "changes" / "bypassed"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text("- [x] 1.1 Done\n", encoding="utf-8")
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", False, change_dir, lenient=True
        )
        self.assert_error(result, "процесс обойдён")

    def test_completed_step_must_reference_an_input_id(self) -> None:
        self.replace(
            "iter-01/10-plan.md",
            "| T-001 | Критерии сброса | Перенесены в план проверки |\n"
            "| D-001 | TTL 15 минут | Реализуется в T-002 |\n"
            "| R-001 | Перебор токенов | Добавлен rate limit в T-003 |",
            "| — | Нет входов | — |",
        )
        result = self.validate()
        self.assert_error(result, "«Учтённые входы» не ссылается ни на один ID")

    def test_apply_gate_requires_completed_frame(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assertEqual(result.errors, [])

        self.replace("iter-01/00-frame.md", "status: complete", "status: draft")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assert_error(result, "frame не complete")

    def test_apply_gate_rejects_missing_feedback(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.root / "nope" / "feedback")
        self.assert_error(result, "feedback-loop не начат")

    def test_apply_gate_requires_delta_or_skip_specs(self) -> None:
        change_dir = self.root / "change"
        change_dir.mkdir()
        (change_dir / "proposal.md").write_text(
            "Проблема: пользователи не могут сбросить пароль.", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assert_error(result, "specs/ с дельтой или `skip_specs: true`")

        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\nskip_specs: true\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assertEqual(result.errors, [])

    def test_gate_step_requires_completed_step(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "build", None)
        self.assertEqual(result.errors, [])

        self.replace("iter-01/20-build.md", "status: complete", "status: draft")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "build", None)
        self.assert_error(result, "гейт build: шаг не complete")

    def test_gate_archive_matches_final(self) -> None:
        # Break a final-only invariant: lose one acceptance criterion.
        self.replace(
            "iter-01/30-verify.md",
            "| AC-1 | Request reset creates a one-time token",
            "| AC-99 | Request reset creates a one-time token",
        )
        base = [sys.executable, str(MODULE_PATH), "--path", str(self.feedback)]
        final = subprocess.run(base + ["--final"], capture_output=True, text=True)
        archive = subprocess.run(
            base + ["--gate", "archive"], capture_output=True, text=True
        )
        self.assertNotEqual(final.returncode, 0)
        self.assertEqual(archive.returncode, final.returncode)

    def test_placeholder_none_row_is_allowed(self) -> None:
        result = verify_feedback.Result()
        lines = [
            "| ID | Задача | Владелец | Статус |",
            "| --- | --- | --- | --- |",
            "| — | Нет задач | — | — |",
        ]
        rows = verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Задачи",
            lines,
            verify_feedback.TASKS_REQUIRED,
            True,
            primary="Задача",
        )
        self.assertEqual(rows, [])
        self.assertEqual(result.errors, [])

    def test_empty_table_without_none_row_is_error(self) -> None:
        result = verify_feedback.Result()
        lines = [
            "| ID | Задача | Владелец | Статус |",
            "| --- | --- | --- | --- |",
        ]
        verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Задачи",
            lines,
            verify_feedback.TASKS_REQUIRED,
            True,
            primary="Задача",
        )
        self.assert_error(result, "таблица пуста")

    def test_build_evidence_must_be_substantive(self) -> None:
        self.replace(
            "iter-01/20-build.md",
            "`pytest tests/auth/test_reset.py` — 6 passed",
            "OK",
        )
        result = self.validate()
        self.assert_error(result, "без содержательного доказательства")

    def test_build_commit_must_be_a_reference(self) -> None:
        self.replace("iter-01/20-build.md", "`a1b2c3d`", "sdelano")
        result = self.validate()
        self.assert_error(result, "должен быть SHA или ссылкой")

    def test_open_item_must_be_carried_into_learn(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_open_items(result, self.feedback, {"T-099": "open"}, True)
        self.assert_error(result, "открытый пункт T-099 потерян")

    def test_waiver_needs_skip_specs_for_real_change(self) -> None:
        self.write_waiver()
        change_dir = self.root / "change"
        change_dir.mkdir()
        (change_dir / "proposal.md").write_text(
            "Проблема: исправить опечатку в README.", encoding="utf-8"
        )
        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\n", encoding="utf-8"
        )
        result = self.validate(change_dir=change_dir)
        self.assert_error(result, "skip_specs: true")

        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\nskip_specs: true\n", encoding="utf-8"
        )
        result = self.validate(change_dir=change_dir)
        self.assertEqual(result.errors, [])



if __name__ == "__main__":
    unittest.main()
