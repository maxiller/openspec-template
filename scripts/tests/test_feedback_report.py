from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "feedback-report.py"

spec = importlib.util.spec_from_file_location("feedback_report", MODULE_PATH)
assert spec and spec.loader
feedback_report = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = feedback_report
spec.loader.exec_module(feedback_report)


class FeedbackReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.feedback = self.root / "feedback"
        shutil.copytree(ROOT / "examples" / "feedback", self.feedback)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_example_metrics(self) -> None:
        data = feedback_report.analyze(self.feedback)
        self.assertEqual(data["mode"], "cycle")
        self.assertTrue(data["validator_passed"])
        self.assertEqual(data["steps_complete"], data["steps_total"])
        self.assertEqual(data["criteria_traced"], data["criteria_total"])
        self.assertEqual(data["evidence_reproducible"], data["evidence_done"])
        self.assertEqual(data["self_verifications"], 0)
        self.assertEqual(data["time_to_verify_days"], 0)

    def test_self_verification_detected(self) -> None:
        # The report keeps counting self-verifications as a review signal even
        # when the validator only warns (D-008): here the separate context is
        # documented, so the validator passes but the metric stays visible.
        path = self.feedback / "iter-01" / "30-verify.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "verifier: Independent Tester", "verifier: Developer"
            ),
            encoding="utf-8",
        )
        data = feedback_report.analyze(self.feedback)
        self.assertEqual(data["self_verifications"], 1)
        self.assertTrue(data["validator_passed"])

    def test_self_verification_without_context_fails_validator(self) -> None:
        path = self.feedback / "iter-01" / "30-verify.md"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            "verifier: Independent Tester", "verifier: Developer"
        ).replace("- Как обеспечена независимость: отдельная сессия.\n", "")
        path.write_text(text, encoding="utf-8")
        data = feedback_report.analyze(self.feedback)
        self.assertEqual(data["self_verifications"], 1)
        self.assertFalse(data["validator_passed"])

    def test_waiver_mode(self) -> None:
        shutil.rmtree(self.feedback / "iter-01")
        (self.feedback / "waiver.md").write_text(
            "---\n"
            "type: waiver\n"
            "change: docs-typo\n"
            "status: accepted\n"
            "behavior_change: false\n"
            "owner: Product Owner\n"
            "date: 2026-11-25\n"
            "decision: D-001\n"
            "reason: Исправлена опечатка в README без изменения поведения\n"
            "---\n",
            encoding="utf-8",
        )
        data = feedback_report.analyze(self.feedback)
        self.assertEqual(data["mode"], "waiver")
        self.assertTrue(data["validator_passed"])

    def test_summary_rates(self) -> None:
        changes = [
            {
                "mode": "cycle",
                "validator_passed": True,
                "self_verifications": 0,
                "criteria_total": 4,
                "criteria_traced": 3,
                "evidence_done": 2,
                "evidence_reproducible": 2,
                "tasks_open": 1,
                "risks_open": 1,
                "time_to_verify_days": 2,
            },
            {
                "mode": "waiver",
                "validator_passed": False,
                "self_verifications": 1,
                "criteria_total": 0,
                "criteria_traced": 0,
                "evidence_done": 0,
                "evidence_reproducible": 0,
                "tasks_open": 0,
                "risks_open": 2,
                "time_to_verify_days": None,
            },
        ]
        summary = feedback_report.summarize(changes)
        self.assertEqual(summary["changes"], 2)
        self.assertEqual(summary["waivers"], 1)
        self.assertEqual(summary["waiver_rate"], 0.5)
        self.assertEqual(summary["validator_pass_rate"], 0.5)
        self.assertEqual(summary["self_verifications"], 1)
        self.assertEqual(summary["traceability_rate"], 0.75)
        self.assertEqual(summary["evidence_rate"], 1.0)
        self.assertEqual(summary["tasks_open"], 1)
        self.assertEqual(summary["risks_open"], 3)
        self.assertEqual(summary["time_to_verify_avg"], 2.0)


if __name__ == "__main__":
    unittest.main()
