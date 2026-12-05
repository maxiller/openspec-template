#!/usr/bin/env python3
"""Verify a clone's machine state and converge what a clone cannot carry.

A ``git clone`` carries the repository, not the machine: the process gate is a git
setting, the OpenSpec workflow set is machine configuration, and the CLI minimum is
checked only at initialisation. This command reports every gap in one run and
converges the two settings a clone cannot carry.

Design: ``openspec/changes/dev-environment-bootstrap/design.md`` (D-008 … D-018).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import os
import shutil
import subprocess
import sys
from pathlib import Path

USAGE = """usage: sh scripts/bootstrap.sh [--dry-run]

  (no flag)   verify the machine and converge the settings a clone cannot carry
  --dry-run   print the same report plus what it would write, and write nothing
"""

# The values that belong to the initialiser are imported, never copied (D-012).
_INITIALISER = Path(__file__).resolve().parent / "init_project.py"


def _load_initialiser() -> object:
    spec = importlib.util.spec_from_file_location("init_project", _INITIALISER)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise SystemExit(f"error: cannot load {_INITIALISER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


init_project = _load_initialiser()

HOOKS_PATH = init_project.HOOKS_PATH
MIN_OPENSPEC_VERSION = init_project.MIN_OPENSPEC_VERSION
MARKER_START = init_project.MARKER_START
parse_cli_version = init_project.parse_cli_version
format_version = init_project.format_version
meets_minimum = init_project.meets_minimum
find_openspec = init_project.find_openspec

# Values this command owns: the rest of the compatibility matrix and the workflow set.
MIN_GIT_VERSION = (2, 30, 0)
MIN_PYTHON_VERSION = (3, 9)
MIN_NODE_VERSION = (22, 20, 0)
CORE_WORKFLOWS = (
    "propose",
    "explore",
    "apply",
    "update",
    "sync",
    "archive",
)
REQUIRED_WORKFLOWS = CORE_WORKFLOWS + ("verify",)
PROFILE_FOR_CUSTOM_WORKFLOWS = "custom"

OK = "ok"
GAP = "gap"
ADVICE = "advice"
UNVERIFIED = "unverified"

EXIT_READY = 0
EXIT_NOT_READY = 1
EXIT_USAGE = 2

# T-017: `openspec update` reports this and exits 0 when it has no configured tool.
NO_TOOLS_RE = re.compile(
    r"no configured tools|nothing to update|Run \"openspec init\"", re.IGNORECASE
)

# D-017: a setup command must not reach a registry or send telemetry.
OPENSPEC_ENV = {"OPENSPEC_NO_UPDATE_CHECK": "1", "OPENSPEC_TELEMETRY": "0"}


class Refusal(Exception):
    """A condition that stops the run before it can report readiness."""

    def __init__(self, condition: str, remedy: str) -> None:
        super().__init__(condition)
        self.condition = condition
        self.remedy = remedy


class Row:
    """One prerequisite, as the report prints it (D-008)."""

    def __init__(
        self,
        key: str,
        verdict: str,
        found: str,
        required: str = "",
        note: str = "",
    ) -> None:
        self.key = key
        self.verdict = verdict
        self.found = found
        self.required = required
        self.note = note


def say(message: str) -> None:
    print(f"bootstrap: {message}")


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )


# A setup command must not hang: `openspec update` blocks when it cannot reach a
# registry (design P9), so every call carries a deadline and a timeout is a refusal.
CLI_TIMEOUT = 120


def openspec(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    cli = find_openspec()
    if cli is None:
        raise Refusal(
            "the openspec CLI was not found on PATH",
            "install it as README.md \"How to use\" documents: " + OPENSPEC_INSTALL,
        )
    try:
        return subprocess.run(
            [*cli, *command],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=CLI_TIMEOUT,
            env=dict(os.environ, **OPENSPEC_ENV),
        )
    except subprocess.TimeoutExpired:
        raise Refusal(
            f"the openspec CLI did not answer within {CLI_TIMEOUT}s: {' '.join(command)}",
            "it is most likely trying to reach a registry; check the network, then run "
            "the command again",
        ) from None


def have_git() -> bool:
    return shutil.which("git") is not None


def repository_root() -> Path:
    """The clone's root; without git, the working directory is the best available root.

    T-012: a missing git must not stop the other rows from being evaluated (AC-3), so
    it becomes a row like any other and the root falls back to the current directory.
    """
    if not have_git():
        return Path.cwd()
    result = git("rev-parse", "--show-toplevel")
    root = result.stdout.strip()
    if result.returncode != 0 or not root:
        raise Refusal(
            "not inside a git work tree",
            "run this from inside the clone you want to prepare",
        )
    return Path(root)


def require_initialised(root: Path) -> None:
    """D-014: the template-only marker is the repository's own 'never initialised' signal."""
    ignore = root / ".gitignore"
    text = ignore.read_text(encoding="utf-8") if ignore.is_file() else ""
    if MARKER_START in text:
        raise Refusal(
            "this clone has not been initialised",
            "run `sh scripts/init-project.sh` first: this clone is still the template, "
            "and the environment is set up for a project",
        )


def parse_version(text: str) -> tuple[int, ...] | None:
    return parse_cli_version(text)


def version_row(
    key: str, text: str, minimum: tuple[int, ...], verdict: str, remedy: str = ""
) -> Row:
    required = format_version(minimum)
    version = parse_version(text)
    if version is None:
        # R-005: an unparsable version is reported raw and never called a gap of
        # its own — the reporting problem is visible without failing the machine.
        return Row(key, ADVICE, text.strip() or "unknown", required, "unparsable version")
    if meets_minimum(version, minimum):
        return Row(key, OK, format_version(version), required)
    return Row(key, verdict, format_version(version), required, remedy)


GIT_REMEDY = "install git 2.30 or newer (macOS: `brew install git`; Debian: `apt install git`)"
PYTHON_REMEDY = "install Python 3.9 or newer and re-run with it (the check uses the interpreter running this command)"
OPENSPEC_INSTALL = "curl -fsSL https://openspec.dev/cli/install.sh | sh"
OPENSPEC_UPGRADE = "npm install -g @fission-ai/openspec@latest (or the install script above)"
HOOKS_REMEDY = "this run sets it; to do it by hand: git config core.hooksPath .githooks"
WORKFLOWS_REMEDY = "this run adds them; to do it by hand: openspec config set workflows and openspec config set profile custom"


def check_git(root: Path) -> Row:
    if shutil.which("git") is None:
        return Row("git", GAP, "absent", format_version(MIN_GIT_VERSION), GIT_REMEDY)
    result = git("--version")
    if result.returncode != 0 or not result.stdout.strip():
        return Row("git", GAP, "absent", format_version(MIN_GIT_VERSION), GIT_REMEDY)
    return version_row("git", result.stdout, MIN_GIT_VERSION, GAP, GIT_REMEDY)


def check_python(root: Path) -> Row:
    version = sys.version_info
    found = f"{version.major}.{version.minor}"
    minimum = format_version(MIN_PYTHON_VERSION)
    if (version.major, version.minor) >= MIN_PYTHON_VERSION:
        return Row("python3", OK, f"{found}.{version.micro}", minimum)
    return Row("python3", GAP, found, minimum, PYTHON_REMEDY)


def check_openspec(root: Path) -> tuple[Row, bool]:
    """The CLI row, and whether the CLI answered at all."""
    cli = find_openspec()
    if cli is None:
        return Row(
            "openspec",
            GAP,
            "absent",
            format_version(MIN_OPENSPEC_VERSION),
            "install: " + OPENSPEC_INSTALL,
        ), False
    result = openspec(["--version"], root)
    text = (result.stdout or result.stderr).strip()
    if result.returncode != 0 or not text:
        return Row(
            "openspec", GAP, "unreadable", format_version(MIN_OPENSPEC_VERSION), OPENSPEC_UPGRADE
        ), False
    return version_row("openspec", text, MIN_OPENSPEC_VERSION, GAP, OPENSPEC_UPGRADE), True


def check_node(root: Path) -> Row:
    found = shutil.which("node")
    if found is None:
        return Row(
            "node",
            ADVICE,
            "absent",
            format_version(MIN_NODE_VERSION),
            "only needed for `npm install -g @fission-ai/openspec` (D-013)",
        )
    result = subprocess.run(
        ["node", "--version"], capture_output=True, text=True, check=False
    )
    return version_row("node", result.stdout, MIN_NODE_VERSION, ADVICE)


def check_hooks(root: Path) -> tuple[Row, bool]:
    if not have_git():
        return (
            Row("hooks-path", GAP, "unknown", HOOKS_PATH, GIT_REMEDY + "; then run again"),
            False,
        )
    result = git("config", "--get", "core.hooksPath", cwd=root)
    current = result.stdout.strip()
    installed = current == HOOKS_PATH
    row = Row(
        "hooks-path",
        OK if installed else GAP,
        current or "unset",
        HOOKS_PATH,
        "" if installed else HOOKS_REMEDY,
    )
    return row, installed


def read_workflows(root: Path) -> tuple[list[str] | None, str]:
    """The machine's workflow list, or ``None`` with the reason it is unusable.

    D-023: "no value yet" and "cannot be read" are not separable from the CLI's exit
    code — probe P3 and the verify step's T-008 both show one exit code with empty
    stdout for a missing ``workflows`` key and for a corrupted file. So the row does
    not classify; it *converges and then verifies*, and a write the CLI refuses is the
    failure signal.
    """
    result = openspec(["config", "get", "workflows"], root)
    if result.returncode != 0 or not result.stdout.strip():
        return None, "no value the CLI can read"
    try:
        parsed = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None, "the CLI answered something that is not JSON"
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        return None, "the CLI answered something that is not a list of names"
    return parsed, ""


def read_profile(root: Path) -> str | None:
    result = openspec(["config", "get", "profile"], root)
    text = result.stdout.strip()
    return text or None


def union_of(workflows: list[str]) -> list[str]:
    return list(workflows) + [name for name in REQUIRED_WORKFLOWS if name not in workflows]


def check_workflows(root: Path) -> tuple[Row, list[str] | None]:
    """The workflow row, and the list this run must write (None when nothing is needed)."""
    workflows, reason = read_workflows(root)
    required = ", ".join(REQUIRED_WORKFLOWS)
    if workflows is None:
        return (
            Row(
                "workflows",
                GAP,
                reason,
                required,
                "this run writes the list, the profile and materialises them "
                "(" + WORKFLOWS_REMEDY.split("; ")[1] + ")",
            ),
            list(REQUIRED_WORKFLOWS),
        )

    profile = read_profile(root)
    missing = [name for name in REQUIRED_WORKFLOWS if name not in workflows]
    profile_ok = profile == PROFILE_FOR_CUSTOM_WORKFLOWS
    if not missing and profile_ok:
        return Row("workflows", OK, f"{len(workflows)} configured, profile {profile}"), None

    reasons = []
    if missing:
        reasons.append("missing: " + ", ".join(missing))
    if not profile_ok:
        reasons.append(
            f"profile is {profile or 'unset'}, which ignores the stored list (D-010)"
        )
    return (
        Row("workflows", GAP, "; ".join(reasons), required, WORKFLOWS_REMEDY),
        union_of(workflows),
    )


def install_hooks(root: Path) -> None:
    if not (root / HOOKS_PATH / "pre-commit").is_file():
        raise Refusal(
            f"{HOOKS_PATH}/pre-commit is missing",
            "restore it from the repository, then run this command again",
        )
    result = git("config", "core.hooksPath", HOOKS_PATH, cwd=root)
    if result.returncode != 0:
        detail = (result.stderr or "").strip() or "git refused the write"
        raise Refusal(
            f"cannot write core.hooksPath ({detail})",
            "make the clone's git configuration writable, then run again",
        )
    say(f"wrote core.hooksPath = {HOOKS_PATH}")


def write_workflows(root: Path, workflows: list[str], profile: str) -> None:
    """D-010: the list first, then the profile — the order is load-bearing."""
    result = openspec(["config", "set", "workflows", json.dumps(workflows)], root)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise Refusal(
            f"cannot set the workflow list ({detail or 'the CLI refused it'})",
            "run it yourself: openspec config set workflows '"
            + json.dumps(workflows)
            + "'"
            + " — nothing else was changed",
        )
    say(f"wrote workflows = {', '.join(workflows)}")

    result = openspec(["config", "set", "profile", profile], root)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise Refusal(
            f"cannot set profile {profile} ({detail or 'the CLI refused it'})",
            f"run it yourself: openspec config set profile {profile}",
        )
    say(f"wrote profile = {profile}")


def update_materialises(root: Path, dry_run: bool) -> None:
    """D-023/T-009: a configured workflow that was never materialised is not ready.

    ``openspec update`` is the only thing that turns the configured set into usable
    workflows, so a converge run always asks it, and a failure is a refusal — a run
    that skipped it would report readiness over a missing ``verify``.
    """
    if dry_run:
        say("would run: openspec update")
        return
    before = git("status", "--porcelain", cwd=root).stdout
    result = openspec(["update"], root)
    text = (result.stdout or result.stderr).strip()
    if text:
        say(text.splitlines()[-1])
    if result.returncode != 0:
        raise Refusal(
            "openspec update failed, so the workflow set is not materialised",
            "run `openspec update` yourself and fix what it reports; this command "
            "will not report the environment ready until it succeeds",
        )
    # T-017: `openspec update` exits 0 when it has no configured tool to write the
    # skills for, so the exit code alone is not proof of materialisation.
    if NO_TOOLS_RE.search(text):
        raise Refusal(
            "openspec update had no configured tools, so nothing was materialised",
            "give the CLI a tool once: `openspec init --scope global --tools <tool>` "
            "(for example `zed`), then run this command again",
        )
    after = git("status", "--porcelain", cwd=root).stdout
    before_paths = {line[3:] for line in before.splitlines()}
    changed = sorted({line[3:] for line in after.splitlines()} - before_paths)
    if changed:
        for path in changed:
            say(f"changed by the update: {path}")
        raise Refusal(
            "openspec update changed tracked files",
            "review and commit them, then run this command again — this command "
            "never commits on your behalf",
        )


def report(rows: list[Row]) -> None:
    for row in rows:
        suffix = f" (required {row.required})" if row.required else ""
        note = f" — {row.note}" if row.note else ""
        say(f"{row.key:<12} {row.verdict:<10} {row.found}{suffix}{note}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("-h", "--help", action="store_true")
    try:
        options, unknown = parser.parse_known_args(argv)
    except SystemExit:
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE
    if options.help:
        print(USAGE)
        return EXIT_READY
    if unknown:
        print(f'error: unknown argument "{unknown[0]}"', file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE

    try:
        root = repository_root()
        require_initialised(root)

        rows = [check_git(root), check_python(root)]
        cli_row, cli_answers = check_openspec(root)
        rows.append(cli_row)
        rows.append(check_node(root))

        hooks_row, hooks_ok = check_hooks(root)
        rows.append(hooks_row)

        if cli_answers:
            flows_row, pending_workflows = check_workflows(root)
        else:
            flows_row, pending_workflows = (
                Row(
                    "workflows",
                    UNVERIFIED,
                    "unknown",
                    ", ".join(REQUIRED_WORKFLOWS),
                    "the CLI is not usable, so the workflow set cannot be read",
                ),
                None,
            )
        rows.append(flows_row)

        report(rows)
        if not have_git():
            # T-012: nothing can be converged without git, but every other row is
            # reported first so the developer fixes the machine in one pass.
            print(
                "error: git was not found on PATH, so nothing was changed",
                file=sys.stderr,
            )
            print(f"  {GIT_REMEDY}", file=sys.stderr)
            return EXIT_NOT_READY
        gaps = [row for row in rows if row.verdict in (GAP, UNVERIFIED)]
        advice = [row for row in rows if row.verdict == ADVICE]
        unverified = [row for row in rows if row.verdict == UNVERIFIED]

        if options.dry_run:
            if pending_workflows is not None:
                say(f"would write workflows = {', '.join(pending_workflows)}")
                say(f"would write profile = {PROFILE_FOR_CUSTOM_WORKFLOWS}")
            if not hooks_ok:
                say(f"would write core.hooksPath = {HOOKS_PATH}")
            say("would run: openspec update")
            say(
                f"{len(gaps)} gap(s), {len(advice)} advice; "
                + ("environment WOULD BE ready" if not gaps else "environment is NOT ready")
            )
            return EXIT_READY if not gaps else EXIT_NOT_READY

        # D-011/D-019: a state the run could not read is never converged over.
        if unverified:
            say("environment is NOT ready, and nothing was written")
            return EXIT_NOT_READY

        wrote_anything = False
        if pending_workflows is not None:
            try:
                write_workflows(root, pending_workflows, PROFILE_FOR_CUSTOM_WORKFLOWS)
            except Refusal:
                # AC-6: a workflow value that cannot be used is reported as unverified,
                # not as a plain gap, and the failure is a refusal.
                say(
                    "workflows    unverified "
                    + (flows_row.found or "unusable")
                    + " — the CLI could not be given the list"
                )
                raise
            wrote_anything = True
        # T-009: materialisation is part of readiness, so it is asked every converge run.
        update_materialises(root, dry_run=False)
        if not hooks_ok:
            install_hooks(root)
            wrote_anything = True

        # Re-read what this run was able to change; readiness is never claimed on a
        # row it could not confirm.
        remaining: list[Row] = []
        for row in rows:
            if row.key == "workflows":
                new_row, still_pending = check_workflows(root)
                if new_row.verdict != OK or still_pending is not None:
                    remaining.append(new_row)
            elif row.key == "hooks-path":
                new_row, installed = check_hooks(root)
                if not installed:
                    remaining.append(new_row)
            elif row.verdict in (GAP, UNVERIFIED):
                remaining.append(row)

        if remaining:
            say("still not ready:")
            report(remaining)
            return EXIT_NOT_READY

        if wrote_anything:
            say(f"0 gaps, {len(advice)} advice; environment is ready")
        else:
            say(
                f"0 gaps, {len(advice)} advice; nothing needed to change, "
                "environment is ready"
            )
        return EXIT_READY
    except Refusal as refusal:
        print(f"error: {refusal.condition}", file=sys.stderr)
        print(f"  {refusal.remedy}", file=sys.stderr)
        return EXIT_NOT_READY


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
