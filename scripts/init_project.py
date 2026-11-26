#!/usr/bin/env python3
"""Initialize a project from this template (cross-platform).

Runs ``openspec init``, turns the repository from "delta-only" into a normal
project (specs and changes become versioned), installs the feedback-loop git
hook, and verifies its own post-condition. If the post-condition cannot be
guaranteed, the script exits non-zero instead of printing a false "done".

Why Python: the earlier bash implementation relied on ``mktemp`` and ``awk`` and
combined them with ``set -euo pipefail``. When ``mktemp`` failed, the script
aborted *after* ``openspec init`` but *before* removing the ignore block, which
is the worst possible outcome (CLI reports success, specs stay ignored). This
implementation uses only the standard library, works on Windows, runs in git
worktrees and submodules (where ``.git`` is a file, not a directory), and
verifies its own result.

Idempotent: safe to run more than once. A second run finds the ignore block
already gone, keeps ``core.hooksPath`` unchanged and re-checks the
post-condition instead of failing.

Usage:
    python3 scripts/init_project.py [openspec init options]
    python3 scripts/init_project.py --keep-ignored [openspec init options]
    python3 scripts/init_project.py --skills-scope project --scope project --tools github-copilot
    python3 scripts/init_project.py --no-hooks

Flags consumed here (the rest is passed to ``openspec init``):
    --keep-ignored            keep specs/changes ignored on purpose
    --no-hooks                do not install the feedback-loop pre-commit hook
    --skills-scope {auto,project,global}
                              force the ``skillsScope`` setting in config.yaml
                              (``auto`` derives it from ``--scope project``)
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

MARKER_START = "# >>> openspec-template:template-only"
MARKER_END = "# <<< openspec-template:template-only"
IGNORE_LINES = ("openspec/specs/", "openspec/changes/")
SKILLS_SCOPE_COMMENT = "# skillsScope: project"
HOOKS_PATH = ".githooks"


def strip_template_block(text: str) -> str:
    """Remove the template-only ignore block, preserving the rest verbatim."""
    output: list[str] = []
    skipping = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == MARKER_START:
            skipping = True
            continue
        if stripped == MARKER_END:
            skipping = False
            continue
        if not skipping:
            output.append(line)
    if not text.endswith("\n"):
        return "\n".join(output)
    return "\n".join(output) + "\n"


def write_atomic(path: Path, content: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def activate_skills_scope(config: Path) -> bool:
    """Turn the commented ``skillsScope: project`` into an active setting."""
    if not config.is_file():
        return False
    text = config.read_text(encoding="utf-8")
    if "skillsScope:" in text and SKILLS_SCOPE_COMMENT not in text:
        return False
    if SKILLS_SCOPE_COMMENT in text:
        updated = text.replace(SKILLS_SCOPE_COMMENT, "skillsScope: project", 1)
    else:
        updated = text.rstrip("\n") + "\n\nskillsScope: project\n"
    write_atomic(config, updated)
    return True


def find_git() -> str | None:
    return shutil.which("git")


def inside_worktree(git: str) -> bool:
    """True when the current directory is inside a git work tree.

    Uses ``git rev-parse`` rather than checking for a ``.git`` directory, so git
    worktrees and submodules (where ``.git`` is a file) are handled correctly.
    """
    probe = subprocess.run(
        [git, "--no-optional-locks", "rev-parse", "--is-inside-work-tree"],
        check=False,
        capture_output=True,
        text=True,
    )
    return probe.returncode == 0 and probe.stdout.strip() == "true"


def install_git_hooks(git: str | None, no_hooks: bool) -> bool:
    """Point git at ``.githooks`` so the feedback-loop hook actually runs.

    Returns True when hooks are in place (already or newly installed), False
    when installation was intentionally skipped or is impossible. Never raises:
    a missing hook must not turn a successful init into a hard failure, but the
    caller reports it loudly.
    """
    if no_hooks:
        print("Skipped git hook installation (--no-hooks).")
        return False
    if git is None:
        print(
            "warning: git not found; the feedback-loop pre-commit hook was not "
            "installed.",
            file=sys.stderr,
        )
        return False
    if not inside_worktree(git):
        print(
            "warning: not inside a git work tree; the pre-commit hook was not "
            "installed. Run `git init` and re-run this script.",
            file=sys.stderr,
        )
        return False
    if not (Path(HOOKS_PATH) / "pre-commit").is_file():
        print(
            f"warning: {HOOKS_PATH}/pre-commit is missing; hook was not installed.",
            file=sys.stderr,
        )
        return False

    current = subprocess.run(
        [git, "--no-optional-locks", "config", "--get", "core.hooksPath"],
        check=False,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if current == HOOKS_PATH:
        print(f"git hooks already configured (core.hooksPath={HOOKS_PATH}).")
        return True

    subprocess.run(
        [git, "config", "core.hooksPath", HOOKS_PATH],
        check=True,
    )
    print(f"Installed git hooks: core.hooksPath={HOOKS_PATH}.")
    return True


def git_ignored_paths(git: str | None, paths: list[str]) -> list[str]:
    """Return ``paths`` still ignored by git, if git is available in a repo."""
    if git is None or not inside_worktree(git):
        return []
    ignored: list[str] = []
    for path in paths:
        probe = subprocess.run(
            [git, "--no-optional-locks", "check-ignore", "-q", path],
            check=False,
        )
        if probe.returncode == 0:
            ignored.append(path)
    return ignored


def find_openspec() -> str | None:
    return shutil.which("openspec")


def remove_template_block(gitignore: Path) -> tuple[bool, bool]:
    """Remove the template-only block. Returns (found, removed)."""
    if not gitignore.is_file():
        print(
            "note: .gitignore not found; nothing to un-ignore.",
            file=sys.stderr,
        )
        return False, False
    original = gitignore.read_text(encoding="utf-8")
    if MARKER_START not in original:
        print("Template-only ignore block not found; nothing to remove.")
        return False, False
    updated = strip_template_block(original)
    write_atomic(gitignore, updated)
    print(
        "Removed template-only ignore block: specs/, changes/ and generated "
        "skills are now versioned."
    )
    return True, True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize a project from the OpenSpec template",
        add_help=True,
    )
    parser.add_argument("--keep-ignored", action="store_true")
    parser.add_argument(
        "--no-hooks",
        action="store_true",
        help="do not install the feedback-loop pre-commit hook",
    )
    parser.add_argument(
        "--skills-scope",
        choices=["auto", "project", "global"],
        default="auto",
    )
    known, passthrough = parser.parse_known_args(argv)

    openspec = find_openspec()
    if openspec is None:
        print(
            "error: openspec CLI not found. Install it first: "
            "https://openspec.dev/docs/installation",
            file=sys.stderr,
        )
        return 1

    command = [openspec, "init", *passthrough]
    print("Running:", " ".join(command))
    completed = subprocess.run(command, check=False)
    if completed.returncode != 0:
        print(
            f"error: `openspec init` exited with code {completed.returncode}; "
            "ignore block left untouched",
            file=sys.stderr,
        )
        return completed.returncode

    git = find_git()

    if not known.keep_ignored:
        gitignore = Path(".gitignore")
        found, _ = remove_template_block(gitignore)
        if found and gitignore.is_file():
            gitignore_text = gitignore.read_text(encoding="utf-8")
            if MARKER_START in gitignore_text or MARKER_END in gitignore_text:
                print(
                    "error: template-only markers still present in .gitignore",
                    file=sys.stderr,
                )
                return 1
    else:
        print("Kept specs/changes ignored (--keep-ignored).")

    # P1: --scope project must also activate skillsScope: project, otherwise
    # `openspec update` keeps targeting the global scope.
    requested_scope = known.skills_scope
    if requested_scope == "auto":
        has_scope_project = any(
            arg == "--scope" and passthrough[i + 1] == "project"
            for i, arg in enumerate(passthrough[:-1])
        ) or "--scope=project" in passthrough
        requested_scope = "project" if has_scope_project else "global"
    if requested_scope == "project":
        config = Path("openspec") / "config.yaml"
        if activate_skills_scope(config):
            print("Activated skillsScope: project in openspec/config.yaml.")
        else:
            print(
                "warning: could not activate skillsScope: project "
                "(check openspec/config.yaml).",
                file=sys.stderr,
            )

    # Always install hooks, even when the ignore block was already gone. The old
    # bash wrapper exited early here, so a clone could never get the hook.
    hooks_ok = install_git_hooks(git, known.no_hooks)
    if not hooks_ok and not known.no_hooks:
        print(
            "warning: the feedback-loop process is enforced in CI but not by a "
            "local pre-commit hook. Commit .githooks/pre-commit and run "
            "`git config core.hooksPath .githooks`.",
            file=sys.stderr,
        )

    # P0: guarantee the post-condition instead of silently skipping it.
    if not known.keep_ignored:
        still_ignored = git_ignored_paths(git, list(IGNORE_LINES))
        if still_ignored:
            print(
                "error: these paths are still ignored by git: "
                + ", ".join(still_ignored)
                + ". Remove the ignore rules or rerun with --keep-ignored "
                "if the specs live in a separate store.",
                file=sys.stderr,
            )
            return 1

    print("Setup complete: specs/ and changes/ are versioned.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
