from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "init_project.py"

spec = importlib.util.spec_from_file_location("init_project", MODULE_PATH)
assert spec and spec.loader
init_project = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = init_project
spec.loader.exec_module(init_project)


class InitProjectTests(unittest.TestCase):
    def test_strip_template_block_removes_only_block(self) -> None:
        text = (
            "keep\n"
            "# >>> openspec-template:template-only\n"
            "openspec/specs/\n"
            "openspec/changes/\n"
            "# <<< openspec-template:template-only\n"
            "after\n"
        )
        result = init_project.strip_template_block(text)
        self.assertEqual(result, "keep\nafter\n")
        self.assertNotIn("template-only", result)

    def test_strip_template_block_keeps_other_ignores(self) -> None:
        text = "node_modules/\n# >>> openspec-template:template-only\nopenspec/specs/\n# <<< openspec-template:template-only\n"
        self.assertEqual(
            init_project.strip_template_block(text),
            "node_modules/\n",
        )

    def test_activate_skills_scope_uncomments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text(
                "schema: spec-driven\n\n# skillsScope: project\n", encoding="utf-8"
            )
            self.assertTrue(init_project.activate_skills_scope(config))
            text = config.read_text(encoding="utf-8")
            self.assertIn("skillsScope: project", text)
            self.assertNotIn("# skillsScope", text)

    def test_activate_skills_scope_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text("skillsScope: project\n", encoding="utf-8")
            self.assertFalse(init_project.activate_skills_scope(config))
            self.assertEqual(
                config.read_text(encoding="utf-8"), "skillsScope: project\n"
            )

    def test_inside_worktree_handles_plain_directory(self) -> None:
        git = init_project.find_git()
        if git is None:
            self.skipTest("git not available")
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                self.assertFalse(init_project.inside_worktree(git))
                subprocess.run([git, "init", "-q"], check=True)
                self.assertTrue(init_project.inside_worktree(git))
            finally:
                os.chdir(previous)

    def test_install_git_hooks_is_idempotent(self) -> None:
        git = init_project.find_git()
        if git is None:
            self.skipTest("git not available")
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                subprocess.run([git, "init", "-q"], check=True)
                (Path(tmp) / ".githooks").mkdir()
                (Path(tmp) / ".githooks" / "pre-commit").write_text(
                    "#!/usr/bin/env sh\nexit 0\n", encoding="utf-8"
                )
                self.assertTrue(init_project.install_git_hooks(git, False))
                self.assertTrue(init_project.install_git_hooks(git, False))
                out = subprocess.run(
                    [git, "config", "--get", "core.hooksPath"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.strip()
                self.assertEqual(out, ".githooks")
            finally:
                os.chdir(previous)



if __name__ == "__main__":
    unittest.main()
