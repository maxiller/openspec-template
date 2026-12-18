"""The primitives the release, the publication and the bootstrap share.

One ``git()``, one ``Refusal`` with its one printer, one ``say`` factory, one
CHANGELOG-section rule, the shared preconditions, the git floor and the atomic
branch-and-tag push. Every command keeps its own parsing, its own guards that
only it can meet, and its own banner (design §2, §3).

Nothing here imports a command module: ``publish_product``, ``bootstrap`` and
``release-main.sh`` are callers. The initialiser is loaded once, by path, the way
``bootstrap.py`` loads it, so a copy of ``scripts/`` into a throwaway repository
works whether this module is imported through ``sys.path`` or loaded by path.

Python 3.9+, standard library only.
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

VERSION_PATH = "VERSION"
CHANGELOG_PATH = "CHANGELOG.md"

SECTION_RE = re.compile(r"^## \[([0-9][0-9.]*)\]", re.MULTILINE)

# The floor and its remedy live here (D-017): the setup command imports and
# re-exports both instead of owning a second definition.
MIN_GIT_VERSION = (2, 30, 0)
GIT_REMEDY = (
    "install git 2.30 or newer (macOS: `brew install git`; "
    "Debian: `apt install git`)"
)

_INITIALISER = Path(__file__).resolve().parent / "init_project.py"


def _load_initialiser() -> object:
    spec = importlib.util.spec_from_file_location("init_project", _INITIALISER)
    if spec is None or spec.loader is None:  # pragma: no cover - defensive
        raise SystemExit(f"error: cannot load {_INITIALISER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


init_project = _load_initialiser()

parse_cli_version = init_project.parse_cli_version
format_version = init_project.format_version
meets_minimum = init_project.meets_minimum
find_openspec = init_project.find_openspec


class Refusal(Exception):
    """A refusal: the named condition, the remedy, and the exit code."""

    def __init__(self, condition: str, remedy: str, code: int = 1) -> None:
        super().__init__(condition)
        self.condition = condition
        self.remedy = remedy
        self.code = code


def report_refusal(refusal: Refusal) -> int:
    """The one printer: ``error: <condition>`` and the indented remedy, to stderr."""
    print(f"error: {refusal.condition}", file=sys.stderr)
    for line in refusal.remedy.splitlines():
        print(f"  {line}", file=sys.stderr)
    return refusal.code


def make_say(program: str):
    """The per-program banner: ``say = make_say("publish-product")``."""

    def say(message: str) -> None:
        print(f"{program}: {message}")

    return say


def git(
    *args: str,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run git with an argv list -- never through a shell (D-018)."""
    return subprocess.run(
        ["git", *args],
        cwd=cwd,
        input=stdin_text,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def pass_through(result: subprocess.CompletedProcess) -> None:
    """Show git's own stderr unchanged; it is where git explains a refusal."""
    text = (result.stderr or "").strip()
    if text:
        print(text, file=sys.stderr)


def blob_at(tree: str, path: str) -> str | None:
    """The blob at ``tree:path``, or ``None`` when the tree has no such path."""
    result = git("cat-file", "blob", f"{tree}:{path}")
    if result.returncode != 0:
        return None
    return result.stdout


def top_section_version(text: str) -> str | None:
    """The version of the first ``## [x.y.z]`` heading, or ``None``."""
    match = SECTION_RE.search(text)
    return match.group(1) if match else None


def section_text(text: str, version: str) -> str:
    """The body of the ``## [version]`` section, without its heading (D-013).

    The single rule both commands use for a release note: the section runs to the
    next ``## [`` heading or the end of the file, and is stripped. A version with
    no section yields an empty string -- neither command invents text for it.
    """
    pattern = re.compile(
        r"^## \[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)",
        re.M | re.S,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def changelog_section(tree: str, version: str) -> str:
    """The release note for ``version`` from ``tree:CHANGELOG.md``."""
    text = blob_at(tree, CHANGELOG_PATH)
    if text is None:
        return ""
    return section_text(text, version)


def require_clean_tree() -> None:
    """Refuse a dirty working tree; its listing is part of the condition."""
    status = git("status", "--porcelain")
    if status.returncode != 0:
        raise Refusal(
            "cannot read the working tree state",
            "run `git status` to see what git reports, then run the command again",
        )
    listing = status.stdout.rstrip("\n")
    if listing:
        raise Refusal(
            "the working tree is dirty; commit or discard the changes:\n" + listing,
            "commit the changes or discard them, then run again",
        )


def require_version_matches_changelog(version: str, changelog_text: str) -> None:
    """Refuse a version that disagrees with the top CHANGELOG section.

    The comparison only: a missing VERSION or CHANGELOG stays each command's own
    refusal, because the subjects differ (a working tree, a published tree).
    """
    top = top_section_version(changelog_text)
    if top == version:
        return
    raise Refusal(
        f"VERSION ({version}) does not match the top {CHANGELOG_PATH} section "
        f"({top or 'none'})",
        f"add a '## [{version}]' section at the top of {CHANGELOG_PATH}, or fix "
        f"{VERSION_PATH}",
    )


def require_tag_free(tag: str, *, where: str, remedy: str) -> None:
    """Refuse a tag that is already taken at ``where``.

    ``where`` is the location noun the sentence prints (``locally``, ``on
    origin``, ``on the product remote``). The caller establishes that the tag is
    taken there -- a local ref, or a listing it already read -- because that
    lookup is the only part that differs between the two places; the sentence, the
    remedy and the exit code are shared.
    """
    raise Refusal(f"tag {tag} already exists {where}", remedy)


def require_git_floor() -> None:
    """Refuse a git below ``MIN_GIT_VERSION`` before the command does any work."""
    required = format_version(MIN_GIT_VERSION)
    if shutil.which("git") is None:
        raise Refusal(
            "git is not installed; this command needs git " + required,
            GIT_REMEDY,
        )
    result = git("--version")
    text = (result.stdout or "").strip()
    version = parse_cli_version(text) if text else None
    if result.returncode == 0 and version and meets_minimum(version, MIN_GIT_VERSION):
        return
    found = format_version(version) if version else (text or "an unknown version")
    raise Refusal(
        f"git {found} is older than the {required} this command needs",
        GIT_REMEDY,
    )


def push_atomic(
    remote: str, refspecs: list[str], *, lease: str, recheck: str
) -> None:
    """Publish ``refspecs`` to ``remote`` in one atomic, leased push (D-014).

    ``lease`` is ``branch:sha``; ``recheck`` is the noun the failure remedy tells
    the reader to re-read before retrying.
    """
    pushed = git(
        "push",
        "--atomic",
        f"--force-with-lease={lease}",
        remote,
        *refspecs,
    )
    if pushed.returncode == 0:
        return
    detail = (pushed.stderr or "") + (pushed.stdout or "")
    pass_through(pushed)
    if "does not support --atomic" in detail:
        raise Refusal(
            "the product remote does not support atomic push; branch and tag "
            "cannot be published together",
            "publish to a server whose git supports atomic push (git 2.4+ on "
            "both ends); nothing was published by this run",
        )
    raise Refusal(
        "the atomic push failed; nothing was published (branch and tag are "
        "updated together or not at all)",
        f"re-read {recheck} before retrying: it may have moved while this "
        "run was building, for example when another publisher pushed first -- "
        "rerun --dry-run to see the state, then publish again",
    )


def find_cli() -> list[str] | None:
    """The OpenSpec CLI: ``$OPENSPEC``, then the initialiser's own rule (D-015)."""
    override = os.environ.get("OPENSPEC", "").strip()
    if override:
        return [override]
    return init_project.find_openspec()
