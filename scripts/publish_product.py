#!/usr/bin/env python3
"""Publish the product to its own repository (opt-in through ``publish.yaml``).

A project either publishes a product or it does not. A ``publish.yaml`` at the
repository root means "this project publishes a product"; its absence means
single-repository mode, and the command then refuses with a message naming the
manifest path.

What a publication is: the manifest's ``source`` directory, published at the
product root with that prefix stripped, plus the optional ``readme``/``license``
overrides. The tree is assembled from ``HEAD`` in a temporary ``GIT_INDEX_FILE``
-- the working tree and the real index are never read or written -- committed
with ``git commit-tree``, tagged with an annotated tag object from ``git mktag``,
and pushed as one ``--atomic --force-with-lease`` push. No local ref is created:
the product version and the framework version are independent, so a local
``refs/tags/vX.Y.Z`` would collide with the framework's own tag.

Every refusal is ``error: <condition>`` plus an indented remedy on stderr and
exits 1; a usage error exits 2; success and a dry run exit 0. The condition line
is the stable contract (the tests assert it); the remedy line may be reworded.

Usage:
    sh scripts/publish-product.sh --dry-run   # print the plan, publish nothing
    sh scripts/publish-product.sh             # publish branch and tag

Python 3.9+, standard library only, no network beyond git itself.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

MANIFEST = "publish.yaml"
PRODUCT_BRANCH = "main"
PRODUCT_BRANCH_REF = "refs/heads/" + PRODUCT_BRANCH
VERSION_PATH = "VERSION"
CHANGELOG_PATH = "CHANGELOG.md"
# The canonical empty tree, so a first publication has something to diff against.
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

# Development content (D-017), the full rule: a path is development content when
# it is equal to a listed directory, inside one, or an ancestor of one.
DEV_DIRS = ("openspec", ".agents", "scripts", "docs")
DEV_FILES = ("AGENTS.md",)
DEV_FILE_PREFIX = "CONTRIBUTING"

# The build-tree check is scoped (D-019): these are refused only at the product
# root, because a product may legitimately have its own ``docs/`` or ``scripts/``.
DEV_ROOT_DIRS = ("openspec", ".agents")
DEV_ROOT_FILES = ("AGENTS.md",)
DEV_ROOT_FILE_PREFIX = "CONTRIBUTING"
FEEDBACK_ITER_RE = re.compile(r"^iter-\d+$")
FEEDBACK_FILES = ("ledger.md", "waiver.md")

KNOWN_FIELDS = ("allow_local", "license", "readme", "remote", "source")
REQUIRED_FIELDS = ("source", "remote")
# The one manifest field that enables the unsafe branch; everything else is inert.
BOOLEAN_FIELDS = ("allow_local",)
TRUE_WORDS = ("true", "yes", "on", "1")
FALSE_WORDS = ("false", "no", "off", "0")
# Hosts of a `file:` URL (and of a loopback form in general) that mean *this*
# machine rather than a remote share (D-030).
LOCAL_HOST_NAMES = ("", "localhost")
# Overrides publish exactly one file each, at a fixed product path (D-011).
OVERRIDES = (("readme", "README.md"), ("license", "LICENSE"))

SYMLINK_MODE = "120000"
GITLINK_MODE = "160000"

USAGE = """usage: sh scripts/publish-product.sh [--dry-run]

Publish the product (the manifest's source root) to its own repository.

  --dry-run      print the plan -- tree, file list, diff -- and publish nothing
  -h, --help     print this help

Without --dry-run the branch and the tag are created and pushed in one atomic
push. A project without publish.yaml does not publish a product.
"""

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SECTION_RE = re.compile(r"^## \[([0-9][0-9.]*)\]", re.MULTILINE)
KEY_VALUE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):[ \t]*(.*)$")
LIST_ITEM_RE = re.compile(r"^-[ \t]+\S")
INLINE_COMMENT_RE = re.compile(r"\s+#")
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")
URL_USERINFO_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.\-]*)://([^/@\s]+@)(.*)$")
CREDENTIAL_SCHEMES = ("http", "https")
# Two URL shapes git accepts, for the comparison-only canonical form (D-027):
# `scheme://[userinfo@]host[:port]/path` and the scp-like `[user@]host:path`.
REMOTE_SCHEME_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9+.\-]*)://(?:[^/@\s]+@)?([^/\s]*)(.*)$"
)
REMOTE_SCP_RE = re.compile(r"^(?:[^@/\s]+@)?([^@/:\s]+):(?!//)(.+)$")
# A port that git omits in practice: `https://host/x` and `https://host:443/x`
# are the same remote (D-027).
DEFAULT_PORTS = {"https": "443", "http": "80", "ssh": "22"}


class Refusal(Exception):
    """A refusal: the named condition, the remedy, and the exit code."""

    def __init__(self, condition: str, remedy: str, code: int = 1) -> None:
        super().__init__(condition)
        self.condition = condition
        self.remedy = remedy
        self.code = code


def git(
    *args: str,
    env: dict[str, str] | None = None,
    stdin_text: str | None = None,
) -> subprocess.CompletedProcess:
    """Run git with an argv list -- never through a shell (D-018)."""
    return subprocess.run(
        ["git", *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def say(message: str) -> None:
    print(f"publish-product: {message}")


def pass_through(result: subprocess.CompletedProcess) -> None:
    """Show git's own stderr unchanged; it is where git explains a refusal."""
    text = (result.stderr or "").strip()
    if text:
        print(text, file=sys.stderr)


def parse_arguments(argv: list[str]) -> tuple[bool, bool]:
    """Guard 1: only --dry-run and -h/--help exist."""
    dry_run = False
    want_help = False
    for argument in argv:
        if argument == "--dry-run":
            dry_run = True
        elif argument in ("-h", "--help"):
            want_help = True
        else:
            raise Refusal(
                f'unknown argument "{argument}"',
                "run with --help for the usage",
                2,
            )
    return dry_run, want_help


def repository_root() -> str:
    """Guard 2: the command only makes sense inside a git work tree."""
    result = git("rev-parse", "--show-toplevel")
    root = result.stdout.strip()
    if result.returncode != 0 or not root:
        raise Refusal(
            "not inside a git work tree",
            "run this command from inside the development repository",
        )
    return root


def read_manifest() -> tuple[dict[str, str], dict[str, int]]:
    """Guards 3 and 4: the manifest exists and fits the restricted subset (D-010).

    Returns the values and, for every field, the line it was written on, so a
    value-level refusal can name the line the way the parser does (T-019).
    """
    path = Path(MANIFEST)
    if not path.is_file():
        raise Refusal(
            f"no publication manifest at {MANIFEST}",
            "this project is in single-repository mode and does not publish a "
            'product; see README.md "Release"',
        )

    values: dict[str, str] = {}
    first_line: dict[str, int] = {}
    known = ", ".join(KNOWN_FIELDS)
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if LIST_ITEM_RE.match(raw):
            raise Refusal(
                f"{MANIFEST} line {number}: list items are not supported; "
                "every field is a single value",
                'write the field as "key: value"; see examples/product-publication/publish.yaml',
            )
        match = KEY_VALUE_RE.match(raw)
        if not match:
            raise Refusal(
                f'{MANIFEST} line {number}: expected "key: value" or "- item", '
                f'found "{stripped}"',
                "the manifest format is restricted to top-level `key: value` lines, "
                "`- item` list lines, `#` comments and blank lines",
            )
        key = match.group(1)
        value = INLINE_COMMENT_RE.split(match.group(2), maxsplit=1)[0].strip()
        if key not in KNOWN_FIELDS:
            raise Refusal(
                f'{MANIFEST}: unknown field "{key}"; known fields: {known} '
                f'(line {number})',
                "remove the field or fix its spelling; the manifest has no nested keys",
            )
        if key in values:
            raise Refusal(
                f'{MANIFEST}: "{key}" appears twice (lines {first_line[key]} and {number})',
                "keep one entry per field",
            )
        values[key] = value
        first_line[key] = number

    for field in REQUIRED_FIELDS:
        if field not in values:
            raise Refusal(
                f'{MANIFEST}: "{field}" is required',
                f'add "{field}: <value>" to {MANIFEST}; see '
                "examples/product-publication/publish.yaml",
            )
        if not values[field]:
            raise Refusal(
                f'{MANIFEST}: "{field}" is empty (line {first_line[field]})',
                f'give "{field}" a value on the same line',
            )
    return values, first_line


def parse_boolean(field: str, raw: str, line: int) -> bool:
    """A manifest boolean; anything else is refused by name and line (D-030)."""
    value = raw.strip().casefold()
    if value in TRUE_WORDS:
        return True
    if value in FALSE_WORDS:
        return False
    raise Refusal(
        f'{MANIFEST}: "{field}" must be true or false (line {line})',
        f'write "{field}: true" or remove the field; the default is false',
    )


def manifest_allow_local(manifest: dict[str, str], lines: dict[str, int]) -> bool:
    """``allow_local`` from the manifest, defaulting to false (D-030)."""
    if "allow_local" not in manifest:
        return False
    return parse_boolean(
        "allow_local", manifest["allow_local"], lines.get("allow_local", 0)
    )


def normalize_path(field: str, label: str) -> str:
    """A repository-relative path, or a refusal for an absolute or ``..`` path."""
    text = label.strip()
    if text.startswith("/") or WINDOWS_DRIVE_RE.match(text):
        raise Refusal(
            f'{field} "{label}" is an absolute path',
            "name a path inside the repository, relative to its root",
        )
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if ".." in parts:
        raise Refusal(
            f'{field} "{label}" contains ".."',
            "name a path inside the repository; a parent path is refused rather "
            "than normalised",
        )
    return "/".join(parts)


def dev_content_hit(path: str) -> str | None:
    """The development path ``path`` collides with, or ``None`` (D-017)."""
    if not path:
        # The repository root is an ancestor of every development path, which is
        # what makes `source: .` and `source: ./` ordinary refusals.
        return DEV_DIRS[0] + "/"
    for name in DEV_DIRS:
        if name == path or name.startswith(path + "/") or path.startswith(name + "/"):
            return name + "/"
    for name in DEV_FILES:
        if name == path or name.startswith(path + "/") or path.startswith(name + "/"):
            return name
    if path.split("/")[0].startswith(DEV_FILE_PREFIX):
        return DEV_FILE_PREFIX + "*"
    return None


def head_sha() -> str:
    result = git("rev-parse", "--verify", "HEAD")
    sha = result.stdout.strip()
    if result.returncode != 0 or not sha:
        raise Refusal(
            "HEAD is not a commit",
            "commit the product first; the published tree is built from HEAD only",
        )
    return sha


def head_entry(path: str) -> tuple[str, str, str] | None:
    """``(mode, type, object)`` for ``path`` in ``HEAD``, or ``None``."""
    result = git("ls-tree", "HEAD", "--", path)
    line = result.stdout.strip()
    if result.returncode != 0 or not line:
        return None
    meta = line.partition("\t")[0].split()
    if len(meta) != 3:
        return None
    return meta[0], meta[1], meta[2]


def source_entries(source: str) -> list[tuple[str, str, str, str]]:
    """``(mode, object, published path, repository path)`` under the source root."""
    result = git("ls-tree", "-r", "-z", "HEAD", "--", source)
    if result.returncode != 0:
        raise Refusal(
            f'source "{source}" cannot be read from HEAD',
            "commit the product directory first",
        )
    prefix = source + "/"
    entries: list[tuple[str, str, str, str]] = []
    for record in result.stdout.split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        parts = meta.split()
        if len(parts) != 3 or not path.startswith(prefix):
            continue
        entries.append((parts[0], parts[2], path[len(prefix):], path))
    return entries


class Plan:
    """What the manifest selects, after guards 5 to 7."""

    def __init__(
        self,
        source: str,
        source_label: str,
        remote: str,
        entries: list[tuple[str, str, str, str]],
        overrides: list[tuple[str, str, str]],
    ) -> None:
        self.source = source
        self.source_label = source_label
        self.remote = remote
        self.entries = entries
        self.overrides = overrides


def plan_publication(
    manifest: dict[str, str], lines: dict[str, int] | None = None
) -> Plan:
    """Guards 5 to 7: the source root, the overrides, and the remote."""
    lines = lines or {}
    source_label = manifest["source"]

    # AC-5 names *each* offending entry: collect them all first, then refuse once.
    normalized: dict[str, str] = {"source": normalize_path("source", source_label)}
    offenders: list[tuple[str, str]] = []
    hits: set[str] = set()
    fields = [("source", source_label)]
    for field, _product_path in OVERRIDES:
        label = manifest.get(field, "").strip()
        if label:
            normalized[field] = normalize_path(field, label)
            fields.append((field, label))
    for field, label in fields:
        hit = dev_content_hit(normalized[field])
        if hit:
            offenders.append((field, label))
            hits.add(hit)
    if offenders:
        named = "; ".join(
            f'{field} "{label}" is development content' for field, label in offenders
        )
        raise Refusal(
            f"{named}; the published set must not contain {', '.join(sorted(hits))}",
            'point "source" at the directory the product lives in and '
            '"readme"/"license" at files outside the development paths; '
            "development content stays in the development repository",
        )

    source = normalized["source"]
    head_sha()
    entry = head_entry(source)
    if entry is None:
        raise Refusal(
            f'source "{source_label}" is not in HEAD',
            "create the product directory and commit it first; the published "
            "tree is built from HEAD only",
        )
    if entry[1] != "tree":
        raise Refusal(
            f'source "{source_label}" is not a directory',
            "the source root is a directory; name the directory the product lives in",
        )

    entries = source_entries(source)
    published = {published_path for _, _, published_path, _ in entries}

    overrides: list[tuple[str, str, str]] = []
    for field, product_path in OVERRIDES:
        label = manifest.get(field, "").strip()
        if not label:
            continue
        path = normalized[field]
        entry = head_entry(path)
        if entry is None or entry[1] != "blob":
            raise Refusal(
                f'{MANIFEST}: "{field}" ({label}) is not a file in HEAD; commit it first',
                "an override is published from HEAD, so it must be a committed file",
            )
        if entry[0] == SYMLINK_MODE:
            raise Refusal(
                f'{MANIFEST}: "{field}" ({label}) is a symlink',
                "point the override at a regular file; a symlink invites a "
                "client's tooling to leave the tree",
            )
        if product_path in published:
            clash = next(
                path
                for _, _, published_path, path in entries
                if published_path == product_path
            )
            raise Refusal(
                f'{MANIFEST}: "{field}" ({label}) and source ({clash}) both '
                f"publish {product_path}; keep one",
                f"remove the override, or rename {product_path} inside the product",
            )
        overrides.append((entry[0], entry[2], product_path))

    allow_local = manifest_allow_local(manifest, lines)
    check_remote_safety(manifest["remote"], allow_local)
    return Plan(source, source_label, manifest["remote"], entries, overrides)


def mask_url(url: str) -> str:
    """Replace URL userinfo with ``***`` so a token never reaches a log (D-018)."""
    match = URL_USERINFO_RE.match(url)
    if not match:
        return url
    return f"{match.group(1)}://***@{match.group(3)}"


def _expanded(url: str) -> str:
    """`git ls-remote --get-url`, falling back to the value itself."""
    result = git("ls-remote", "--get-url", url)
    return result.stdout.strip() or url


def expanded_remote(value: str) -> str:
    """The URL git itself would use, with ``url.<base>.insteadOf`` applied (D-027).

    ``git ls-remote --get-url`` is the mechanism: it expands an ``insteadOf`` alias
    and a configured remote name, and it passes anything else through unchanged —
    including a relative path, which is why the caller must still resolve it. A
    configured name is still refused later: every remote configured here counts as a
    development remote (D-024), so ``remote`` is documented as a URL or a path.
    """
    result = git("ls-remote", "--get-url", value)
    url = result.stdout.strip()
    if result.returncode != 0 or not url:
        raise Refusal(
            f'cannot resolve the product remote "{mask_url(value)}"',
            "name a URL with a host or — with allow_local — a local path; the "
            "command refuses rather than risk publishing over the development "
            "repository",
        )
    return url


def local_refusal(remote: str) -> Refusal:
    """The refusal for a local target while local publishing is off (D-030)."""
    return Refusal(
        f'the product remote "{mask_url(remote)}" names a local repository; '
        "local publishing is disabled",
        "give the remote as a network URL; if the product repository really is on "
        "this machine, set `allow_local: true` in publish.yaml and accept that the "
        "development-repository guard then does the work alone",
    )


def _split_port(host: str) -> str:
    """A host with one trailing ``:port`` removed, IPv6 brackets preserved."""
    if host.startswith("["):
        end = host.find("]")
        if end != -1:
            rest = host[end + 1:]
            if rest.startswith(":") and rest[1:].isdigit():
                return host[: end + 1]
            if rest == "":
                return host
            return host
    name, separator, port = host.rpartition(":")
    if separator and port.isdigit():
        return name
    return host


def file_host_is_local(host: str) -> bool:
    """True only for an empty host or exactly ``localhost`` (D-030).

    That is the whole rule, and it is deliberately the spec's sentence rather than a
    recogniser for "this machine". An earlier version tried to *resolve* loopback
    addresses and got it wrong twice over: it needed a growing list of numeric forms,
    and ``inet_aton`` accepts ``0x7f000001`` and ``2130706433``, so a spelling nobody
    listed was treated as local while the spec said otherwise (R-016).

    Any other host -- every IP literal, mapped IPv6, hex, decimal,
    ``localhost.localdomain``, any name -- is a foreign ``file:`` host and is
    refused. A local ``file:`` remote is written ``file:///abs/path``, or as a plain
    path, which is all anybody needs.
    """
    name = _split_port(unquote(host).strip().casefold())
    if name.endswith("."):
        name = name[:-1]
    return name in LOCAL_HOST_NAMES


def local_repository_path(remote: str, allow_local: bool) -> str | None:
    """The realpath of the local repository `remote` names, or None for a network URL.

    Two things are refused here regardless of spelling (D-030):

    - a ``file:`` URL whose host is not this machine. A ``file:`` share is not a
      meaningful product remote, and the loopback spellings of one are exactly the
      hole this posture exists to close.
    - any local target while ``allow_local`` is false. The default posture is what
      closes the class: the guard does not try to enumerate the spellings of "this
      machine", it simply refuses to publish locally unless the manifest says so.

    With ``allow_local`` the reduction is the one that has been right since round 4:
    a path (or a local ``file:`` URL) becomes a realpath, and the caller compares
    realpaths by filesystem identity, not by string.
    """
    text = remote.strip()
    match = REMOTE_SCHEME_RE.match(text)
    if not match and text.lower().startswith("file:"):
        # `file:/x` and `file:../x` are not `file://` URLs; git may still read them,
        # so they are refused here rather than treated as a network value or a path.
        raise Refusal(
            f'the product remote "{mask_url(remote)}" is a file: URL for another host',
            "a file: URL only names this machine; write it as file:///abs/path, as a "
            "plain path (with allow_local: true), or give a network URL",
        )
    if match:
        scheme = match.group(1).lower()
        if scheme != "file":
            return None
        host, path = unquote(match.group(2)), unquote(match.group(3))
        if not file_host_is_local(host):
            raise Refusal(
                f'the product remote "{mask_url(remote)}" is a file: URL for another '
                "host",
                "a file: URL only names this machine; write the repository as a plain "
                "path (with allow_local: true) or give a network URL",
            )
        if not allow_local:
            raise local_refusal(remote)
        if not path:
            raise Refusal(
                f'cannot resolve the product remote "{mask_url(remote)}"',
                "a file: URL with no path names no repository; write the path of the "
                "product repository",
            )
        text = path
    elif REMOTE_SCP_RE.match(text):
        return None
    else:
        if not allow_local:
            raise local_refusal(remote)
        text = os.path.expanduser(text)
        if text.startswith("~"):
            # An unresolvable `~user`: git may still resolve it, so refuse rather
            # than compare a path that is not the one git will use (D-027).
            raise Refusal(
                f'cannot resolve the product remote "{mask_url(remote)}"',
                "name a URL with a host or — with allow_local — a local path; the "
                "command refuses rather than risk publishing over the development "
                "repository",
            )
    if not text.startswith("/"):
        text = os.path.abspath(text)
    return os.path.realpath(text)


def _strip_default_port(scheme: str, host: str) -> str:
    default = DEFAULT_PORTS.get(scheme)
    if not default:
        return host
    name, separator, port = host.rpartition(":")
    return name if separator and port == default else host


def host_path_form(remote: str) -> str:
    """``host[:port]/path`` for a URL, default port removed and lowercased (D-027)."""
    text = remote.strip()
    match = REMOTE_SCHEME_RE.match(text)
    if match:
        scheme, host, path = match.group(1).lower(), match.group(2), match.group(3)
        if scheme == "file":
            # A genuine remote share (a local `file:` URL returned a path already).
            host, path = unquote(host), unquote(path)
        host = _strip_default_port(scheme, host)
        text = host + path
    else:
        match = REMOTE_SCP_RE.match(text)
        if match:
            text = _strip_default_port("ssh", match.group(1)) + "/" + match.group(2)
    text = text.rstrip("/")
    if text.endswith(".git"):
        text = text[: -len(".git")]
    return text.lower()


def development_remotes() -> dict[str, str]:
    """Every remote configured in this repository: name -> URL (D-024)."""
    listing = git("config", "--local", "--get-regexp", r"^remote\..*\.url$")
    remotes: dict[str, str] = {}
    if listing.returncode != 0:
        return remotes
    for line in listing.stdout.splitlines():
        key, _, url = line.partition(" ")
        if not key.startswith("remote.") or not key.endswith(".url"):
            continue
        name = key[len("remote."): -len(".url")]
        if name and url.strip():
            remotes.setdefault(name, url.strip())
    return remotes


def development_repository_paths() -> list[str]:
    """The realpaths that *are* this development repository (D-027)."""
    paths: list[str] = []
    for args in (("rev-parse", "--show-toplevel"), ("rev-parse", "--absolute-git-dir")):
        result = git(*args)
        if result.returncode == 0 and result.stdout.strip():
            paths.append(os.path.realpath(result.stdout.strip()))
    return paths


def current_upstream_remote() -> str:
    """The remote the current branch tracks, or an empty string (D-018)."""
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if upstream.returncode != 0:
        return ""
    branch = upstream.stdout.strip()
    return branch.split("/", 1)[0] if branch else ""


def same_filesystem_object(one: str, other: str) -> bool:
    """True when two paths are the same filesystem object (D-028).

    ``os.path.samefile`` compares ``st_dev``/``st_ino``, so it is right under a
    case-insensitive volume (macOS/APFS, Windows), through symlinks, hard links and
    bind mounts -- exactly the cases where comparing ``realpath`` strings is wrong.
    ``os.path.normcase`` is not a substitute: on POSIX it is the identity function,
    so it would silently do nothing on the platform that has the problem.

    A path that does not exist cannot be compared this way; it falls back to string
    equality, and a remote that does not exist cannot be reached by git anyway
    (guard 11 refuses it later).
    """
    try:
        return os.path.samefile(one, other)
    except OSError:
        return os.path.realpath(one) == os.path.realpath(other)


def is_inside_filesystem_object(path: str, root: str) -> bool:
    """True when `path` is `root` or lies inside it, by filesystem identity (D-028)."""
    current = os.path.abspath(path)
    while True:
        if same_filesystem_object(current, root):
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def comparable_identity(remote: str) -> tuple[str, str] | None:
    """``("path", realpath)`` or ``("url", host/path)`` for comparison, or None.

    A configured remote is only ever compared, never rejected, so this resolves
    local ones as if ``allow_local`` were set and returns None for anything that
    cannot be placed.
    """
    try:
        text = remote.strip()
        match = REMOTE_SCHEME_RE.match(text)
        if match and match.group(1).lower() != "file":
            return "url", host_path_form(text)
        if not match and REMOTE_SCP_RE.match(text):
            return "url", host_path_form(text)
        path = local_repository_path(text, allow_local=True)
        return ("path", path) if path else None
    except Refusal:
        return None


def identities_match(
    one: tuple[str, str] | None, other: tuple[str, str] | None
) -> bool:
    """Compare two identities; paths by filesystem object, URLs by canonical form."""
    if one is None or other is None or one[0] != other[0]:
        return False
    if one[0] == "path":
        return same_filesystem_object(one[1], other[1])
    return one[1] == other[1]


def check_remote_safety(value: str, allow_local: bool = False) -> None:
    """Guard 7: no credentials in the manifest, never a development remote.

    The manifest's remote is resolved the way git will resolve it (``insteadOf``
    and remote names). A local target is refused outright unless the manifest sets
    ``allow_local`` (D-030), and with it the local comparison is **filesystem
    identity**, not a path string, against this repository itself and against every
    configured remote. The comparison runs against every remote, not only the
    current branch's upstream: a branch can have no upstream and a clone can carry
    several remotes (D-024, D-027, D-028, D-030).
    """
    match = URL_USERINFO_RE.match(value)
    if match:
        userinfo = match.group(2)[:-1]
        # A colon means a password or a token; on http(s) a bare userinfo is a
        # token as well. `ssh://git@host` stays allowed -- it is a username.
        if ":" in userinfo or match.group(1).lower() in CREDENTIAL_SCHEMES:
            raise Refusal(
                "the product remote in publish.yaml carries credentials",
                "use an SSH key or a credential helper instead; a tracked "
                "manifest must not contain a secret",
            )

    resolved = expanded_remote(value)
    local = local_repository_path(resolved, allow_local)
    if local is not None:
        kind, identity = "path", local
    else:
        form = host_path_form(resolved)
        kind, identity = "url", form
        if not form or form.startswith("/") or form.startswith(":"):
            raise Refusal(
                f'cannot resolve the product remote "{mask_url(value)}"',
                "name a URL with a host or — with allow_local — a local path; the "
                "command refuses rather than risk publishing over the development "
                "repository",
            )
    remedy = (
        "publish the product to its own repository; pointing it at the "
        "development remote would overwrite the development history"
    )

    if kind == "path":
        for guarded in development_repository_paths():
            if is_inside_filesystem_object(identity, guarded):
                raise Refusal(
                    "the product remote resolves to the development repository", remedy
                )

    hits: list[str] = []
    for name, url in development_remotes().items():
        if value == name:
            hits.append(name)
            continue
        if identities_match((kind, identity), comparable_identity(_expanded(url))):
            hits.append(name)
    if not hits:
        return
    if current_upstream_remote() in hits:
        raise Refusal("the product remote is the remote of the current branch", remedy)
    raise Refusal("the product remote is a remote of the development repository", remedy)


def require_clean_tree() -> None:
    """Guard 8: a dirty tree would make the manifest disagree with HEAD."""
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


def content_problem(path: str) -> str | None:
    """Why the published ``path`` is development content, or ``None`` (D-019)."""
    parts = path.split("/")
    for index, part in enumerate(parts):
        if part != "feedback":
            continue
        rest = parts[index + 1:]
        if rest and FEEDBACK_ITER_RE.match(rest[0]):
            return "a feedback artifact"
        if len(rest) == 1 and rest[0] in FEEDBACK_FILES:
            return "a feedback artifact"
    root = parts[0]
    if root in DEV_ROOT_DIRS:
        return "development content at the product root"
    if len(parts) == 1 and (root in DEV_ROOT_FILES or root.startswith(DEV_ROOT_FILE_PREFIX)):
        return "development content at the product root"
    return None


def build_tree(plan: Plan) -> tuple[str, list[str]]:
    """Guard 9: assemble the published tree in a temporary index (D-012)."""
    files: list[str] = []
    with tempfile.TemporaryDirectory(prefix="publish-product-") as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        empty = git("read-tree", "--empty", env=env)
        if empty.returncode != 0:
            raise Refusal("git read-tree failed", (empty.stderr or "").strip() or "git could not create a temporary index")
        entries: list[tuple[str, str, str]] = [
            (mode, blob, published_path)
            for mode, blob, published_path, _ in plan.entries
        ] + plan.overrides
        for mode, blob, path in entries:
            if mode == GITLINK_MODE:
                raise Refusal(
                    f'published path "{path}" is a gitlink',
                    "a nested repository has no content to publish; remove it or "
                    "copy its files into the product directory",
                )
            if mode == SYMLINK_MODE:
                raise Refusal(
                    f'published path "{path}" is a symlink',
                    "publish the file itself; a symlink invites a client's tooling "
                    "to leave the tree",
                )
            added = git(
                "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}", env=env
            )
            if added.returncode != 0:
                raise Refusal(
                    f'published path "{path}" could not be added to the tree',
                    (added.stderr or "").strip() or "git refused the index entry",
                )
            files.append(path)
        written = git("write-tree", env=env)
        tree = written.stdout.strip()
        if written.returncode != 0 or not tree:
            raise Refusal(
                "git write-tree failed",
                (written.stderr or "").strip() or "git could not write the published tree",
            )

    for path in files:
        problem = content_problem(path)
        if problem:
            raise Refusal(
                f'published path "{path}" is {problem}',
                "development content stays in the development repository; move it "
                "out of the product directory",
            )
    return tree, sorted(files)


def blob_at(tree: str, path: str) -> str | None:
    result = git("cat-file", "blob", f"{tree}:{path}")
    if result.returncode != 0:
        return None
    return result.stdout


def top_section_version(text: str) -> str | None:
    match = SECTION_RE.search(text)
    return match.group(1) if match else None


def changelog_section(tree: str, version: str) -> str:
    text = blob_at(tree, CHANGELOG_PATH)
    if text is None:
        return ""
    pattern = re.compile(
        r"^## \[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)",
        re.M | re.S,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def read_product_version(tree: str) -> str:
    """Guard 10: the version and the CHANGELOG come from the built tree (AC-9)."""
    raw = blob_at(tree, VERSION_PATH)
    version = (raw or "").strip()
    if not version:
        raise Refusal(
            f"the published tree has no {VERSION_PATH}",
            f"the product must carry its own {VERSION_PATH}; add it to the product "
            "directory and commit it",
        )
    if not SEMVER_RE.match(version):
        raise Refusal(
            f'the product VERSION ("{version}") is not semver',
            "use MAJOR.MINOR.PATCH, for example 1.2.3",
        )
    changelog = blob_at(tree, CHANGELOG_PATH)
    if changelog is None:
        raise Refusal(
            f"the published tree has no {CHANGELOG_PATH}",
            "the product must carry its own CHANGELOG.md; add it to the product "
            "directory and commit it",
        )
    top = top_section_version(changelog)
    if top != version:
        raise Refusal(
            f"the product VERSION ({version}) does not match the top "
            f"{CHANGELOG_PATH} section ({top or 'none'})",
            f"add a '## [{version}]' section at the top of the product "
            f"{CHANGELOG_PATH}, or fix {VERSION_PATH}",
        )
    return version


class ProductRemote:
    """Guards 11 to 13: read the product remote without creating a local ref."""

    def __init__(self, value: str) -> None:
        self.value = value
        self.label = mask_url(value)
        self.head = ""

    def refs(self) -> tuple[dict[str, str], set[str]]:
        """Guard 11: heads and tag names, or a refusal when the remote is unreadable."""
        listing = git("ls-remote", "--heads", "--tags", self.value)
        if listing.returncode != 0:
            pass_through(listing)
            raise Refusal(
                f"cannot read the product remote {self.label}",
                "check the remote in publish.yaml, the credentials and the network",
            )
        heads: dict[str, str] = {}
        tags: set[str] = set()
        for line in listing.stdout.splitlines():
            sha, _, ref = line.partition("\t")
            if ref.startswith("refs/heads/"):
                heads[ref[len("refs/heads/"):]] = sha
            elif ref.startswith("refs/tags/"):
                tags.add(ref[len("refs/tags/"):].removesuffix("^{}"))
        return heads, tags

    def require_single_branch(self, heads: dict[str, str]) -> None:
        """Guard 11: the product remote exposes `main` and nothing else (D-026)."""
        extra = sorted(name for name in heads if name != PRODUCT_BRANCH)
        if not extra:
            return
        deletions = " ".join(f":refs/heads/{name}" for name in extra)
        raise Refusal(
            "the product remote has branches other than "
            f"{PRODUCT_BRANCH}: {', '.join(extra)}",
            f"delete them: git push {self.label} {deletions} -- a product "
            f"repository exposes {PRODUCT_BRANCH} only, and a second branch would be "
            "visible to the client",
        )

    def inspect(self, version: str) -> None:
        heads, tags = self.refs()
        self.require_single_branch(heads)

        tag = f"v{version}"
        head = heads.get(PRODUCT_BRANCH, "")
        if tag in tags:
            raise Refusal(
                f"tag {tag} already exists on the product remote",
                f"bump the product VERSION above {version}, or delete the tag if it "
                f"is wrong; the remote {PRODUCT_BRANCH} is at {head or 'nothing yet'}",
            )
        if not head:
            self.head = ""
            return

        fetched = git("fetch", "--no-tags", self.value, PRODUCT_BRANCH)
        if fetched.returncode != 0:
            pass_through(fetched)
            raise Refusal(
                f"cannot fetch the product remote {self.label}",
                "the remote answered the branch listing but the fetch failed: check "
                "the credentials, the network and that the remote still serves "
                f"{PRODUCT_BRANCH}; nothing was published",
            )
        resolved = git("rev-parse", "--verify", "FETCH_HEAD")
        got = resolved.stdout.strip()
        if resolved.returncode != 0 or got != head:
            raise Refusal(
                "the product remote changed while it was being read; re-run",
                "the remote moved between two reads in the same run; nothing was "
                "published, so running again is safe",
            )

        message = git("log", "-1", "--format=%B", got).stdout
        if not any(line.startswith("Product-Release:") for line in message.splitlines()):
            raise Refusal(
                f"the product remote {PRODUCT_BRANCH} is at {got}, which is not a "
                "product release of this project",
                f"product version {version} will not be published on top of a "
                "foreign commit: the product repository changed outside this "
                'project; inspect it, and reset it to the previous release if the '
                'change was not intended (see README.md "Release")',
            )
        self.head = got


def commit_message(tree: str, version: str) -> str:
    """D-013: subject, the product CHANGELOG section, then the two trailers."""
    section = changelog_section(tree, version)
    body = section if section else f"Product release {version}."
    return "\n".join(
        [
            f"chore(release): product {version}",
            "",
            body,
            "",
            f"Product-Release: {version}",
            f"Product-Source: {head_sha()}",
            "",
        ]
    )


def create_tag_object(commit: str, version: str) -> str:
    """D-013: an annotated tag object, without writing ``refs/tags/*``."""
    ident = git("var", "GIT_COMMITTER_IDENT")
    tagger = ident.stdout.strip()
    if ident.returncode != 0 or not tagger:
        raise Refusal(
            "git cannot determine the committer identity",
            'set user.name and user.email: git config user.name "Your Name" && '
            "git config user.email you@example.com",
        )
    body = (
        f"object {commit}\n"
        "type commit\n"
        f"tag v{version}\n"
        f"tagger {tagger}\n"
        "\n"
        f"product {version}\n"
    )
    result = git("mktag", stdin_text=body)
    if result.returncode != 0:
        detail = (result.stderr or "").strip()
        if "is not a git command" in detail or "unknown subcommand" in detail:
            raise Refusal(
                "git mktag is unavailable; product publication needs git 2.30 or newer",
                "upgrade git on this machine; the docs state git 2.30+ as a prerequisite",
            )
        raise Refusal(
            "git mktag refused the tag object",
            detail or "git could not create the annotated tag object",
        )
    return result.stdout.strip()


def publish(plan: Plan, tree: str, version: str, remote: ProductRemote) -> None:
    """Guard 14: one commit, one annotated tag, one atomic lease push (D-014)."""
    tag = f"v{version}"
    with tempfile.TemporaryDirectory(prefix="publish-product-") as tmp:
        message_file = Path(tmp) / "message"
        message_file.write_text(commit_message(tree, version), encoding="utf-8")
        parent = ["-p", remote.head] if remote.head else []
        created = git("commit-tree", tree, *parent, "-F", str(message_file))
        commit = created.stdout.strip()
        if created.returncode != 0 or not commit:
            pass_through(created)
            raise Refusal(
                "git commit-tree failed",
                "nothing was published; fix the cause git reported above and run again",
            )

    tag_object = create_tag_object(commit, version)

    say("pushing 1 commit + 1 tag atomically")
    pushed = git(
        "push",
        "--atomic",
        f"--force-with-lease={PRODUCT_BRANCH}:{remote.head}",
        plan.remote,
        f"{commit}:{PRODUCT_BRANCH_REF}",
        f"{tag_object}:refs/tags/{tag}",
    )
    if pushed.returncode != 0:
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
            "re-read the product remote before retrying: it may have moved while "
            "this run was building, for example when another publisher pushed first "
            "-- rerun --dry-run to see the state, then publish again",
        )

    say(f"{PRODUCT_BRANCH} = {commit}")
    say(f"tag {tag}")
    say(f"done: product {version} -> {PRODUCT_BRANCH} ({commit})")


def print_plan(
    plan: Plan,
    tree: str,
    published: list[str],
    version: str,
    remote: ProductRemote,
) -> None:
    """The plan block: identical for a dry run and a publication (D-015)."""
    say(f"source {plan.source}, remote {remote.label}, branch {PRODUCT_BRANCH}")
    say(f"product {version}, tag v{version}")
    if remote.head:
        say(f"base {remote.head[:7]} (previous product release)")
    else:
        say("base: none (first publication)")
    say(f"tree {tree[:7]}, files: {len(published)}")
    for path in published:
        print(path)
    say("changes against the product remote:")
    diff = git("diff", "--stat", remote.head or EMPTY_TREE, tree)
    text = diff.stdout.rstrip()
    print(text if text else "no changes")


def main(argv: list[str]) -> int:
    try:
        dry_run, want_help = parse_arguments(argv)
        if want_help:
            print(USAGE, end="")
            return 0
        os.chdir(repository_root())
        manifest, lines = read_manifest()
        plan = plan_publication(manifest, lines)
        require_clean_tree()
        tree, published = build_tree(plan)
        version = read_product_version(tree)
        remote = ProductRemote(plan.remote)
        remote.inspect(version)
        print_plan(plan, tree, published, version, remote)
        if dry_run:
            say("--dry-run: nothing published")
            return 0
        publish(plan, tree, version, remote)
        return 0
    except Refusal as refusal:
        print(f"error: {refusal.condition}", file=sys.stderr)
        for line in refusal.remedy.splitlines():
            print(f"  {line}", file=sys.stderr)
        return refusal.code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
