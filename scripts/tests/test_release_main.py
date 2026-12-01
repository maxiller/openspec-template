from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "release-main.sh"


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )


class ReleaseMainTests(unittest.TestCase):
    """Preconditions of the release script, checked through --dry-run.

    Each test builds a throwaway repository with a remote, a release branch and
    the script copied in, so nothing here touches the real repository or the
    network.
    """

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        base = Path(self.tempdir.name)
        self.remote = base / "remote.git"
        self.repo = base / "repo"
        subprocess.run(
            ["git", "init", "--bare", "-q", str(self.remote)], check=True
        )
        self.repo.mkdir()
        git("init", "-q", "-b", "main", cwd=self.repo)
        git("config", "user.email", "t@example.com", cwd=self.repo)
        git("config", "user.name", "T", cwd=self.repo)
        (self.repo / "scripts").mkdir()
        shutil.copy(SCRIPT, self.repo / "scripts" / "release-main.sh")
        (self.repo / "VERSION").write_text("1.2.3\n", encoding="utf-8")
        (self.repo / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [1.2.3] - 2026-01-01\n\n### Added\n\n- item\n",
            encoding="utf-8",
        )
        (self.repo / "Makefile").write_text(
            "check:\n\t@echo check-ok\n", encoding="utf-8"
        )
        (self.repo / "openspec" / "specs").mkdir(parents=True)
        (self.repo / "openspec" / "changes" / "archive").mkdir(parents=True)
        (self.repo / "openspec" / "specs" / ".gitkeep").write_text("", encoding="utf-8")
        (self.repo / "openspec" / "changes" / "archive" / ".gitkeep").write_text(
            "", encoding="utf-8"
        )
        (self.repo / "openspec" / "specs" / "framework" ).mkdir(parents=True)
        (self.repo / "openspec" / "specs" / "framework" / "spec.md").write_text(
            "spec", encoding="utf-8"
        )
        git("add", "-A", cwd=self.repo)
        git("commit", "-q", "-m", "initial", cwd=self.repo)
        git("remote", "add", "origin", str(self.remote), cwd=self.repo)
        git("push", "-q", "-u", "origin", "main", cwd=self.repo)
        git("checkout", "-q", "-b", "develop", cwd=self.repo)

    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        # The script honours REMOTE/BRANCH from the environment; a developer
        # running the suite with REMOTE set would otherwise break these tests
        # (and `make check` inside a release would break on itself).
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in {"REMOTE", "BRANCH"}
        }
        return subprocess.run(
            ["sh", "scripts/release-main.sh", *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    def test_dry_run_prints_plan_and_publishes_nothing(self) -> None:
        before = git("rev-parse", "origin/main", cwd=self.repo).stdout.strip()
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("1.2.3", result.stdout)
        self.assertIn("--dry-run", result.stdout)
        after = git("ls-remote", str(self.remote), "refs/heads/main", cwd=self.repo).stdout.strip()
        self.assertTrue(after.startswith(before))
        self.assertFalse(git("tag", cwd=self.repo).stdout.strip())

    def test_release_tree_keeps_keep_files(self) -> None:
        # T-009: a quoted command substitution collapsed the marker list into
        # one word, so the release lost openspec/specs and openspec/changes.
        result = self.run_script("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        # The published commit is printed; inspect its tree.
        commit = ""
        for line in result.stdout.splitlines():
            if "would be: commit" in line:
                commit = line.split("would be: commit ")[1].split(" ")[0]
        self.assertTrue(commit, result.stdout)
        paths = git("ls-tree", "-r", "--name-only", commit, cwd=self.repo).stdout.split()
        self.assertIn("openspec/specs/.gitkeep", paths)
        self.assertIn("openspec/changes/archive/.gitkeep", paths)
        self.assertNotIn("openspec/specs/framework/spec.md", paths)

    def test_dirty_tree_is_refused(self) -> None:
        (self.repo / "untracked.txt").write_text("x", encoding="utf-8")
        result = self.run_script("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("dirty", result.stderr)

    def test_version_and_changelog_must_agree(self) -> None:
        (self.repo / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [9.9.9] - 2026-01-01\n", encoding="utf-8"
        )
        git("commit", "-q", "-am", "bump changelog", cwd=self.repo)
        result = self.run_script("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not match", result.stderr)

    def test_existing_tag_is_refused(self) -> None:
        git("tag", "v1.2.3", cwd=self.repo)
        result = self.run_script("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)

    def test_running_on_main_is_refused(self) -> None:
        git("checkout", "-q", "main", cwd=self.repo)
        result = self.run_script("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("development branch", result.stderr)


if __name__ == "__main__":
    unittest.main()
