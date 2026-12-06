from __future__ import annotations

import importlib.util
import re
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

    def validate_change(self, change_dir: Path, final: bool = True):
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", final, change_dir
        )
        return result

    def assert_error(self, result, fragment: str) -> None:
        self.assertTrue(
            any(fragment in error for error in result.errors),
            f"expected an error \"{fragment}\", got: {result.errors}",
        )

    def assert_warning(self, result, fragment: str) -> None:
        self.assertTrue(
            any(fragment in warning for warning in result.warnings),
            f"expected a warning \"{fragment}\", got: {result.warnings}",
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
        self.assert_error(result, "criterion is not traced")
        self.assert_warning(result, "criterion outside frame")

    def test_build_author_is_required(self) -> None:
        self.replace("iter-01/20-build.md", "author: Developer\n", "")
        result = self.validate()
        self.assert_error(result, "author not specified")

    def test_self_verification_is_rejected(self) -> None:
        # Without a described separate context, matching author/verifier is an
        # error (the example's independence description is removed first).
        self.replace(
            "iter-01/30-verify.md",
            "- How is independence ensured: separate session.\n",
            "",
        )
        self.replace(
            "iter-01/30-verify.md",
            "verifier: Independent Tester",
            "verifier: Developer",
        )
        result = self.validate()
        self.assert_error(result, "verifier matches the Build author")

    def test_self_verification_with_context_is_warning(self) -> None:
        # The same tool verifying its own build from a separate, described
        # context is a warning, not an error (D-008 / AC-12).
        self.replace(
            "iter-01/30-verify.md",
            "verifier: Independent Tester",
            "verifier: Developer",
        )
        result = self.validate()
        self.assertEqual(result.errors, [])
        self.assert_warning(result, "compensated by describing")

    def test_missing_ledger_id_is_rejected(self) -> None:
        self.replace("ledger.md", "| T-005 | 1 |", "| T-900 | 1 |")
        result = self.validate()
        self.assert_error(result, "ID T-005 exists in steps")
        self.assert_error(result, "ID T-900 exists in ledger")

    def test_step_order_is_enforced(self) -> None:
        self.replace("iter-01/00-frame.md", "status: complete", "status: draft")
        result = self.validate(final=False)
        self.assert_error(result, "completed earlier than the previous")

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
            "reason": "Fixed a typo in README without changing behavior",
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
        self.assert_error(result, "cannot apply with changed specs")

    def test_archived_only_selects_archived_cycles(self) -> None:
        # archive-check must not drag active cycles into --final.
        changes = self.root / "openspec" / "changes"
        active = changes / "active" / "feedback"
        archived = changes / "archive" / "2026-01-01-done" / "feedback"
        active.mkdir(parents=True)
        archived.mkdir(parents=True)
        args = type(
            "Args",
            (),
            {
                "path": None,
                "root": str(self.root),
                "change": None,
                "all": False,
                "include_archive": False,
                "archived_only": True,
            },
        )()
        targets = verify_feedback.resolve_feedback(args)
        self.assertEqual([feedback for feedback, _ in targets], [archived])

    def test_declared_store_is_reported(self) -> None:
        # F13: the validator only knows repo-local openspec/changes.
        root = self.root / "project"
        (root / "openspec").mkdir(parents=True)
        (root / "openspec" / "config.yaml").write_text(
            "schema: spec-driven\nstore: shared\n", encoding="utf-8"
        )
        self.assertEqual(verify_feedback.declared_store(root), "shared")
        result = verify_feedback.Result()
        self.assertTrue(verify_feedback.refuse_store_mode(result, root))
        self.assert_error(result, "declares store \"shared\"")

    def test_no_store_declaration_passes(self) -> None:
        root = self.root / "project"
        (root / "openspec").mkdir(parents=True)
        (root / "openspec" / "config.yaml").write_text(
            "schema: spec-driven\ncontext: |\n  store: not-a-declaration\n",
            encoding="utf-8",
        )
        self.assertIsNone(verify_feedback.declared_store(root))
        result = verify_feedback.Result()
        self.assertFalse(verify_feedback.refuse_store_mode(result, root))
        self.assertEqual(result.errors, [])

    def test_consumes_distinguishes_missing_step_artifact(self) -> None:
        # F12: two causes, two messages.
        change_dir = self.root / "change"
        change_dir.mkdir()
        artifact = change_dir / "10-plan.md"
        artifact.write_text(
            "---\nstep: plan\nconsumes:\n"
            "  - feedback/iter-01/21-build.md\n"
            "  - nowhere/lost.md\n---\n",
            encoding="utf-8",
        )
        result = verify_feedback.Result()
        verify_feedback.validate_consumes(
            result, artifact, {}, change_dir
        )
        messages = "\n".join(result.warnings)
        self.assertIn("a step artifact not yet created", messages)
        self.assertIn("does not resolve in this change", messages)
        self.assertNotIn("become stale after archive", messages)

    def test_commit_ref_rejects_hex_substring(self) -> None:
        # F14: a hex-looking fragment inside a sentence is not a reference.
        self.assertFalse(verify_feedback.is_commit_ref("no commit 1234567"))
        self.assertTrue(verify_feedback.is_commit_ref("7cece4d"))
        self.assertTrue(verify_feedback.is_commit_ref("#42"))
        self.assertTrue(
            verify_feedback.is_commit_ref("https://github.com/o/r/pull/7")
        )
        self.assertFalse(verify_feedback.is_commit_ref("abc"))

    def test_waiver_ledger_template_rows_do_not_warn(self) -> None:
        # F14: a trivial change may keep unfilled ledger template rows.
        self.write_waiver()
        template = (
            ROOT / ".agents" / "skills" / "feedback-loop" / "templates" / "ledger.md"
        ).read_text(encoding="utf-8")
        template = template.replace(
            "| D-001 | 1 |  |  |  | proposed |  |  |  |",
            "| D-001 | 1 | waiver | typo | full cycle | accepted"
            " | frame | 2026-11-25 |  |",
        )
        (self.feedback / "ledger.md").write_text(template, encoding="utf-8")
        result = self.validate()
        self.assertEqual(result.errors, [])
        placeholder_noise = [
            warning for warning in result.warnings if "ID without description" in warning
        ]
        self.assertEqual(placeholder_noise, [])

    def test_waiver_trivial_is_accepted(self) -> None:
        self.write_waiver()
        result = self.validate()
        self.assertEqual(result.errors, [])
        self.assertTrue(result.warnings)

    def test_waiver_requires_decision_reference(self) -> None:
        self.write_waiver(decision=None)
        result = self.validate()
        self.assert_error(result, "field not filled \"decision\"")

    def test_waiver_reason_must_be_substantive(self) -> None:
        self.write_waiver(reason="<why the change does not need a cycle>")
        result = self.validate()
        self.assert_error(result, "reason must be substantive")

    def test_waiver_decision_must_exist_in_ledger(self) -> None:
        self.write_waiver(decision="D-999")
        result = self.validate()
        self.assert_error(result, "decision D-999 is not present in ledger")

    def test_waiver_decision_must_be_accepted(self) -> None:
        self.replace(
            "ledger.md",
            "| D-001 | 1 | Token TTL 15 minutes | Limits the brute-force window | 5 and 60 minutes | accepted |",
            "| D-001 | 1 | Token TTL 15 minutes | Limits the brute-force window | 5 and 60 minutes | proposed |",
        )
        self.write_waiver(decision="D-001")
        result = self.validate()
        self.assert_error(result, "decision D-001 must be accepted")

    def test_waiver_cannot_coexist_with_steps(self) -> None:
        self.write_waiver(remove_iterations=False)
        result = self.validate()
        self.assert_error(result, "waiver cannot be combined with full-cycle steps")

    def test_unchecked_gate_is_rejected(self) -> None:
        self.replace(
            "iter-01/20-build.md",
            "- [x] All plan tasks are closed",
            "- [ ] All plan tasks are closed",
        )
        result = self.validate()
        self.assert_error(result, "not all gate items are closed")

    def test_unchecked_criteria_is_rejected_on_final(self) -> None:
        self.replace(
            "iter-01/00-frame.md",
            "- [x] AC-1:",
            "- [ ] AC-1:",
        )
        result = self.validate(final=True)
        self.assert_error(result, "not all acceptance criteria are marked")

    def test_unknown_input_id_is_rejected(self) -> None:
        self.replace(
            "iter-01/10-plan.md",
            "| T-001 | Reset criteria |",
            "| T-999 | Reset criteria |",
        )
        result = self.validate()
        self.assert_error(result, "\"Inputs Consumed\" references T-999")

    def test_verify_independence_checkbox_and_evidence(self) -> None:
        self.replace(
            "iter-01/30-verify.md",
            "- [x] The verifier did not participate in this Build of the change.",
            "- [ ] The verifier did not participate in this Build of the change.",
        )
        result = self.validate()
        self.assert_error(result, "independence is not confirmed")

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
        self.assert_warning(result, "feedback-loop not started")

    def test_started_change_without_feedback_is_bypass(self) -> None:
        shutil.rmtree(self.feedback)
        change_dir = self.root / "openspec" / "changes" / "bypassed"
        change_dir.mkdir(parents=True)
        (change_dir / "tasks.md").write_text("- [x] 1.1 Done\n", encoding="utf-8")
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", False, change_dir, lenient=True
        )
        self.assert_error(result, "process bypassed")

    def test_completed_step_must_reference_an_input_id(self) -> None:
        self.replace(
            "iter-01/10-plan.md",
            "| T-001 | Reset criteria | Carried into the test plan |\n"
            "| D-001 | TTL 15 minutes | Implemented in T-002 |\n"
            "| R-001 | Token brute force | Rate limit added in T-003 |",
            "| — | No inputs | — |",
        )
        result = self.validate()
        self.assert_error(result, "\"Inputs Consumed\" does not reference any ID")

    def test_apply_gate_accepts_valid_waiver_without_cycle(self) -> None:
        # AC-1: a valid trivial waiver passes the apply gate with no
        # 00-frame.md and no iteration directory at all.
        self.write_waiver()
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assertEqual(result.errors, [])

    def test_apply_gate_waiver_names_missing_field(self) -> None:
        # AC-2: an unfilled waiver fails the apply gate naming the field.
        self.write_waiver(owner=None)
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assert_error(result, "waiver: field not filled \"owner\"")

    def test_apply_gate_checks_ledger_structure(self) -> None:
        # AC-11: a ledger without a required section fails the apply gate
        # with the section named.
        text = (self.feedback / "ledger.md").read_text(encoding="utf-8")
        (self.feedback / "ledger.md").write_text(
            text.split("## Risks")[0], encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assert_error(result, "no section \"Risks\"")

    def test_apply_gate_waiver_branch_checks_ledger_structure(self) -> None:
        # AC-11 on the waiver branch: _validate_waiver_ledger runs the same
        # ledger validation.
        self.write_waiver()
        text = (self.feedback / "ledger.md").read_text(encoding="utf-8")
        (self.feedback / "ledger.md").write_text(
            text.split("## Risks")[0], encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assert_error(result, "no section \"Risks\"")

    def test_apply_gate_requires_completed_frame(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        self.assertEqual(result.errors, [])

        self.replace("iter-01/00-frame.md", "status: complete", "status: draft")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback)
        # GAP-2: apply runs the full frame gate, so it reports both the
        # incomplete frame and the downstream order violations it causes.
        self.assert_error(result, "gate frame: the step is not complete")
        self.assert_error(result, "step plan completed earlier than the previous")

    def test_apply_gate_rejects_missing_feedback(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.root / "nope" / "feedback")
        self.assert_error(result, "feedback-loop not started")

    def test_apply_gate_requires_delta_or_skip_specs(self) -> None:
        change_dir = self.root / "change"
        change_dir.mkdir()
        (change_dir / "proposal.md").write_text(
            "Problem: users cannot reset their password.", encoding="utf-8"
        )
        (change_dir / "tasks.md").write_text(
            "- [ ] T-001: add password reset\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assert_error(result, "specs/ with a delta or `skip_specs: true`")

        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\nskip_specs: true\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assertEqual(result.errors, [])

    def test_apply_gate_requires_tasks(self) -> None:
        # F5: the stock apply workflow follows tasks.md, so apply needs it.
        change_dir = self.root / "change"
        change_dir.mkdir()
        (change_dir / "proposal.md").write_text(
            "Problem: users cannot reset their password.", encoding="utf-8"
        )
        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\nskip_specs: true\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assert_error(result, "apply requires tasks.md")

        (change_dir / "tasks.md").write_text(
            "## 1. Implementation\n\n- [ ] T-001: add password reset\n",
            encoding="utf-8",
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(result, self.feedback, change_dir)
        self.assertEqual(result.errors, [])

    def test_plan_gate_requires_design(self) -> None:
        # F5: design.md belongs to the Plan step and must exist for its gate.
        change_dir = self.root / "changes" / "demo"
        change_dir.mkdir(parents=True)
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "plan", change_dir)
        self.assert_error(result, "gate plan requires design.md")

        (change_dir / "design.md").write_text(
            "# Design\n\nSolution: server-side validation.\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "plan", change_dir)
        self.assertNotIn(
            "design.md",
            "\n".join(result.errors),
        )

    def test_fresh_templates_do_not_deadlock_the_cycle(self) -> None:
        # GAP-1 regression: all step templates copied at once (the worst
        # case), only frame and ledger filled — the frame gate and --all
        # must pass with warnings instead of a burst of placeholder errors.
        templates = ROOT / ".agents" / "skills" / "feedback-loop" / "templates"
        change_dir = self.root / "changes" / "demo"
        iteration = change_dir / "feedback" / "iter-01"
        iteration.mkdir(parents=True)
        for name in (
            "00-frame.md",
            "10-plan.md",
            "20-build.md",
            "30-verify.md",
            "40-learn.md",
        ):
            shutil.copy(templates / name, iteration / name)
        shutil.copy(templates / "ledger.md", change_dir / "feedback" / "ledger.md")

        frame = (iteration / "00-frame.md").read_text(encoding="utf-8")
        frame = frame.replace("iteration: <NN>", "iteration: 1")
        frame = frame.replace("change: <change>", "change: demo")
        frame = frame.replace("author: <name>", "author: PO")
        frame = frame.replace("status: draft", "status: complete")
        frame = frame.replace("- [ ] ", "- [x] ")
        frame = frame.replace(
            "| T-001 |  |  | open |  |",
            "| T-001 | Formulate the problem | PO | done | problem described |",
        )
        frame = frame.replace(
            "| D-001 |  |  |  | proposed |",
            "| D-001 | Limit scope | motivation | alternative | accepted |",
        )
        frame = frame.replace(
            "| R-001 |  |  |  |  |  | open |",
            "| R-001 | Scope creep | low | medium | checklist | PO | mitigated |",
        )
        (iteration / "00-frame.md").write_text(frame, encoding="utf-8")

        ledger = (change_dir / "feedback" / "ledger.md").read_text(encoding="utf-8")
        ledger = ledger.replace(
            "| T-001 | 1 |  |  | open |  |  |  |  |",
            "| T-001 | 1 | Formulate the problem | PO | done | frame | problem described |  |  |",
        )
        ledger = ledger.replace(
            "| D-001 | 1 |  |  |  | proposed |  |  |  |",
            "| D-001 | 1 | Limit scope | motivation | alternative | accepted | frame | 2026-11-27 |  |",
        )
        ledger = ledger.replace(
            "| R-001 | 1 |  |  |  |  |  | open |  |",
            "| R-001 | 1 | Scope creep | low | medium | checklist | PO | mitigated | frame |",
        )
        (change_dir / "feedback" / "ledger.md").write_text(ledger, encoding="utf-8")

        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(
            result, change_dir / "feedback", "frame", change_dir
        )
        self.assertEqual(result.errors, [])
        self.assert_warning(result, "the step template was copied but not filled")

        # The lenient --all run (pre-commit) must not fail either.
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", False, change_dir, lenient=True
        )
        self.assertEqual(result.errors, [])

    def test_apply_gate_is_not_greener_than_frame(self) -> None:
        # GAP-2 regression: a frame that is complete in name only (template
        # content, placeholders in frontmatter) fails the frame gate — and
        # the apply gate must fail on the same content, not pass it.
        templates = ROOT / ".agents" / "skills" / "feedback-loop" / "templates"
        text = (templates / "00-frame.md").read_text(encoding="utf-8")
        text = text.replace("status: draft", "status: complete")
        (self.feedback / "iter-01" / "00-frame.md").write_text(text, encoding="utf-8")

        frame_result = verify_feedback.Result()
        verify_feedback.validate_gate_step(frame_result, self.feedback, "frame", None)
        self.assertNotEqual(frame_result.errors, [])

        apply_result = verify_feedback.Result()
        verify_feedback.validate_gate_apply(apply_result, self.feedback)
        self.assertNotEqual(apply_result.errors, [])
        # Apply must fail on the same content errors the frame gate reports.
        self.assertTrue(
            set(frame_result.errors) & set(apply_result.errors),
            f"apply did not repeat frame errors: {apply_result.errors}",
        )

    def test_gate_step_requires_completed_step(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "build", None)
        self.assertEqual(result.errors, [])

        self.replace("iter-01/20-build.md", "status: complete", "status: draft")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(result, self.feedback, "build", None)
        self.assert_error(result, "gate build: the step is not complete")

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
            "| ID | Task | Owner | Status |",
            "| --- | --- | --- | --- |",
            "| — | No tasks | — | — |",
        ]
        rows = verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED,
            True,
            primary="Task",
        )
        self.assertEqual(rows, [])
        self.assertEqual(result.errors, [])

    def test_description_starting_with_none_word_is_content(self) -> None:
        # F2: "No …" may open a real description.
        self.assertFalse(
            verify_feedback.is_placeholder("No test for an empty name")
        )
        self.assertFalse(verify_feedback.is_placeholder("No retry on timeout"))
        self.assertFalse(verify_feedback.is_placeholder("No UI-test"))
        # Explicit "none" markers are still recognized.
        for marker in ("no", "No tasks", "no inputs", "No entries", "—", "n/a"):
            self.assertTrue(
                verify_feedback.is_placeholder(marker), f"{marker!r} not a marker"
            )

    def test_placeholder_token_boundaries(self) -> None:
        # T-024: the rule is "the whole value is one token", up to 120
        # characters. A placeholder inside a sentence is prose: the older
        # "contains" rule could not tell it from comparison signs (T-018), and
        # the trade-off is documented in the spec requirement.
        self.assertTrue(
            verify_feedback.is_substantive("Replace <change name> with a real one", 8)
        )
        self.assertFalse(verify_feedback.is_substantive("<" + "a" * 120 + ">", 8))
        self.assertTrue(verify_feedback.is_substantive("<" + "a" * 121 + ">", 8))

    def test_consumes_skips_template_placeholder_paths(self) -> None:
        # T-026: a copied template's iter-<NN> paths are not a finding.
        change_dir = self.root / "change"
        change_dir.mkdir()
        artifact = change_dir / "10-plan.md"
        artifact.write_text(
            "---\nstep: plan\nconsumes:\n"
            "  - feedback/iter-<NN>/00-frame.md\n---\n",
            encoding="utf-8",
        )
        result = verify_feedback.Result()
        verify_feedback.validate_consumes(result, artifact, {}, change_dir)
        self.assertEqual(result.warnings, [])

    def test_dash_leading_note_is_content(self) -> None:
        # T-022: only a whole \"—\"/\"–\" cell is a marker, not \"— see T-002\".
        self.assertTrue(verify_feedback.is_placeholder("—"))
        self.assertTrue(verify_feedback.is_placeholder("–"))
        self.assertFalse(verify_feedback.is_placeholder("— see T-002"))

    def test_row_described_as_none_phrase_is_substantive(self) -> None:
        result = verify_feedback.Result()
        lines = [
            "| ID | Risk | Likelihood | Impact | Mitigation | Owner | Status |",
            "| --- | --- | --- | --- | --- | --- | --- |",
            "| R-001 | No test for an empty name | medium | high | test | Dev | open |",
        ]
        rows = verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Risks",
            lines,
            verify_feedback.RISKS_REQUIRED,
            True,
            primary="Risk",
        )
        self.assertEqual(result.errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ID"], "R-001")

    def test_comparison_signs_are_substantive(self) -> None:
        # F9 (and defect T-018): angle brackets as comparison signs are prose,
        # including a pair of them in one sentence.
        self.assertTrue(
            verify_feedback.is_substantive("response time > 200 ms", min_length=8)
        )
        self.assertTrue(verify_feedback.is_substantive("retry < 3 s", min_length=8))
        self.assertTrue(
            verify_feedback.is_substantive("retry < 3 s, timeout > 5 s", min_length=8)
        )
        # A cell that *is* a template placeholder is not substantive.
        self.assertFalse(verify_feedback.is_substantive("<change>", min_length=8))
        self.assertFalse(
            verify_feedback.is_substantive(
                "<why the change does not need a cycle>", min_length=8
            )
        )

    def test_empty_table_without_none_row_is_error(self) -> None:
        result = verify_feedback.Result()
        lines = [
            "| ID | Task | Owner | Status |",
            "| --- | --- | --- | --- |",
        ]
        verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED,
            True,
            primary="Task",
        )
        self.assert_error(result, "table is empty")

    def test_build_evidence_must_be_substantive(self) -> None:
        self.replace(
            "iter-01/20-build.md",
            "`pytest tests/auth/test_reset.py` — 6 passed",
            "OK",
        )
        result = self.validate()
        self.assert_error(result, "without substantive evidence")

    def test_build_commit_must_be_a_reference(self) -> None:
        self.replace("iter-01/20-build.md", "`a1b2c3d`", "sdelano")
        result = self.validate()
        self.assert_error(result, "must be a SHA or a link")

    def test_open_item_must_be_carried_into_learn(self) -> None:
        result = verify_feedback.Result()
        verify_feedback.validate_open_items(result, self.feedback, {"T-099": "open"}, True)
        self.assert_error(result, "open item T-099 is lost")

    def test_template_consumes_resolve_from_change_root(self) -> None:
        # AC-15: template consumes use change-root-relative paths; a filled
        # template artifact produces no stale-path warnings.
        template = (
            ROOT / ".agents" / "skills" / "feedback-loop" / "templates" / "10-plan.md"
        )
        change_dir = self.root / "changes" / "sample"
        iter_dir = change_dir / "feedback" / "iter-01"
        iter_dir.mkdir(parents=True)
        (iter_dir / "00-frame.md").write_text("frame\n", encoding="utf-8")
        (change_dir / "feedback" / "ledger.md").write_text("ledger\n", encoding="utf-8")
        (change_dir / "design.md").write_text("design\n", encoding="utf-8")
        target = iter_dir / "10-plan.md"
        text = (
            template.read_text(encoding="utf-8")
            .replace("iteration: <NN>", "iteration: 1")
            .replace("<change>", "sample")
            .replace("<NN>", "01")
        )
        target.write_text(text, encoding="utf-8")
        result = verify_feedback.Result()
        verify_feedback.validate_consumes(
            result, target, verify_feedback.parse_frontmatter(text), change_dir
        )
        self.assertEqual(result.warnings, [])

    def test_waiver_needs_skip_specs_for_real_change(self) -> None:
        self.write_waiver()
        change_dir = self.root / "change"
        change_dir.mkdir()
        (change_dir / "proposal.md").write_text(
            "Problem: fix a typo in README.", encoding="utf-8"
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

    def change_fixture(self, name: str = "add-password-reset") -> Path:
        """Copy the example cycle into an active changes/<name>/ directory."""
        change_dir = self.root / "changes" / name
        shutil.copytree(self.feedback, change_dir / "feedback")
        return change_dir

    def test_change_frontmatter_mismatch_is_error(self) -> None:
        # AC-3: an artifact copied from another change must not pass.
        change_dir = self.change_fixture()
        frame = change_dir / "feedback" / "iter-01" / "00-frame.md"
        frame.write_text(
            frame.read_text(encoding="utf-8").replace(
                "change: add-password-reset", "change: other-change"
            ),
            encoding="utf-8",
        )
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", True, change_dir
        )
        self.assert_error(
            result, "change \"other-change\" does not match the directory \"add-password-reset\""
        )

    def test_change_frontmatter_match_is_clean(self) -> None:
        # AC-3: a matching change: name produces no mismatch error.
        change_dir = self.change_fixture()
        result = self.validate(change_dir=change_dir)
        self.assertEqual(result.errors, [])

    def test_change_frontmatter_not_checked_without_change_context(self) -> None:
        # AC-3: --path (no change context) skips the check entirely.
        change_dir = self.change_fixture(name="renamed")
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", True, None
        )
        self.assertEqual(result.errors, [])

    def test_gate_frame_does_not_require_design_or_tasks(self) -> None:
        # AC-5 regression: draft design.md/tasks.md generated by a stock
        # skill before the Plan step must not fail the frame gate.
        change_dir = self.change_fixture()
        (change_dir / "design.md").write_text(
            "# Design: draft\n\n- [ ] Decide the architecture\n", encoding="utf-8"
        )
        (change_dir / "tasks.md").write_text(
            "- [ ] 1.1 Do everything\n", encoding="utf-8"
        )
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(
            result, change_dir / "feedback", "frame", change_dir
        )
        self.assertEqual(result.errors, [])

    def test_iteration_leading_zero_is_accepted(self) -> None:
        # T-016: iter-01 directory with "iteration: 01" in the frontmatter.
        self.replace("iter-01/10-plan.md", "iteration: 1", "iteration: 01")
        result = self.validate()
        self.assertEqual(result.errors, [])

    def test_iteration_mismatch_is_still_rejected(self) -> None:
        self.replace("iter-01/10-plan.md", "iteration: 1", "iteration: 2")
        result = self.validate()
        self.assert_error(result, "iteration must be \"1\"")

    def test_row_with_id_and_empty_description_is_error_in_strict(self) -> None:
        # AC-10: an ID with an empty descriptive column is an error when
        # strict, a warning otherwise.
        result = verify_feedback.Result()
        lines = [
            "| ID | Task | Owner | Status |",
            "| --- | --- | --- | --- |",
            "| T-001 |  | developer | open |",
        ]
        verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED,
            True,
            primary="Task",
        )
        self.assert_error(result, "ID without description")

    def test_row_with_id_and_empty_description_is_warning_when_draft(self) -> None:
        result = verify_feedback.Result()
        lines = [
            "| ID | Task | Owner | Status |",
            "| --- | --- | --- | --- |",
            "| T-001 |  | developer | open |",
        ]
        verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED,
            False,
            primary="Task",
        )
        self.assert_warning(result, "ID without description")

    def test_ledger_row_with_id_and_empty_description_is_error(self) -> None:
        # AC-10 on the ledger table.
        self.replace(
            "ledger.md",
            "| R-003 | 1 | Old sessions stay active |",
            "| R-003 | 1 |  |",
        )
        result = self.validate()
        self.assert_error(result, "ID without description")

    # --- gate-freshness (AC-1…AC-4) -------------------------------------

    def stamp(self, change_dir: Path, relative: str, value: str) -> None:
        path = change_dir / "feedback" / relative
        text = path.read_text(encoding="utf-8")
        if re.search(r"^updated:.*$", text, re.MULTILINE):
            text = re.sub(
                r"^updated:.*$", f"updated: {value}", text, count=1, flags=re.MULTILINE
            )
        else:
            text = text.replace(
                "status: complete", f"updated: {value}\nstatus: complete", 1
            )
        path.write_text(text, encoding="utf-8")

    def clear_updated(self, change_dir: Path, relative: str) -> None:
        path = change_dir / "feedback" / relative
        text = re.sub(
            r"^updated:.*\n", "", path.read_text(encoding="utf-8"), count=1, flags=re.MULTILINE
        )
        path.write_text(text, encoding="utf-8")

    def strip_section(self, text: str, title: str) -> str:
        pattern = re.compile(
            rf"^## {re.escape(title)}\n.*?(?=^## |\Z)", re.MULTILINE | re.DOTALL
        )
        return pattern.sub("", text)

    def test_stale_verify_is_rejected(self) -> None:
        # AC-1: build updated after verify → error naming the artifact.
        change_dir = self.change_fixture()
        self.stamp(change_dir, "iter-01/20-build.md", "2026-11-29T12:00:00Z")
        self.stamp(change_dir, "iter-01/30-verify.md", "2026-11-29T10:00:00Z")
        result = self.validate_change(change_dir)
        self.assert_error(result, "verify is stale")
        self.assert_error(result, "20-build.md updated later")

    def test_fresh_verify_is_accepted(self) -> None:
        change_dir = self.change_fixture()
        self.stamp(change_dir, "iter-01/20-build.md", "2026-11-29T10:00:00Z")
        self.stamp(change_dir, "iter-01/30-verify.md", "2026-11-29T12:00:00Z")
        result = self.validate_change(change_dir)
        self.assertEqual(result.errors, [])

    def test_invalid_updated_is_rejected(self) -> None:
        # AC-2: a non-ISO value is a format error.
        change_dir = self.change_fixture()
        self.stamp(change_dir, "iter-01/30-verify.md", "yesterday")
        result = self.validate_change(change_dir)
        self.assert_error(result, "is not an ISO 8601")

    def test_missing_updated_is_warning(self) -> None:
        # AC-3: old cycles without the field stay valid.
        change_dir = self.change_fixture()
        self.clear_updated(change_dir, "iter-01/30-verify.md")
        result = self.validate_change(change_dir)
        self.assert_warning(result, "no updated")
        self.assertEqual(result.errors, [])

    def test_archived_change_is_not_checked_for_freshness(self) -> None:
        # AC-4: archived cycles are historical data.
        change_dir = self.root / "archive" / "add-password-reset"
        shutil.copytree(self.feedback, change_dir / "feedback")
        self.stamp(change_dir, "iter-01/20-build.md", "2026-11-29T12:00:00Z")
        self.stamp(change_dir, "iter-01/30-verify.md", "2026-11-29T10:00:00Z")
        result = self.validate_change(change_dir)
        self.assertEqual(result.errors, [])
        self.assertFalse(any("no updated" in warning for warning in result.warnings))

    # --- verify-stages (AC-5…AC-7) ---------------------------------------

    def stages_fixture(
        self,
        rows: list[tuple[str, str, str, str]] | None,
        declared: list[str] | None = None,
    ) -> Path:
        change_dir = self.change_fixture()
        if declared is not None:
            lines = ["schema: spec-driven", "x-verify-stages:"]
            lines.extend(f"  - {stage}" for stage in declared)
            (change_dir / ".openspec.yaml").write_text(
                "\n".join(lines) + "\n", encoding="utf-8"
            )
        if rows is not None:
            body = "\n".join(
                f"| {stage} | {role} | {verdict} | {evidence} |"
                for stage, role, verdict, evidence in rows
            )
            section = (
                "## Verification stages\n\n"
                "| Stage | Role | Verdict | Evidence |\n"
                "| --- | --- | --- | --- |\n"
                f"{body}\n\n"
            )
            path = change_dir / "feedback" / "iter-01" / "30-verify.md"
            text = self.strip_section(
                path.read_text(encoding="utf-8"), "Verification stages"
            )
            text = text.replace("## Inputs Consumed", section + "## Inputs Consumed", 1)
            path.write_text(text, encoding="utf-8")
        elif declared is not None:
            path = change_dir / "feedback" / "iter-01" / "30-verify.md"
            path.write_text(
                self.strip_section(
                    path.read_text(encoding="utf-8"), "Verification stages"
                ),
                encoding="utf-8",
            )
        return change_dir

    def test_declared_stage_is_required(self) -> None:
        # AC-5: a declared stage missing from the table is an error.
        change_dir = self.stages_fixture(
            rows=[
                ("spec", "tester", "pass", "trace AC-1"),
                ("qa", "tester", "pass", "make check"),
            ],
            declared=["spec", "code", "security", "qa"],
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "no such stage \"code\"")
        self.assert_error(result, "no such stage \"security\"")

    def test_declared_stages_without_section_are_rejected(self) -> None:
        # AC-5: the section itself is required when stages are declared.
        change_dir = self.stages_fixture(rows=None, declared=["spec", "qa"])
        result = self.validate_change(change_dir)
        self.assert_error(result, "no section \"Verification stages\"")

    def test_duplicate_stage_is_rejected(self) -> None:
        change_dir = self.stages_fixture(
            rows=[
                ("qa", "tester", "pass", "make check"),
                ("qa", "tester", "pass", "make check again"),
            ],
            declared=["qa"],
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "duplicate stage \"qa\"")

    def test_failed_stage_is_rejected(self) -> None:
        # AC-6: a fail verdict is a blocker.
        change_dir = self.stages_fixture(
            rows=[("security", "tester", "fail", "secret found in code")],
            declared=["security"],
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "fail — blocker")

    def test_skip_requires_a_reason(self) -> None:
        # AC-6: skip without substantive evidence is an error.
        change_dir = self.stages_fixture(
            rows=[("qa", "tester", "skip", "")], declared=["qa"]
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "justify the skip")

    def test_pass_requires_evidence(self) -> None:
        change_dir = self.stages_fixture(
            rows=[("spec", "tester", "pass", "")], declared=["spec"]
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "provide stage evidence")

    def test_unknown_declared_stage_is_rejected(self) -> None:
        change_dir = self.stages_fixture(
            rows=[("perf", "tester", "pass", "latency measurement")],
            declared=["perf"],
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, "unknown stage \"perf\"")

    def test_extra_stage_is_warning_with_declaration(self) -> None:
        # AC-7: a stage outside the declared list is a warning, not an error.
        change_dir = self.stages_fixture(
            rows=[
                ("spec", "tester", "pass", "trace AC-1"),
                ("code", "tester", "pass", "diff review"),
            ],
            declared=["spec"],
        )
        result = self.validate_change(change_dir)
        self.assert_warning(result, "outside the declared list")
        self.assertFalse(any("code" in error for error in result.errors))

    def test_stage_section_without_declaration_is_accepted(self) -> None:
        # AC-7: a cycle with no verify_stages needs no stage section.
        change_dir = self.change_fixture()
        result = self.validate_change(change_dir)
        self.assertEqual(result.errors, [])

    def test_stage_rows_without_declaration_are_not_validated(self) -> None:
        # F-9: without x-verify-stages the section is optional and not
        # validated, so a real row (even one with an invalid verdict) must not
        # warn or fail. The old code warned that every stage was outside the
        # declared list.
        change_dir = self.stages_fixture(
            rows=[("spec", "tester", "bogus", "")], declared=None
        )
        result = self.validate_change(change_dir)
        self.assertEqual(result.errors, [])
        self.assertFalse(
            any("Verification stages" in warning for warning in result.warnings),
            result.warnings,
        )

    def test_inline_stage_declaration_is_enforced(self) -> None:
        # T-011: `x-verify-stages: [qa]` is a real declaration. Treating it as
        # absent would make the F-9 opt-in rule validate nothing, weaker than
        # the pre-change behavior.
        change_dir = self.stages_fixture(
            rows=[("spec", "tester", "bogus", "")], declared=None
        )
        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\nx-verify-stages: [qa]\n", encoding="utf-8"
        )
        result = self.validate_change(change_dir)
        self.assert_error(result, 'no such stage "qa"')
        self.assert_error(result, 'invalid verdict "bogus"')


    # --- markdown tables (F-2) -------------------------------------------

    def test_table_cells_keeps_pipe_inside_code_span(self) -> None:
        cells = verify_feedback.table_cells(
            "| T-001 | `usage: python3 src/wordcount.py [FILE|-]` | done |"
        )
        self.assertEqual(len(cells), 3)
        self.assertEqual(cells[1], "`usage: python3 src/wordcount.py [FILE|-]`")

    def test_table_cells_unescapes_escaped_pipe(self) -> None:
        cells = verify_feedback.table_cells(r"| T-001 | a \| b | done |")
        self.assertEqual(cells, ["T-001", "a | b", "done"])

    def test_table_cells_keeps_well_formed_tables_unchanged(self) -> None:
        cases = {
            "| ID | Task | Owner | Status |": ["ID", "Task", "Owner", "Status"],
            "| --- | --- | --- | --- |": ["---", "---", "---", "---"],
            "| T-001 | Do it | dev | open |": ["T-001", "Do it", "dev", "open"],
            "| T-002 |  | dev | open |": ["T-002", "", "dev", "open"],
            "| T-003 | `a|b` | dev | done |": ["T-003", "`a|b`", "dev", "done"],
        }
        for line, expected in cases.items():
            self.assertEqual(verify_feedback.table_cells(line), expected)

    def test_row_cell_count_mismatch_is_error(self) -> None:
        # F-2: a short row must be reported, not silently read as empty fields.
        result = verify_feedback.Result()
        lines = [
            "| ID | Task | Owner | Status |",
            "| --- | --- | --- | --- |",
            "| T-001 | one | developer |",
            "| T-002 | two | developer | open |",
        ]
        verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED,
            False,
            primary="Task",
        )
        self.assert_error(result, "row has 3 cells, header has 4")

    def test_pipe_in_code_span_does_not_shift_columns(self) -> None:
        # F-2 reproducer: quoting a usage line in the Build task table made the
        # validator read another column's value.
        result = verify_feedback.Result()
        lines = [
            "| ID | Task | Owner | Status | Evidence | Commit |",
            "| --- | --- | --- | --- | --- | --- |",
            "| T-001 | Do it | dev | done | `usage: python3 src/wordcount.py [FILE|-]` — 1 passed | a1b2c3d |",
        ]
        rows = verify_feedback.validate_table(
            result,
            self.root / "x.md",
            "Tasks",
            lines,
            verify_feedback.TASKS_REQUIRED | {"Evidence", "Commit"},
            True,
            primary="Task",
        )
        self.assertEqual(result.errors, [])
        self.assertEqual(rows[0]["Commit"], "a1b2c3d")

    # --- done-task commit rule (F-3) -------------------------------------

    def test_build_rejects_artifact_sentinel_with_actionable_hint(self) -> None:
        # F-3: the ledger accepts none (artifact), but a Build task cannot.
        self.replace(
            "iter-01/20-build.md",
            "| T-002 | Implement reset token issuance | Developer | done | "
            "`pytest tests/auth/test_reset.py` — 6 passed | `a1b2c3d` |",
            "| T-002 | Implement reset token issuance | Developer | done | "
            "`pytest tests/auth/test_reset.py` — 6 passed | none (artifact) |",
        )
        result = self.validate()
        self.assert_error(result, "must be a SHA or a link")
        self.assert_error(result, "feedback artifact is not a task")

    # --- future-step ledger IDs (F-4) ------------------------------------

    def add_ledger_row(self, change_dir: Path, step: str) -> None:
        path = change_dir / "feedback" / "ledger.md"
        text = path.read_text(encoding="utf-8")
        old = (
            "| T-005 | 1 | Add a failed-reset metric | Developer | open | learn "
            "| Metric on the dashboard |  |  |"
        )
        self.assertIn(old, text)
        path.write_text(
            text.replace(
                old,
                old
                + "\n"
                + f"| T-900 | 1 | Planned next step | Developer | open | {step} "
                "| Planned later |  |  |",
                1,
            ),
            encoding="utf-8",
        )

    def test_step_gate_tolerates_future_step_id(self) -> None:
        # F-4: the frame gate is where a plan is a hypothesis. A plan task in
        # the ledger whose 10-plan.md does not exist yet is a warning.
        change_dir = self.change_fixture()
        for name in ("10-plan.md", "20-build.md", "30-verify.md", "40-learn.md"):
            (change_dir / "feedback" / "iter-01" / name).unlink()
        self.add_ledger_row(change_dir, "plan")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(
            result, change_dir / "feedback", "frame", change_dir
        )
        self.assertFalse(any("T-900" in error for error in result.errors), result.errors)
        self.assert_warning(result, "T-900")
        self.assert_warning(result, "will be checked once that step exists")

    def test_final_rejects_future_step_id(self) -> None:
        # F-4: --final stays strict; an ID that never appears in any step is an
        # error regardless of its Step column.
        change_dir = self.change_fixture()
        self.add_ledger_row(change_dir, "plan")
        result = self.validate_change(change_dir)
        self.assert_error(result, "T-900 exists in ledger but is absent from steps")

    def test_all_mode_rejects_future_step_id(self) -> None:
        # F-4: --all (pre-commit/CI) uses no gate_step, so it stays strict too.
        change_dir = self.change_fixture()
        self.add_ledger_row(change_dir, "plan")
        result = verify_feedback.Result()
        verify_feedback.validate_feedback(
            result, change_dir / "feedback", False, change_dir, lenient=True
        )
        self.assert_error(result, "T-900 exists in ledger but is absent from steps")

    def test_completed_step_missing_ledger_id_is_error(self) -> None:
        # F-4: an ID whose step artifact exists and is complete must appear in
        # that artifact; the gate tolerance must not hide it.
        change_dir = self.change_fixture()
        self.add_ledger_row(change_dir, "frame")
        result = verify_feedback.Result()
        verify_feedback.validate_gate_step(
            result, change_dir / "feedback", "frame", change_dir
        )
        self.assert_error(result, "T-900 exists in ledger but is absent from steps")



if __name__ == "__main__":
    unittest.main()
