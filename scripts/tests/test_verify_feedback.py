from __future__ import annotations

import importlib.util
import shutil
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
            "При запросе сброса для существующего email создаётся одноразовый токен.",
            "Выдуманный критерий",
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


if __name__ == "__main__":
    unittest.main()
