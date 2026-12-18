"""The shell commands' internal way into ``scripts/_primitives.py`` (design §4).

``release-main.sh`` keeps its orchestration; the preconditions, the CHANGELOG
section and the publishing are reached through this entry point, so they are
plain Python functions with tests instead of shell snippets. The protocol is the
documented one: exit 0 on success, exit 1 for a refusal printed by
``report_refusal`` (``error: <condition>`` plus the indented remedy on stderr),
exit 2 for this entry point's own usage error.

This is **not** a public interface: the subcommands and their flags change with
the scripts that call them.

Python 3.9+, standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# The scripts directory, so a copy of scripts/ into a throwaway repository
# imports the same shared library the command modules do.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _primitives import (  # noqa: E402  (the path entry must come first)
    CHANGELOG_PATH,
    VERSION_PATH,
    Refusal,
    changelog_section,
    find_cli,
    git,
    make_say,
    pass_through,
    push_atomic,
    report_refusal,
    require_clean_tree,
    require_git_floor,
    require_tag_free,
    require_version_matches_changelog,
)

# The shell's banner: a maintainer reads one prefix, whichever language printed
# the line (design §4).
say = make_say("release-main")

SEMVER_PREFIX_RE = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")


# --- values ----------------------------------------------------------------


def read_version() -> str:
    """The release version from ``VERSION``, refusing a missing or odd value."""
    path = Path(VERSION_PATH)
    if not path.is_file():
        raise Refusal(
            f"no {VERSION_PATH} file",
            f"add {VERSION_PATH} with the version to release, then run again",
        )
    version = "".join(path.read_text(encoding="utf-8").split())
    if not SEMVER_PREFIX_RE.match(version):
        raise Refusal(
            f'{VERSION_PATH} does not look like semver: "{version}"',
            f"set {VERSION_PATH} to a release version such as 1.2.3",
        )
    return version


def require_tag_free_on(remote: str, version: str) -> None:
    """Refuse a tag that the remote already carries (design §3.3).

    The caller establishes that the tag is taken -- here by reading the listing
    -- and the shared sentence and exit code do the rest. A remote that cannot
    be listed is its own refusal: a tag check that silently passes would let a
    release build on a tag the push will reject.
    """
    tag = f"v{version}"
    listing = git("ls-remote", "--tags", remote, f"refs/tags/{tag}")
    if listing.returncode != 0:
        pass_through(listing)
        raise Refusal(
            f"cannot read the tags of {remote}",
            f"check {remote}, the credentials and the network, then run again; "
            "nothing was published",
        )
    if listing.stdout.strip():
        require_tag_free(
            tag,
            where=f"on {remote}",
            remedy=f"delete it there (git push {remote} :refs/tags/{tag}) or "
            f"bump {VERSION_PATH} above {version}",
        )


def create_local_tag(commit: str, version: str) -> str:
    """Annotate ``commit`` as ``v<version>``; on failure git's own words."""
    tag = f"v{version}"
    created = git("tag", "-a", tag, commit, "-m", version)
    if created.returncode != 0:
        pass_through(created)
        raise Refusal(
            f"git could not create the tag {tag} locally",
            f"nothing was published; fix the cause git reported above and run "
            "again",
        )
    return tag


# --- subcommands -----------------------------------------------------------


def command_git_floor() -> None:
    """Refuse a git below the floor before the shell makes its first git call."""
    require_git_floor()


def command_preflight(remote: str, branch: str) -> None:
    """The release's preconditions, in the order their refusals are read."""
    current = git("rev-parse", "--abbrev-ref", "HEAD")
    current_branch = current.stdout.strip()
    if current.returncode != 0 or not current_branch:
        pass_through(current)
        raise Refusal(
            "cannot determine the current branch",
            "run the release from a checkout of the branch to publish, not from "
            "a detached HEAD",
        )
    if current_branch == branch:
        raise Refusal(
            f"the release runs from the development branch, but the current "
            f"branch is {branch} itself",
            f"check out the branch whose history should be published; {branch} "
            "is the snapshot branch, not a development branch",
        )

    require_clean_tree()
    version = read_version()

    changelog = Path(CHANGELOG_PATH)
    if not changelog.is_file():
        raise Refusal(
            f"no {CHANGELOG_PATH}",
            f"add {CHANGELOG_PATH} with the {version} section at the top, then "
            "run again",
        )
    require_version_matches_changelog(
        version, changelog.read_text(encoding="utf-8")
    )

    tag = f"v{version}"
    if git("rev-parse", "-q", "--verify", f"refs/tags/{tag}").returncode == 0:
        require_tag_free(
            tag,
            where="locally",
            remedy=f"delete it (git tag -d {tag}) or bump {VERSION_PATH} above "
            f"{version}",
        )
    require_tag_free_on(remote, version)

    say(f"version {version}, tag {tag}")

    if git("merge-base", "--is-ancestor", "HEAD", current_branch).returncode != 0:
        raise Refusal(
            f"HEAD does not belong to branch {current_branch}",
            f"check out the commit on {current_branch} that should be released, "
            "then run again",
        )


def command_changelog_section(tree: str, version: str) -> None:
    """The release note, byte for byte what the removed heredoc printed (design §8)."""
    print(changelog_section(tree, version))


def command_publish_branch_and_tag(
    remote: str, branch: str, base: str, commit: str
) -> None:
    """One atomic, leased push: the branch and its tag together (design §9.2)."""
    version = read_version()
    require_tag_free_on(remote, version)
    tag = create_local_tag(commit, version)
    say("pushing 1 commit + 1 tag atomically")
    try:
        push_atomic(
            remote,
            [
                f"{commit}:refs/heads/{branch}",
                f"refs/tags/{tag}:refs/tags/{tag}",
            ],
            lease=f"{branch}:{base}",
            recheck=f"{remote}/{branch}",
        )
    except Refusal:
        # The rollback of a refused publish: a re-run's preflight must not find
        # the tag this run created.
        git("tag", "-d", tag)
        raise


def command_publish_tag(remote: str, commit: str) -> None:
    """The forge path's single-ref push, and the state it leaves on failure (§9.3)."""
    version = read_version()
    require_tag_free_on(remote, version)
    tag = create_local_tag(commit, version)
    pushed = git("push", remote, f"refs/tags/{tag}")
    if pushed.returncode != 0:
        pass_through(pushed)
        # The remedy below creates the tag by hand, so this run must not leave
        # its own copy behind.
        git("tag", "-d", tag)
        raise Refusal(
            f"the release is published as {commit} but the tag {tag} was not "
            "published",
            f"create it by hand and push it: git tag -a {tag} {commit} -m "
            f"{version} &&\ngit push {remote} refs/tags/{tag}",
        )


def command_find_openspec() -> None:
    """Print the CLI the shell callers should run (design §7)."""
    cli = find_cli()
    if not cli:
        raise Refusal(
            "the OpenSpec CLI was not found",
            "install it (see README.md \"Install\") or point OPENSPEC at it",
        )
    print(" ".join(cli))


# --- archive: Purpose of a new capability (design §1, D-008) ---------------

# Strict validate calls a Purpose under this length too brief.
PURPOSE_MIN_LENGTH = 50
PLACEHOLDER_RE = re.compile(r"^TBD - created by archiving change .*$", re.MULTILINE)
REQUIREMENT_RE = re.compile(r"^### Requirement:.*$", re.MULTILINE)


def first_added_requirement(delta: str) -> str:
    """The body of the delta's first ADDED requirement, as one sentence line."""
    added = re.search(r"^## ADDED Requirements\s*$", delta, re.MULTILINE)
    if not added:
        return ""
    section = delta[added.end():]
    following = re.search(r"^## ", section, re.MULTILINE)
    if following:
        section = section[: following.start()]
    header = REQUIREMENT_RE.search(section)
    if not header:
        return ""
    body = section[header.end():]
    stop = re.search(r"^#{1,4} ", body, re.MULTILINE)
    if stop:
        body = body[: stop.start()]
    paragraph = body.strip().split("\n\n")[0]
    return " ".join(paragraph.split())


def purpose_plan(change: str) -> dict[str, str]:
    """For each capability the change adds, the Purpose its main spec will get.

    Refuses before anything is archived when a new capability has no usable
    first ADDED requirement, so the archive never needs a manual edit.
    """
    specs = Path("openspec/changes") / change / "specs"
    plan: dict[str, str] = {}
    if not specs.is_dir():
        return plan
    for delta in sorted(specs.glob("*/spec.md")):
        capability = delta.parent.name
        if (Path("openspec/specs") / capability / "spec.md").is_file():
            continue
        purpose = first_added_requirement(delta.read_text(encoding="utf-8"))
        if len(purpose) < PURPOSE_MIN_LENGTH:
            raise Refusal(
                f"new capability {capability} has no usable Purpose: its first "
                f"ADDED requirement is missing or shorter than "
                f"{PURPOSE_MIN_LENGTH} characters",
                f"state what the capability does in the first ADDED requirement "
                f"of {delta}, then archive again",
            )
        plan[capability] = purpose
    return plan


def command_purpose_plan(change: str, out: str) -> None:
    Path(out).write_text(json.dumps(purpose_plan(change)), encoding="utf-8")


def command_purpose_fill(plan_path: str) -> None:
    """Replace the archive's placeholder Purpose with the planned sentence."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    for capability, purpose in plan.items():
        spec = Path("openspec/specs") / capability / "spec.md"
        if not spec.is_file():
            continue
        text = spec.read_text(encoding="utf-8")
        filled = PLACEHOLDER_RE.sub(lambda _: purpose, text, count=1)
        if filled != text:
            spec.write_text(filled, encoding="utf-8")
            print(f"purpose: {capability}: filled from its first requirement")


def command_strict_specs() -> None:
    """``openspec validate --all --strict``; refuse naming every failing item."""
    cli = find_cli()
    if not cli:
        raise Refusal(
            "the OpenSpec CLI was not found",
            "install it (see README.md \"Install\") or point OPENSPEC at it",
        )
    result = subprocess.run(
        [*cli, "validate", "--all", "--strict", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0:
        return
    failing: list[str] = []
    try:
        report = json.loads(result.stdout)
        failing = [
            f"{item.get('type', 'item')} {item.get('id')}"
            for item in report.get("items", [])
            if not item.get("valid", True)
        ]
    except ValueError:
        pass
    names = ", ".join(failing) or "(see openspec validate --all --strict)"
    raise Refusal(
        f"specs are not strict-valid after archiving: {names}",
        "fix them (openspec validate <name> --strict shows the issues); the "
        "change is already archived",
    )



# --- release tree self-check (design §2) -----------------------------------

# `remote-name: <text>` lines of the exclusion list name the template's
# development remotes: no shipped file may carry one. They live in that file,
# which is itself excluded, so this module never matches itself.
REMOTE_NAME_PREFIX = "remote-name:"
# Documents may mention a removed path only in the version history.
HISTORY_FILES = re.compile(r"(^|/)CHANGELOG[^/]*\.md$")
REFERENCE_FILES = re.compile(r"(\.md$|(^|/)Makefile$|^\.github/workflows/)")
# Directories kept by their markers even though their contents are excluded.
KEPT_DIRECTORIES = ("openspec/changes", "openspec/specs")
# Files the template drops but the user creates from a documented template, so
# shipped documents may name them: they are not links to a removed file.
USER_CREATED = ("openspec/backlog.md",)


def read_exclusions(path: str) -> tuple[list[str], list[str]]:
    """The excluded paths and the development remote names of the list."""
    paths: list[str] = []
    names: list[str] = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(REMOTE_NAME_PREFIX):
            names.append(line[len(REMOTE_NAME_PREFIX):].strip())
        else:
            paths.append(line.rstrip("/"))
    return paths, names


def release_tree_problems(
    tree: str, exclusions: list[str], remote_names: list[str]
) -> list[str]:
    """Excluded paths still in ``tree``, dev remote names, links to removed paths."""
    paths = git("ls-tree", "-r", "--name-only", tree).stdout.splitlines()
    problems: list[str] = []
    for path in paths:
        for entry in exclusions:
            if path == entry or path.startswith(entry + "/"):
                if path.endswith("/.gitkeep") and entry in KEPT_DIRECTORIES:
                    continue
                problems.append(f"{path}: excluded by {entry}")
    linkable = [
        entry for entry in exclusions
        if entry not in KEPT_DIRECTORIES + USER_CREATED and entry != "examples"
    ] + ["examples/"]
    for path in paths:
        text = subprocess.run(
            ["git", "cat-file", "-p", f"{tree}:{path}"],
            capture_output=True, check=False,
        ).stdout.decode("utf-8", errors="replace")
        for name in remote_names:
            if name in text:
                problems.append(f"{path}: names the development remote {name!r}")
        if REFERENCE_FILES.search(path) and not HISTORY_FILES.search(path):
            # An optional make include of a removed file is a no-op, not a link.
            body = "\n".join(
                line for line in text.splitlines()
                if not line.startswith("-include ")
            )
            for entry in linkable:
                if entry in body:
                    problems.append(f"{path}: refers to the removed {entry}")
    return problems


def command_release_tree_check(tree: str, exclude_file: str) -> None:
    problems = release_tree_problems(tree, *read_exclusions(exclude_file))
    if problems:
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        raise Refusal(
            "the release tree carries framework-development content",
            "remove or reword the files listed above, or update "
            f"{exclude_file}",
        )
    say("release tree self-check passed")


# --- the entry point -------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="_internal.py",
        description=(
            "Internal entry point called by scripts/release-main.sh and its "
            "sibling wrappers. Not a public interface: subcommands and flags "
            "change with the scripts that call them."
        ),
        epilog="exit 0 success, exit 1 refusal, exit 2 usage error",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    floor = subparsers.add_parser(
        "git-floor", help="refuse a git below the floor the commands need"
    )
    floor.set_defaults(handler=lambda args: command_git_floor())

    preflight = subparsers.add_parser(
        "preflight", help="the release's preconditions, in order"
    )
    preflight.add_argument("--remote", required=True)
    preflight.add_argument("--branch", required=True)
    preflight.set_defaults(
        handler=lambda args: command_preflight(args.remote, args.branch)
    )

    section = subparsers.add_parser(
        "changelog-section", help="print the release note for a tree and version"
    )
    section.add_argument("--tree", required=True)
    section.add_argument("--version", required=True)
    section.set_defaults(
        handler=lambda args: command_changelog_section(args.tree, args.version)
    )

    branch_and_tag = subparsers.add_parser(
        "publish-branch-and-tag", help="push a branch and its tag atomically"
    )
    branch_and_tag.add_argument("--remote", required=True)
    branch_and_tag.add_argument("--branch", required=True)
    branch_and_tag.add_argument("--base", required=True)
    branch_and_tag.add_argument("--commit", required=True)
    branch_and_tag.set_defaults(
        handler=lambda args: command_publish_branch_and_tag(
            args.remote, args.branch, args.base, args.commit
        )
    )

    tag = subparsers.add_parser("publish-tag", help="push one tag, for the forge path")
    tag.add_argument("--remote", required=True)
    tag.add_argument("--commit", required=True)
    tag.set_defaults(
        handler=lambda args: command_publish_tag(args.remote, args.commit)
    )

    openspec = subparsers.add_parser(
        "find-openspec", help="print the OpenSpec CLI the wrappers should run"
    )
    openspec.set_defaults(handler=lambda args: command_find_openspec())

    plan = subparsers.add_parser(
        "purpose-plan", help="plan new capabilities' Purpose before archiving"
    )
    plan.add_argument("--change", required=True)
    plan.add_argument("--out", required=True)
    plan.set_defaults(handler=lambda args: command_purpose_plan(args.change, args.out))

    fill = subparsers.add_parser(
        "purpose-fill", help="replace the archive's placeholder Purpose"
    )
    fill.add_argument("--plan", required=True)
    fill.set_defaults(handler=lambda args: command_purpose_fill(args.plan))

    strict = subparsers.add_parser(
        "strict-specs", help="openspec validate --all --strict, naming failures"
    )
    strict.set_defaults(handler=lambda args: command_strict_specs())

    tree_check = subparsers.add_parser(
        "release-tree-check", help="refuse a release tree with dev content"
    )
    tree_check.add_argument("--tree", required=True)
    tree_check.add_argument("--exclude-file", required=True)
    tree_check.set_defaults(
        handler=lambda args: command_release_tree_check(args.tree, args.exclude_file)
    )

    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except Refusal as refusal:
        return report_refusal(refusal)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
