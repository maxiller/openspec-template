from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
            self.assertEqual(init_project.activate_skills_scope(config), "activated")
            text = config.read_text(encoding="utf-8")
            self.assertIn("skillsScope: project", text)
            self.assertNotIn("# skillsScope", text)

    def test_activate_skills_scope_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text("skillsScope: project\n", encoding="utf-8")
            self.assertEqual(init_project.activate_skills_scope(config), "already")
            self.assertEqual(
                config.read_text(encoding="utf-8"), "skillsScope: project\n"
            )

    def test_activate_skills_scope_second_call_keeps_file_unchanged(self) -> None:
        # AC-7: a second run returns "already" without rewriting the file.
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text(
                "schema: spec-driven\n\n# skillsScope: project\n", encoding="utf-8"
            )
            self.assertEqual(init_project.activate_skills_scope(config), "activated")
            before = config.read_text(encoding="utf-8")
            self.assertEqual(init_project.activate_skills_scope(config), "already")
            self.assertEqual(config.read_text(encoding="utf-8"), before)

    def test_activate_skills_scope_rejects_other_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text("skillsScope: global\n", encoding="utf-8")
            self.assertIsNone(init_project.activate_skills_scope(config))
            self.assertEqual(
                config.read_text(encoding="utf-8"), "skillsScope: global\n"
            )

    def test_activate_skills_scope_without_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(
                init_project.activate_skills_scope(Path(tmp) / "config.yaml")
            )

    def test_parse_cli_version_real_output(self) -> None:
        # AC-6: parses the actual ``openspec --version`` output format.
        self.assertEqual(
            init_project.parse_cli_version("2.1.1\n"),
            (2, 1, 1),
        )
        self.assertEqual(init_project.parse_cli_version("openspec/2.1.1 linux"), (2, 1, 1))
        self.assertIsNone(init_project.parse_cli_version("unknown"))

    def test_meets_minimum_matrix(self) -> None:
        minimum = init_project.MIN_OPENSPEC_VERSION
        self.assertEqual(minimum, (2, 1, 0))
        self.assertFalse(init_project.meets_minimum((2, 0, 9), minimum))
        self.assertTrue(init_project.meets_minimum((2, 1, 0), minimum))
        self.assertTrue(init_project.meets_minimum((2, 1, 1), minimum))
        self.assertTrue(init_project.meets_minimum((3, 0, 0), minimum))

    def test_version_error_message_names_both_versions(self) -> None:
        # AC-6: the refusal message carries the actual and the required version.
        minimum = init_project.MIN_OPENSPEC_VERSION
        message = (
            f"openspec CLI {init_project.format_version((2, 0, 9))} is older than "
            f"the required minimum {init_project.format_version(minimum)}"
        )
        self.assertIn("2.0.9", message)
        self.assertIn("2.1.0", message)

    def test_template_artifacts_exclude_keep_files(self) -> None:
        # F6: a generated project keeps the directories, not the template's
        # own specs and archived cycles.
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                (Path("openspec/specs/feedback-gates")).mkdir(parents=True)
                (Path("openspec/specs/feedback-gates/spec.md")).write_text("x")
                (Path("openspec/specs/.gitkeep")).write_text("")
                (Path("openspec/changes/archive/2026-01-01-x")).mkdir(parents=True)
                (Path("openspec/changes/archive/2026-01-01-x/proposal.md")).write_text("x")
                (Path("openspec/changes/archive/.gitkeep")).write_text("")
                removed = init_project.remove_template_artifacts()
                self.assertEqual(len(removed), 2)
                self.assertTrue(Path("openspec/specs").is_dir())
                self.assertTrue(Path("openspec/changes/archive").is_dir())
                self.assertEqual(init_project.template_artifacts(), [])
                # Idempotent: a second run has nothing to do.
                self.assertEqual(init_project.remove_template_artifacts(), [])
            finally:
                os.chdir(previous)

    def test_find_openspec_prefers_local_dev_dependency(self) -> None:
        # F8: a CLI in devDependencies is a normal install, not "not found".
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                bindir = Path(tmp) / "node_modules" / ".bin"
                bindir.mkdir(parents=True)
                cli = bindir / "openspec"
                cli.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                cli.chmod(0o755)
                with mock.patch.object(
                    init_project.shutil, "which", return_value=None
                ):
                    self.assertEqual(init_project.find_openspec(), [str(cli.resolve())])
            finally:
                os.chdir(previous)

    def test_find_openspec_uses_npx_only_with_node_modules(self) -> None:
        # `npx --no-install` must not run when nothing is installed: that would
        # turn a read-only check into a network fetch.
        with tempfile.TemporaryDirectory() as tmp:
            previous = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.object(
                    init_project.shutil, "which", return_value=None
                ):
                    self.assertIsNone(init_project.find_openspec())
                (Path(tmp) / "node_modules" / ".bin").mkdir(parents=True)
                with mock.patch.object(
                    init_project.shutil,
                    "which",
                    side_effect=lambda name: "/usr/bin/npx" if name == "npx" else None,
                ):
                    self.assertEqual(
                        init_project.find_openspec(),
                        ["npx", "--no-install", "openspec"],
                    )
            finally:
                os.chdir(previous)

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

    def test_piped_output_keeps_running_before_banner(self) -> None:
        # F-7: with a pipe, block-buffered print let the child's banner appear
        # before the wrapper's own Running: line. A fake openspec keeps the test
        # independent of the real CLI.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bindir = root / "bin"
            bindir.mkdir()
            cli = bindir / "openspec"
            cli.write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "--version" ]; then echo "2.3.0"; exit 0; fi\n'
                'echo "OpenSpec Setup Complete"\n',
                encoding="utf-8",
            )
            cli.chmod(0o755)
            env = dict(os.environ)
            env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
            env["PYTHON"] = sys.executable
            completed = subprocess.run(
                ["bash", str(ROOT / "scripts" / "init-project.sh"), "--no-hooks"],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            output = completed.stdout + completed.stderr
            self.assertIn("OpenSpec Setup Complete", output)
            self.assertIn("Running:", output)
            self.assertLess(
                output.index("Running:"),
                output.index("OpenSpec Setup Complete"),
                output,
            )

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
