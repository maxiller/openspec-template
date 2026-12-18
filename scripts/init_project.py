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
    --product-test CMD        the product's test command for ``make check``
                              (writes ``PRODUCT_TEST ?= CMD`` in the Makefile)
    --skills-scope {auto,project,global}
                              force the ``skillsScope`` setting in config.yaml
                              (``auto`` derives it from ``--scope project``)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MARKER_START = "# >>> openspec-template:template-only"
MARKER_END = "# <<< openspec-template:template-only"
IGNORE_LINES = ("openspec/specs/", "openspec/changes/")
SKILLS_SCOPE_COMMENT = "# skillsScope: project"
ACTIVE_SKILLS_SCOPE_RE = re.compile(r"^\s*skillsScope:\s*project\s*$", re.MULTILINE)
ANY_SKILLS_SCOPE_RE = re.compile(r"^\s*skillsScope:", re.MULTILINE)
HOOKS_PATH = ".githooks"
# Minimum CLI version the template is tested against; raise deliberately.
MIN_OPENSPEC_VERSION = (2, 1, 0)
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def parse_cli_version(output: str) -> tuple[int, ...] | None:
    """Extract a ``(major, minor, patch)`` tuple from ``openspec --version`` output."""
    match = VERSION_RE.search(output)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def meets_minimum(
    version: tuple[int, ...], minimum: tuple[int, ...] = MIN_OPENSPEC_VERSION
) -> bool:
    """True when ``version`` is at least ``minimum``."""
    return tuple(version) >= tuple(minimum)


def format_version(version: tuple[int, ...]) -> str:
    return ".".join(str(part) for part in version)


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


def activate_skills_scope(config: Path) -> str | None:
    """Turn the commented ``skillsScope: project`` into an active setting.

    Three-state result: ``"already"`` when the setting is active (nothing is
    written), ``"activated"`` when this call activated it, ``None`` when the
    config cannot be activated (no file, or ``skillsScope`` set to another
    value — those need a human decision, not a silent overwrite).
    """
    if not config.is_file():
        return None
    text = config.read_text(encoding="utf-8")
    if ACTIVE_SKILLS_SCOPE_RE.search(text):
        return "already"
    if ANY_SKILLS_SCOPE_RE.search(text) and SKILLS_SCOPE_COMMENT not in text:
        return None
    if SKILLS_SCOPE_COMMENT in text:
        updated = text.replace(SKILLS_SCOPE_COMMENT, "skillsScope: project", 1)
    else:
        updated = text.rstrip("\n") + "\n\nskillsScope: project\n"
    write_atomic(config, updated)
    return "activated"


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


def find_openspec() -> list[str] | None:
    """Return the CLI command, preferring a global install over a local one.

    A project may keep the CLI in ``devDependencies``; that is a normal way to
    pin the version, and it must not be reported as "CLI not found". ``npx``
    is used only when ``node_modules`` already exists, so a missing install
    cannot silently turn into a network fetch.
    """
    global_cli = shutil.which("openspec")
    if global_cli:
        return [global_cli]
    local_cli = Path("node_modules") / ".bin" / "openspec"
    if local_cli.is_file():
        return [str(local_cli.resolve())]
    if (Path("node_modules") / ".bin").is_dir() and shutil.which("npx"):
        return ["npx", "--no-install", "openspec"]
    return None


# The template keeps its own specs and archived cycles so the framework is
# dogfooded and CI-checked here. A project generated from the template has no
# use for them: they describe the framework, not the product.
TEMPLATE_KEEP = {Path("openspec/specs/.gitkeep"), Path("openspec/changes/archive/.gitkeep")}
TEMPLATE_ROOTS = (Path("openspec/specs"), Path("openspec/changes"))


def template_artifacts() -> list[Path]:
    """Files under openspec/ that belong to the template, not to a new project."""
    found: list[Path] = []
    for root in TEMPLATE_ROOTS:
        if not root.is_dir():
            continue
        found.extend(
            path for path in sorted(root.rglob("*")) if path.is_file() and path not in TEMPLATE_KEEP
        )
    return found


def remove_template_artifacts() -> list[Path]:
    """Delete the template's own specs and archived cycles, keeping directories.

    Directories are kept because the CLI and the validator expect them, and
    empty ones left behind are pruned so the result looks like a fresh project.
    """
    removed: list[Path] = []
    for path in template_artifacts():
        path.unlink()
        removed.append(path)
    for root in TEMPLATE_ROOTS:
        if not root.is_dir():
            continue
        for directory in sorted(root.rglob("*"), reverse=True):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
    return removed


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


PRODUCT_TEST_RE = re.compile(r"^PRODUCT_TEST \?=.*$", re.MULTILINE)
README_STUB = """# {name}

A project built with OpenSpec and the feedback-loop framework.

- Process: see `AGENTS.md` (the entry point for people and agents).
- Checks: `make check` (feedback gates, OpenSpec validation, product tests;
  set `PRODUCT_TEST` in `Makefile`).
- Commit rules: `CONTRIBUTING.md`.
"""


def write_product_test(makefile: Path, command: str) -> bool:
    """Set ``PRODUCT_TEST ?= <command>`` in the Makefile; False when absent."""
    if not makefile.is_file():
        return False
    text = makefile.read_text(encoding="utf-8")
    if not PRODUCT_TEST_RE.search(text):
        return False
    line = f"PRODUCT_TEST ?= {command}".rstrip()
    write_atomic(makefile, PRODUCT_TEST_RE.sub(lambda _: line, text, count=1))
    return True


def write_readme_stub(name: str) -> list[str]:
    """Replace the template's landing page with the project's own README.

    The landing page tells a user how to create a project from the template;
    in the project it is noise. Only the fresh clone is rewritten, so a repeat
    run never touches a README the project has written.
    """
    write_atomic(Path("README.md"), README_STUB.format(name=name))
    changed = ["README.md"]
    translation = Path("README.ru.md")
    if translation.is_file():
        translation.unlink()
        changed.append("README.ru.md (removed)")
    return changed


def configure_output() -> None:
    """Line-buffer stdout so piped output keeps the script's action order.

    ``print`` is block-buffered when stdout is a pipe, while the child
    ``openspec`` process writes straight to the same pipe. Without this call the
    banner appears before the wrapper's own ``Running:`` line in CI logs, as if
    the script acted after the CLI. Guarded: ``reconfigure`` does not exist on
    every stream or Python implementation, and a replaced stream may refuse it.
    """
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is None:
        return
    try:
        reconfigure(line_buffering=True)
    except (ValueError, OSError):
        pass


def main(argv: list[str] | None = None) -> int:
    configure_output()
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
    parser.add_argument(
        "--keep-template-artifacts",
        action="store_true",
        help=(
            "keep the template's own specs and archived cycles; by default a "
            "generated project starts with an empty openspec/ tree"
        ),
    )
    parser.add_argument(
        "--product-test",
        metavar="CMD",
        help="the product's test command, run by `make check`",
    )
    known, passthrough = parser.parse_known_args(argv)

    openspec = find_openspec()
    if openspec is None:
        print(
            f"error: openspec CLI not found (required {format_version(MIN_OPENSPEC_VERSION)} "
            "+). Install it globally (https://openspec.dev/docs/installation) "
            "or add it to devDependencies (npm i -D @fission-ai/openspec).",
            file=sys.stderr,
        )
        return 1

    # Refuse a CLI that is too old before `openspec init` has any side
    # effects. An unparsable version string is only a warning: the output
    # format may change in future releases.
    probe = subprocess.run(
        [*openspec, "--version"], check=False, capture_output=True, text=True
    )
    version = parse_cli_version(probe.stdout + probe.stderr)
    if version is None:
        print(
            "warning: could not parse `openspec --version` output; "
            "version check skipped",
            file=sys.stderr,
        )
    elif not meets_minimum(version):
        print(
            f"error: openspec CLI {format_version(version)} is older than the "
            f"required minimum {format_version(MIN_OPENSPEC_VERSION)}; "
            "update the CLI and re-run this script",
            file=sys.stderr,
        )
        return 1

    command = [*openspec, "init", *passthrough]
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

    # The template-only ignore block is present only in a fresh clone of the
    # template. Seeing it is the one reliable signal that this repository is
    # still unmodified, which makes cleanup safe; a repeat run must never
    # delete a project's own specs.
    fresh_clone = False
    if not known.keep_ignored:
        gitignore = Path(".gitignore")
        found, _ = remove_template_block(gitignore)
        fresh_clone = found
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
        scope_status = activate_skills_scope(config)
        if scope_status == "activated":
            print("Activated skillsScope: project in openspec/config.yaml.")
        elif scope_status == "already":
            print("skillsScope: project already active in openspec/config.yaml.")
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

    # A generated project keeps the framework, not the framework's own specs
    # and archived cycles: they describe the template, not the product.
    if known.keep_template_artifacts:
        print("Kept template artifacts (--keep-template-artifacts).")
    elif not fresh_clone:
        print(
            "Kept template artifacts: this is not a fresh clone of the template"
            " (the template-only ignore block is already gone), so existing"
            " specs and changes are left untouched."
        )
    else:
        removed = remove_template_artifacts()
        if removed:
            print(f"Removed {len(removed)} template artifact(s):")
            for path in removed:
                print(f"  - {path}")
        else:
            print("No template artifacts to remove.")
        leftovers = template_artifacts()
        if leftovers:
            print(
                "error: template artifacts still present: "
                + ", ".join(str(path) for path in leftovers),
                file=sys.stderr,
            )
            return 1

    # The landing page belongs to the template repository, not to the project.
    if fresh_clone:
        changed = write_readme_stub(Path.cwd().name)
        print("Wrote the project README stub: " + ", ".join(changed))

    if known.product_test is not None:
        if not write_product_test(Path("Makefile"), known.product_test):
            print(
                "error: --product-test needs a `PRODUCT_TEST ?=` line in Makefile",
                file=sys.stderr,
            )
            return 1
        print(f"Set PRODUCT_TEST ?= {known.product_test} in Makefile.")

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
