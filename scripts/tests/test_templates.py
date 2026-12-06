from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / ".agents" / "skills" / "feedback-loop" / "templates"


class TemplateGuidanceTests(unittest.TestCase):
    def test_verify_template_names_active_delta_spec_location(self) -> None:
        # F-8: while the change is active the scenarios live in the change's
        # delta specs, not in openspec/specs/ (that is the post-archive home).
        text = (TEMPLATES / "30-verify.md").read_text(encoding="utf-8")
        self.assertIn("openspec/changes/<change>/specs/", text)
        self.assertIn("after archiving", text.lower())

    def test_verify_template_states_the_stage_rule(self) -> None:
        # F-9: the section is optional without a declaration; declared stages
        # are enforced. The wording must not imply rows are validated anyway.
        text = (TEMPLATES / "30-verify.md").read_text(encoding="utf-8")
        self.assertIn("optional and its rows are\nnot validated", text)


if __name__ == "__main__":
    unittest.main()
