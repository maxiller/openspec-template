from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / "scripts" / "publish-product.sh"
IMPLEMENTATION = ROOT / "scripts" / "publish_product.py"

# The command the docs print. `test_documented_dry_run_command` runs exactly this.
DOCUMENTED_DRY_RUN = "sh scripts/publish-product.sh --dry-run"

# Any of the guard-7 conditions; the differential test only cares that it fired.
GUARD_7_HIT = "the product remote"


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )


def clean_env() -> dict[str, str]:
    """The environment for a run, without a parent git redirecting our index."""
    return {
        key: value
        for key, value in os.environ.items()
        if key not in {"GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE"}
    }


class PublishProductTests(unittest.TestCase):
    """The publication command against a throwaway bare product remote.

    Every test owns a `TemporaryDirectory` holding a bare repository (the
    product remote, reached through a `file://` URL -- never the network) and a
    development repository with the wrapper and the implementation copied in.
    Nothing here touches the real repository.
    """

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        base = Path(self.tempdir.name)
        self.remote = base / "product.git"
        self.remote_url = "file://" + str(self.remote)
        subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)
        self.repo = base / "dev"
        self.repo.mkdir()
        git("init", "-q", "-b", "main", cwd=self.repo)
        git("config", "user.email", "t@example.com", cwd=self.repo)
        git("config", "user.name", "T", cwd=self.repo)
        (self.repo / "scripts").mkdir()
        shutil.copy(WRAPPER, self.repo / "scripts" / "publish-product.sh")
        shutil.copy(IMPLEMENTATION, self.repo / "scripts" / "publish_product.py")
        self.write_product("1.2.3", "2026-01-01", ["hello"])
        self.write_manifest("source: product", f"remote: {self.remote_url}")
        self.commit("initial")

    # --- fixture helpers -------------------------------------------------

    def write_product(self, version: str, date: str, items: list[str]) -> None:
        product = self.repo / "product"
        (product / "src").mkdir(parents=True, exist_ok=True)
        (product / "VERSION").write_text(version + "\n", encoding="utf-8")
        body = "".join(f"- {item}\n" for item in items)
        (product / "CHANGELOG.md").write_text(
            f"# Changelog\n\n## [{version}] - {date}\n\n{body}", encoding="utf-8"
        )
        (product / "README.md").write_text("# Product\n", encoding="utf-8")
        (product / "src" / "app.py").write_text("print(1)\n", encoding="utf-8")

    def write_manifest(self, *lines: str, allow_local: bool = True) -> None:
        """Write publish.yaml; the fixture publishes to a local remote, so it opts in.

        `allow_local=False` writes the default posture, which is what the posture
        tests exercise (D-030).
        """
        rendered = list(lines)
        if not any(line.strip().startswith("allow_local:") for line in rendered):
            rendered.append("allow_local: true" if allow_local else "allow_local: false")
        (self.repo / "publish.yaml").write_text(
            "".join(line + "\n" for line in rendered), encoding="utf-8"
        )

    def default_manifest(self) -> None:
        self.write_manifest("source: product", f"remote: {self.remote_url}")

    def commit(self, message: str) -> None:
        git("add", "-A", cwd=self.repo)
        git("commit", "-q", "-m", message, cwd=self.repo)

    def run_publish(self, *args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        environment = clean_env()
        if env:
            environment.update(env)
        return subprocess.run(
            ["sh", "scripts/publish-product.sh", *args],
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )

    def development_repository_remote(self) -> Path:
        """A bare repository standing in for the remote the dev branch pushes to."""
        path = Path(self.tempdir.name) / "dev.git"
        if not path.exists():
            subprocess.run(["git", "init", "--bare", "-q", str(path)], check=True)
        return path

    def add_development_remote(self, name: str = "origin", url: str | None = None) -> Path:
        path = self.development_repository_remote()
        git("remote", "add", name, url or ("file://" + str(path)), cwd=self.repo)
        return path

    def seed_development_remote(self, name: str = "origin") -> Path:
        """A development remote with a real ref, so its advertisement identifies it."""
        path = self.add_development_remote(name)
        git("push", "-q", name, "main:refs/heads/main", cwd=self.repo)
        return path

    def filesystem_is_case_insensitive(self, path: Path) -> bool:
        """True when this filesystem resolves a case-changed path to the same file."""
        return os.path.exists(str(path).upper()) and os.path.samefile(
            str(path), str(path).upper()
        )

    def guard_verdict(
        self,
        spelling: str,
        env: dict[str, str] | None = None,
        allow_local: bool = True,
    ) -> str:
        """What the shipped guard decides for one spelling, inside the fixture repo."""
        probe = (
            "import importlib.util, sys\n"
            "spec = importlib.util.spec_from_file_location("
            "'pp', 'scripts/publish_product.py')\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "allow_local = sys.argv[2] == '1'\n"
            "try:\n"
            "    module.check_remote_safety(sys.argv[1], allow_local)\n"
            "    print('ALLOWED')\n"
            "except module.Refusal:\n"
            "    print('REFUSED')\n"
        )
        environment = clean_env()
        if env:
            environment.update(env)
        result = subprocess.run(
            [sys.executable, "-c", probe, spelling, "1" if allow_local else "0"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def remote_refs(self) -> str:
        return git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.remote).stdout

    def local_refs(self) -> str:
        return git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.repo).stdout

    def snapshot(self) -> tuple[str, str]:
        return self.remote_refs(), self.local_refs()

    def assert_refused(self, result: subprocess.CompletedProcess, before: tuple[str, str], phrase: str) -> None:
        """A refusal: non-zero, the condition phrase, and both ref sets unchanged."""
        remote, local = before
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(phrase, result.stderr)
        self.assertEqual(self.remote_refs(), remote)
        self.assertEqual(self.local_refs(), local)

    def count_objects(self, kind: str) -> int:
        result = git(
            "cat-file", "--batch-all-objects", "--batch-check=%(objecttype)", cwd=self.repo
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return sum(1 for line in result.stdout.splitlines() if line.strip() == kind)

    def published_paths(self) -> list[str]:
        return git("ls-tree", "-r", "--name-only", "refs/heads/main", cwd=self.remote).stdout.split()

    def publish_once(self) -> None:
        result = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)

    def push_foreign_commit(self) -> str:
        """Put a commit without a `Product-Release:` trailer on the remote main."""
        foreign = Path(self.tempdir.name) / "foreign"
        foreign.mkdir(exist_ok=True)
        git("init", "-q", "-b", "main", cwd=foreign)
        git("config", "user.email", "f@example.com", cwd=foreign)
        git("config", "user.name", "F", cwd=foreign)
        (foreign / "x.txt").write_text("x\n", encoding="utf-8")
        git("add", "-A", cwd=foreign)
        git("commit", "-q", "-m", "hand-made commit without a trailer", cwd=foreign)
        git("push", "-q", "--force", str(self.remote), "main:refs/heads/main", cwd=foreign)
        return git("rev-parse", "refs/heads/main", cwd=self.remote).stdout.strip()

    # --- the opt-out path ------------------------------------------------

    def test_missing_manifest_reports_single_repository_mode(self) -> None:
        (self.repo / "publish.yaml").unlink()
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "no publication manifest at publish.yaml")
        self.assertIn("single-repository mode", result.stderr)

    def test_unknown_argument_exits_2(self) -> None:
        result = self.run_publish("--publish-now")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('unknown argument "--publish-now"', result.stderr)

    def test_outside_a_git_work_tree_is_refused(self) -> None:
        outside = Path(self.tempdir.name) / "outside"
        outside.mkdir()
        result = subprocess.run(
            ["sh", str(self.repo / "scripts" / "publish-product.sh"), "--dry-run"],
            cwd=outside,
            capture_output=True,
            text=True,
            check=False,
            env=clean_env(),
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not inside a git work tree", result.stderr)

    # --- guard 4: the manifest schema ------------------------------------

    def test_unparsable_manifest_names_the_line(self) -> None:
        # A nested mapping: an indented line is not part of the restricted subset.
        self.write_manifest("source: product", f"remote: {self.remote_url}", "  paths: a")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, 'publish.yaml line 3: expected "key: value"')

    def test_unknown_manifest_field_is_refused(self) -> None:
        self.write_manifest("source: product", f"remote: {self.remote_url}", "exclude: docs")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, 'unknown field "exclude"')

    def test_duplicate_manifest_field_is_refused(self) -> None:
        self.write_manifest("source: product", "source: product", f"remote: {self.remote_url}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, '"source" appears twice')

    def test_empty_manifest_field_is_refused(self) -> None:
        self.write_manifest("source:   ", f"remote: {self.remote_url}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, '"source" is empty')

    def test_missing_required_field_is_refused(self) -> None:
        self.write_manifest(f"remote: {self.remote_url}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, '"source" is required')

    # --- guards 5 and 6: the published set --------------------------------

    def test_development_content_as_source_is_refused(self) -> None:
        for source in (
            "openspec",
            ".agents",
            "scripts",
            "docs",
            "AGENTS.md",
            "CONTRIBUTING.md",
            "openspec/specs",
            "docs/guide.md",
            ".",
            "./",
        ):
            with self.subTest(source=source):
                self.write_manifest(f"source: {source}", f"remote: {self.remote_url}")
                before = self.snapshot()
                result = self.run_publish("--dry-run")
                self.assert_refused(result, before, "is development content")
                self.assertIn(f'"{source}"', result.stderr)

    def test_absolute_parent_and_root_sources_are_refused(self) -> None:
        cases = {
            "/etc": "is an absolute path",
            "../product": 'contains ".."',
            "product/../../x": 'contains ".."',
        }
        for source, phrase in cases.items():
            with self.subTest(source=source):
                self.write_manifest(f"source: {source}", f"remote: {self.remote_url}")
                before = self.snapshot()
                result = self.run_publish("--dry-run")
                self.assert_refused(result, before, phrase)

    def test_missing_source_directory_is_refused(self) -> None:
        self.write_manifest("source: nowhere", f"remote: {self.remote_url}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, 'source "nowhere" is not in HEAD')

    def test_uncommitted_override_is_refused(self) -> None:
        self.write_manifest(
            "source: product", "readme: NOTES.md", f"remote: {self.remote_url}"
        )
        (self.repo / "NOTES.md").write_text("notes\n", encoding="utf-8")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, '"readme" (NOTES.md) is not a file in HEAD')

    def test_override_colliding_with_the_source_root_is_refused(self) -> None:
        self.write_manifest(
            "source: product", "readme: product/README.md", f"remote: {self.remote_url}"
        )
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "both publish README.md; keep one")

    # --- guard 7: the remote is checked ----------------------------------

    def test_credentials_in_the_remote_are_refused(self) -> None:
        self.write_manifest(
            "source: product", "remote: https://user:secret@example.com/x.git"
        )
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "carries credentials")
        # The token itself never reaches the output.
        self.assertNotIn("user:secret", result.stderr + result.stdout)

    def test_the_development_remote_is_refused(self) -> None:
        git("remote", "add", "origin", str(self.remote), cwd=self.repo)
        git("push", "-q", "-u", "origin", "main", cwd=self.repo)
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is the remote of the current branch")

    # The posture tests below are two halves of D-030.
    #
    # Default posture (no `allow_local`): a local target is refused *before* it is
    # classified, so the invariant `not (git reaches the development repository AND
    # the guard allows it)` must hold for every spelling without depending on the
    # filesystem or on the classification at all. The default is what closes the
    # class: five rounds of enumerating spellings taught us that a table of
    # spellings loses, a switch that is off by default wins.
    #
    # Opt-in posture (`allow_local: true`): the local comparison does the work, and
    # every loopback form of the development repository must be *refused* -- not
    # merely "not reached" -- because that is the branch a user opts into.
    def local_spellings(self, development: Path, root: Path, repo: Path) -> dict[str, str]:
        """Every spelling of the development remote that is worth trying."""
        absolute = str(development)
        encoded = absolute.replace("/", "%2F")
        upper = absolute.upper()
        return {
            "relative ../dev.git": "../dev.git",
            "absolute path": absolute,
            "double slash": str(root) + "//" + development.name,
            "dot and dotdot": f"{root}/./sub/../{development.name}",
            "trailing slash": absolute + "/",
            "trailing /.": absolute + "/.",
            "tilde": "~/dev.git",
            "file url": f"file://{absolute}",
            "file url, localhost": f"file://localhost{absolute}",
            "file url, LOCALHOST": f"file://LOCALHOST{absolute}",
            "file url, LocalHost.": f"file://LocalHost.{absolute}",
            "file url, localhost:1234": f"file://localhost:1234{absolute}",
            "file url, encoded whole path": f"file://{encoded}",
            "file url, localhost and encoded path": f"file://localhost{encoded}",
            "file url, encoded traversal": f"file://{root}/sub/%2e%2e/{development.name}",
            "file url, 127.0.0.1": f"file://127.0.0.1{absolute}",
            "file url, 127.1": f"file://127.1{absolute}",
            "file url, 0.0.0.0": f"file://0.0.0.0{absolute}",
            "file url, [::1]": f"file://[::1]{absolute}",
            "file url, [::1]:1234": f"file://[::1]:1234{absolute}",
            "file url, encoded 127.0.0.1": f"file://%31%32%37.0.0.1{absolute}",
            "configured remote name": "origin",
            "insteadOf alias": "corp:dev.git",
            "the development .git directory": str(repo / ".git"),
            "a symlink to the development remote": str(root / "link.git"),
            "a hard link to the development remote": str(root / "hardlink.git"),
            "case-changed absolute path": upper,
            "case-changed file url": f"file://{upper}",
            "case-changed relative path": "../DEV.GIT",
        }

    def prepare_development_remote(self) -> tuple[Path, Path, str, str]:
        """A seeded development remote plus the links and alias the spellings need."""
        development = self.seed_development_remote()
        home = self.tempdir.name
        root = Path(home)
        (root / "sub").mkdir(exist_ok=True)
        git("config", f"url.file://{root}/.insteadOf", "corp:", cwd=self.repo)
        # A symlink always works; a hard link to a directory is impossible on POSIX,
        # so that row does not reach the repository there (the invariant allows it).
        if not (root / "link.git").exists():
            os.symlink(str(development), root / "link.git")
        if not (root / "hardlink.git").exists():
            try:
                os.link(development, root / "hardlink.git")
            except OSError:
                pass
        fingerprint = git("ls-remote", str(development), cwd=self.repo).stdout
        self.assertTrue(fingerprint.strip(), "the development remote must advertise a ref")
        return development, root, home, fingerprint

    def git_reaches(self, spelling: str, fingerprint: str, home: str) -> bool:
        reached = subprocess.run(
            ["git", "ls-remote", spelling],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=dict(clean_env(), HOME=home),
        )
        return reached.returncode == 0 and reached.stdout == fingerprint

    def test_default_posture_refuses_every_local_spelling(self) -> None:
        development, root, home, fingerprint = self.prepare_development_remote()
        spellings = self.local_spellings(development, root, self.repo)

        for label, spelling in spellings.items():
            with self.subTest(spelling=label):
                reaches = self.git_reaches(spelling, fingerprint, home)
                verdict = self.guard_verdict(
                    spelling, env={"HOME": home}, allow_local=False
                )
                # the invariant ...
                self.assertFalse(
                    reaches and verdict == "ALLOWED",
                    f"{label}: git reaches the development repository and the guard "
                    "allows it under the default posture",
                )
                # ... and, under the default posture, refusals do not depend on the
                # filesystem: every local spelling is refused before classification.
                if label != "the development .git directory":
                    self.assertEqual(verdict, "REFUSED", label)

    def test_default_posture_refuses_a_local_target_whatever_it_resolves_to(self) -> None:
        # The refusal is about the *kind*, not the identity: a plain path that has
        # nothing to do with the development repository is still refused, and the
        # message names the remedy.
        other = Path(self.tempdir.name) / "somewhere-else.git"
        subprocess.run(["git", "init", "--bare", "-q", str(other)], check=True)
        for spelling in (str(other), f"file://{other}", "./somewhere-else.git"):
            with self.subTest(spelling=spelling):
                self.write_manifest(
                    "source: product", f"remote: {spelling}", allow_local=False
                )
                before = self.snapshot()
                result = self.run_publish("--dry-run")
                self.assert_refused(result, before, "local publishing is disabled")
                self.assertIn("allow_local: true", result.stderr)
                self.assertNotIn("refs/heads/main", git("for-each-ref", cwd=other).stdout)

    def test_opt_in_posture_refuses_every_loopback_spelling(self) -> None:
        development, root, home, fingerprint = self.prepare_development_remote()
        spellings = self.local_spellings(development, root, self.repo)

        for label, spelling in spellings.items():
            with self.subTest(spelling=label):
                reaches = self.git_reaches(spelling, fingerprint, home)
                verdict = self.guard_verdict(
                    spelling, env={"HOME": home}, allow_local=True
                )
                # The invariant first ...
                self.assertFalse(
                    reaches and verdict == "ALLOWED",
                    f"{label}: reaches the development repository and is allowed",
                )
                # ... then the stronger statement for rows that do reach it: under
                # the opt-in the identity comparison keeps working, so they are
                # *refused*, not merely unreachable. A row that cannot reach the
                # repository here (a hard link to a directory is impossible on
                # POSIX) has nothing to refuse and only owes the invariant.
                if reaches:
                    self.assertEqual(verdict, "REFUSED", label)
                self.write_manifest("source: product", f"remote: {spelling}")
                self.commit(f"manifest: {label}")
                before = self.snapshot()
                result = self.run_publish(env={"HOME": home})
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(GUARD_7_HIT, result.stderr, label)
                self.assertEqual(self.snapshot(), before, label)

    def test_a_file_url_for_another_host_is_refused_in_both_postures(self) -> None:
        # The rule is the spec's sentence, not a recogniser for "this machine": a
        # `file:` host means this machine only when it is empty or exactly
        # `localhost`. Every other host is refused -- including the numeric forms an
        # earlier version tried to resolve, which `inet_aton` reads as 127.0.0.1
        # (R-016).
        for allow_local in (False, True):
            for spelling in (
                "file://server/share.git",
                "file://example.com/var/lib/product.git",
                "file://[::2]/var/lib/product.git",
                "file://127.0.0.1/var/lib/product.git",
                "file://127.1/var/lib/product.git",
                "file://0.0.0.0/var/lib/product.git",
                "file://0x7f000001/var/lib/product.git",
                "file://2130706433/var/lib/product.git",
                "file://[::1]/var/lib/product.git",
                "file://[::ffff:127.0.0.1]/var/lib/product.git",
                "file://localhost.localdomain/var/lib/product.git",
                "file://%31%32%37.0.0.1/var/lib/product.git",
                "file:../relative.git",
                "file:/absolute.git",
            ):
                with self.subTest(allow_local=allow_local, spelling=spelling):
                    self.write_manifest(
                        "source: product",
                        f"remote: {spelling}",
                        allow_local=allow_local,
                    )
                    before = self.snapshot()
                    result = self.run_publish("--dry-run")
                    self.assert_refused(result, before, "is a file: URL for another host")

    def test_a_genuinely_different_local_repository_still_publishes(self) -> None:
        # The opt-in has to keep working: this is what the fixtures and the seeding
        # procedure in the README rely on.
        self.seed_development_remote()
        neighbour = Path(self.tempdir.name) / "dev-product.git"
        subprocess.run(["git", "init", "--bare", "-q", str(neighbour)], check=True)
        self.write_manifest("source: product", f"remote: {neighbour}")
        self.commit("manifest: a neighbouring repository")

        result = self.run_publish()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            git("for-each-ref", "--format=%(refname)", cwd=neighbour).stdout.split(),
            ["refs/heads/main", "refs/tags/v1.2.3"],
        )

    def test_a_network_url_is_unaffected_by_the_posture(self) -> None:
        # The posture only changes the local branch; the network canonicalisation is
        # untouched, so a foreign network remote stays allowed without the opt-in.
        self.seed_development_remote()
        for spelling in (
            "https://example.com/acme/product.git",
            "git@example.com:acme/product.git",
            "ssh://example.com/acme/product.git",
        ):
            with self.subTest(spelling=spelling):
                self.write_manifest(
                    "source: product", f"remote: {spelling}", allow_local=False
                )
                self.assertEqual(
                    self.guard_verdict(spelling, allow_local=False), "ALLOWED"
                )

    def test_the_development_remote_in_another_spelling_is_refused(self) -> None:
        # One repository, several spellings: the guard must not depend on the
        # protocol, the `.git` suffix, a trailing slash or the letter case
        # (D-024). No upstream is set, so this is the broader remote rule.
        git("remote", "add", "origin", "https://github.com/me/repo.git", cwd=self.repo)
        for remote in (
            "git@github.com:me/repo.git",
            "git@github.com:me/repo",
            "git@github.com:me/repo.git/",
            "ssh://git@github.com/me/repo",
            "https://github.com/me/repo",
            "https://GitHub.com/Me/Repo.git",
        ):
            with self.subTest(remote=remote):
                self.write_manifest("source: product", f"remote: {remote}")
                before = self.snapshot()
                result = self.run_publish("--dry-run")
                self.assert_refused(
                    result, before, "is a remote of the development repository"
                )

    def test_a_remote_that_is_not_the_upstream_is_refused(self) -> None:
        # The branch has no upstream, and the repository the manifest names is a
        # second remote: publishing there would still overwrite development.
        git("remote", "add", "origin", "https://github.com/me/other.git", cwd=self.repo)
        git("remote", "add", "mirror", self.remote_url, cwd=self.repo)
        self.write_manifest("source: product", f"remote: {self.remote_url}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_a_relative_development_remote_is_refused(self) -> None:
        # The tester's reproduction: `../dev.git` names the development remote,
        # and the guard must resolve it instead of comparing text (D-027).
        self.add_development_remote()
        self.write_manifest("source: product", "remote: ../dev.git")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_a_localhost_file_url_of_the_development_remote_is_refused(self) -> None:
        development = self.add_development_remote()
        self.write_manifest("source: product", f"remote: file://localhost{development}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_an_insteadof_alias_for_the_development_remote_is_refused(self) -> None:
        development = self.add_development_remote()
        git("config", f"url.file://{development}.insteadOf", "alias:devrepo", cwd=self.repo)
        self.write_manifest("source: product", "remote: alias:devrepo")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_an_insteadof_rewrite_of_a_configured_remote_is_refused(self) -> None:
        # Both sides of the comparison are expanded: a configured remote whose
        # URL is rewritten onto the product remote is the same repository.
        development = self.development_repository_remote()
        # The only configured remote is written in a form that matches the
        # product remote *after* expansion and matches nothing before it.
        git("remote", "add", "mirror", "https://example.invalid/base.git", cwd=self.repo)
        git(
            "config",
            f"url.file://{development}.insteadOf",
            "https://example.invalid/base.git",
            cwd=self.repo,
        )
        self.write_manifest("source: product", f"remote: file://{development}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_a_default_port_spelling_of_the_development_remote_is_refused(self) -> None:
        git("remote", "add", "origin", "https://github.com/me/repo.git", cwd=self.repo)
        self.write_manifest("source: product", "remote: https://github.com:443/me/repo.git")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_the_development_repository_itself_is_refused(self) -> None:
        for target in (self.repo, self.repo / ".git"):
            with self.subTest(target=target):
                self.write_manifest("source: product", f"remote: {target}")
                before = self.snapshot()
                result = self.run_publish("--dry-run")
                self.assert_refused(
                    result, before, "resolves to the development repository"
                )

    def test_a_tilde_spelling_of_the_development_remote_is_refused(self) -> None:
        # Found by the adversarial re-test: git expands `~`, realpath does not.
        self.add_development_remote()
        self.write_manifest("source: product", "remote: ~/dev.git")
        before = self.snapshot()
        result = self.run_publish("--dry-run", env={"HOME": self.tempdir.name})
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_a_percent_encoded_traversal_to_the_development_remote_is_refused(self) -> None:
        # Found by the adversarial re-test: git decodes the URL path, realpath
        # keeps `%2e%2e` literal.
        development = self.add_development_remote()
        (Path(self.tempdir.name) / "sub").mkdir()
        tunnelled = "file://" + str(Path(self.tempdir.name) / "sub" / "%2e%2e" / development.name)
        self.write_manifest("source: product", f"remote: {tunnelled}")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a remote of the development repository")

    def test_a_remote_that_cannot_be_resolved_is_refused(self) -> None:
        # Fail closed: a URL with no host names no repository, so the run must
        # refuse rather than guess (D-027).
        self.write_manifest("source: product", "remote: ssh://")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "cannot resolve the product remote")

    def test_a_sibling_repository_with_a_similar_name_still_publishes(self) -> None:
        # No false refusal: a repository next to the development remote is a
        # different repository.
        development = self.add_development_remote()
        sibling = Path(self.tempdir.name) / "dev-product.git"
        subprocess.run(["git", "init", "--bare", "-q", str(sibling)], check=True)
        self.write_manifest("source: product", f"remote: {sibling}")
        self.commit("point at a sibling repository")

        result = self.run_publish()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            git("for-each-ref", "--format=%(refname)", cwd=sibling).stdout.split(),
            ["refs/heads/main", "refs/tags/v1.2.3"],
        )
        self.assertEqual(git("for-each-ref", cwd=development).stdout.strip(), "")

    def test_a_second_branch_on_the_product_remote_is_refused(self) -> None:
        # AC-3, enforced (D-026): a branch other than main is a refusal naming
        # every extra branch and the command that removes them.
        self.publish_once()
        head = git("rev-parse", "refs/heads/main", cwd=self.repo).stdout.strip()
        git("push", "-q", str(self.remote), f"{head}:refs/heads/feature/x", cwd=self.repo)
        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")

        before = self.snapshot()
        result = self.run_publish()

        self.assert_refused(result, before, "the product remote has branches other than main")
        self.assertIn("feature/x", result.stderr)
        self.assertIn(":refs/heads/feature/x", result.stderr)

    def test_every_offending_manifest_entry_is_named(self) -> None:
        # AC-5: one refusal names *each* offending entry, not just the first.
        self.write_manifest(
            "source: openspec",
            "readme: docs/guide.md",
            f"remote: {self.remote_url}",
        )
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is development content")
        self.assertIn('source "openspec" is development content', result.stderr)
        self.assertIn('readme "docs/guide.md" is development content', result.stderr)

    def test_a_bad_boolean_names_its_line(self) -> None:
        # T-019: the message must name the line the field is on, like every other
        # manifest error, not "line 0".
        self.write_manifest(
            "source: product",
            f"remote: {self.remote_url}",
            "license: LICENSE",
            "allow_local: maybe",
        )
        (self.repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
        self.commit("a manifest with a bad boolean")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, '"allow_local" must be true or false (line 4)')

    def test_a_different_repository_of_the_same_host_is_not_refused(self) -> None:
        neighbour = Path(self.tempdir.name) / "neighbour.git"
        subprocess.run(["git", "init", "--bare", "-q", str(neighbour)], check=True)
        git("remote", "add", "origin", "file://" + str(neighbour), cwd=self.repo)
        git("remote", "add", "upstream", "https://github.com/me/repo.git", cwd=self.repo)

        result = self.run_publish()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.published_paths(), ["CHANGELOG.md", "README.md", "VERSION", "src/app.py"]
        )

    # --- guard 8: the working tree ---------------------------------------

    def test_dirty_tree_is_refused(self) -> None:
        (self.repo / "product" / "draft.txt").write_text("x\n", encoding="utf-8")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "the working tree is dirty")
        self.assertIn("product/draft.txt", result.stderr)

    # --- guard 9: the built tree ------------------------------------------

    def test_symlink_is_refused(self) -> None:
        lib = self.repo / "product" / "lib"
        lib.mkdir()
        os.symlink("../VERSION", lib / "x")
        self.commit("add a symlink")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, 'published path "lib/x" is a symlink')

    def test_gitlink_is_refused(self) -> None:
        nested = self.repo / "product" / "vendor" / "sub"
        nested.mkdir(parents=True)
        git("init", "-q", cwd=nested)
        git("config", "user.email", "v@example.com", cwd=nested)
        git("config", "user.name", "V", cwd=nested)
        (nested / "v.txt").write_text("v\n", encoding="utf-8")
        git("add", "-A", cwd=nested)
        git("commit", "-q", "-m", "nested", cwd=nested)
        self.commit("add a nested repository")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a gitlink")

    def test_feedback_artifact_is_refused(self) -> None:
        artifact = self.repo / "product" / "feedback" / "iter-01"
        artifact.mkdir(parents=True)
        (artifact / "00-frame.md").write_text("frame\n", encoding="utf-8")
        self.commit("add a feedback artifact inside the product")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "is a feedback artifact")

    def test_development_content_at_the_product_root_is_refused(self) -> None:
        specs = self.repo / "product" / "openspec"
        specs.mkdir()
        (specs / "spec.md").write_text("spec\n", encoding="utf-8")
        self.commit("add openspec inside the product")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(
            result, before, "is development content at the product root"
        )

    # --- guard 10: the product version ------------------------------------

    def test_version_and_changelog_must_agree(self) -> None:
        (self.repo / "product" / "CHANGELOG.md").write_text(
            "# Changelog\n\n## [1.1.0] - 2026-01-01\n\n- older\n", encoding="utf-8"
        )
        self.commit("rewrite the product changelog")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "does not match the top CHANGELOG.md section")

    def test_missing_product_version_is_refused(self) -> None:
        (self.repo / "product" / "VERSION").unlink()
        self.commit("drop the product version")
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "the published tree has no VERSION")

    # --- the dry run ------------------------------------------------------

    def test_dry_run_prints_the_plan_and_publishes_nothing(self) -> None:
        before = self.snapshot()
        status_before = git("status", "--porcelain", cwd=self.repo).stdout
        commits_before = self.count_objects("commit")
        tags_before = self.count_objects("tag")

        result = self.run_publish("--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("source product", result.stdout)
        self.assertIn("base: none (first publication)", result.stdout)
        self.assertIn("product 1.2.3, tag v1.2.3", result.stdout)
        self.assertIn("--dry-run: nothing published", result.stdout)
        for path in ("CHANGELOG.md", "README.md", "VERSION", "src/app.py"):
            self.assertIn(path, result.stdout.splitlines())
        self.assertIn("changes against the product remote:", result.stdout)

        self.assertEqual(self.snapshot(), before)
        self.assertEqual(git("status", "--porcelain", cwd=self.repo).stdout, status_before)
        self.assertEqual(self.count_objects("commit"), commits_before)
        self.assertEqual(self.count_objects("tag"), tags_before)

        tree = ""
        for line in result.stdout.splitlines():
            if line.startswith("publish-product: tree "):
                tree = line.split("tree ", 1)[1].split(",", 1)[0]
        self.assertTrue(tree, result.stdout)
        self.assertEqual(git("cat-file", "-t", tree, cwd=self.repo).stdout.strip(), "tree")

    def test_dry_run_from_a_subdirectory_behaves_identically(self) -> None:
        root = self.run_publish("--dry-run")
        nested = subprocess.run(
            ["sh", "../scripts/publish-product.sh", "--dry-run"],
            cwd=self.repo / "product",
            capture_output=True,
            text=True,
            check=False,
            env=clean_env(),
        )
        self.assertEqual(nested.returncode, 0, nested.stderr)
        self.assertEqual(nested.stdout, root.stdout)

    def test_documented_dry_run_command(self) -> None:
        # The exact command string the docs print (README.md "Publish the product").
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(DOCUMENTED_DRY_RUN, readme.splitlines())
        result = subprocess.run(
            ["sh"] + DOCUMENTED_DRY_RUN.split()[1:],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=clean_env(),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--dry-run: nothing published", result.stdout)
        self.assertEqual(self.remote_refs(), "")

    # --- the publication --------------------------------------------------

    def test_first_publication_is_a_root_commit_with_a_tag(self) -> None:
        result = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("pushing 1 commit + 1 tag atomically", result.stdout)
        self.assertIn("done: product 1.2.3 -> main", result.stdout)

        head = git("rev-parse", "refs/heads/main", cwd=self.remote).stdout.strip()
        self.assertEqual(git("rev-list", "--count", "main", cwd=self.remote).stdout.strip(), "1")
        self.assertEqual(git("rev-list", "--parents", "-1", head, cwd=self.remote).stdout.strip(), head)

        tag = git("rev-parse", "--verify", "refs/tags/v1.2.3", cwd=self.remote).stdout.strip()
        self.assertEqual(git("cat-file", "-t", tag, cwd=self.remote).stdout.strip(), "tag")
        self.assertEqual(
            git("rev-parse", "refs/tags/v1.2.3^{commit}", cwd=self.remote).stdout.strip(), head
        )

        self.assertEqual(
            self.published_paths(), ["CHANGELOG.md", "README.md", "VERSION", "src/app.py"]
        )
        # The product repository exposes one branch, and the development
        # repository gained no ref at all.
        self.assertEqual(
            git("for-each-ref", "--format=%(refname)", "refs/heads", cwd=self.remote).stdout.split(),
            ["refs/heads/main"],
        )
        self.assertEqual(git("for-each-ref", "refs/tags", cwd=self.repo).stdout.strip(), "")
        self.assertEqual(git("status", "--porcelain", cwd=self.repo).stdout.strip(), "")

        message = git("log", "-1", "--format=%B", "main", cwd=self.remote).stdout
        self.assertIn("Product-Release: 1.2.3", message)
        self.assertIn("Product-Source: ", message)

    def test_second_publication_adds_exactly_one_commit(self) -> None:
        self.publish_once()
        first = git("rev-parse", "refs/heads/main", cwd=self.remote).stdout.strip()

        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")
        result = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)

        head = git("rev-parse", "refs/heads/main", cwd=self.remote).stdout.strip()
        self.assertNotEqual(head, first)
        self.assertEqual(git("rev-list", "--count", "main", cwd=self.remote).stdout.strip(), "2")
        self.assertEqual(
            git("rev-parse", f"{head}^", cwd=self.remote).stdout.strip(), first
        )
        self.assertEqual(
            git("rev-parse", "refs/tags/v1.3.0^{commit}", cwd=self.remote).stdout.strip(), head
        )
        self.assertEqual(git("for-each-ref", "refs/tags", cwd=self.repo).stdout.strip(), "")

    def test_product_own_docs_and_scripts_are_published(self) -> None:
        # D-019: a directory the product owns itself is not development content.
        (self.repo / "product" / "docs").mkdir()
        (self.repo / "product" / "docs" / "guide.md").write_text("guide\n", encoding="utf-8")
        (self.repo / "product" / "scripts").mkdir()
        (self.repo / "product" / "scripts" / "build.sh").write_text("#!\n", encoding="utf-8")
        self.commit("give the product its own docs and scripts")

        result = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = self.published_paths()
        self.assertIn("docs/guide.md", paths)
        self.assertIn("scripts/build.sh", paths)

    def test_published_tree_is_the_source_root_plus_the_overrides(self) -> None:
        (self.repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
        self.write_manifest(
            "source: product", "license: LICENSE", f"remote: {self.remote_url}"
        )
        self.commit("declare the license override")

        result = self.run_publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.published_paths(),
            ["CHANGELOG.md", "LICENSE", "README.md", "VERSION", "src/app.py"],
        )

    def test_the_documented_example_manifest_is_publishable(self) -> None:
        # The example the docs point at, with its comments, must actually work: a
        # `readme` inside the source root would collide with the stripped path.
        example = ROOT / "examples" / "product-publication" / "publish.yaml"
        text = example.read_text(encoding="utf-8").replace(
            "git@example.com:acme/product.git", self.remote_url
        )
        (self.repo / "publish.yaml").write_text(text, encoding="utf-8")
        (self.repo / "LICENSE").write_text("MIT\n", encoding="utf-8")
        self.commit("use the documented example manifest")

        # The example is a network remote: local publishing stays off there.
        self.assertIn("allow_local", text)
        (self.repo / "publish.yaml").write_text(
            text + "allow_local: true\n", encoding="utf-8"
        )
        self.commit("opt into local publishing for the fixture")

        result = self.run_publish("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("source product", result.stdout)

    # --- guards 11 to 14: the product remote ------------------------------

    def test_remote_moved_behind_our_back_is_refused(self) -> None:
        self.publish_once()
        # Bump the product version first: with v1.2.3 still the current version
        # the duplicate-tag guard (12) fires before the drift guard (13).
        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")
        foreign = self.push_foreign_commit()
        before = self.snapshot()
        result = self.run_publish("--dry-run")
        self.assert_refused(result, before, "which is not a product release of this project")
        self.assertIn(foreign, result.stderr)
        self.assertIn("1.3.0", result.stderr)

    def test_duplicate_tag_is_refused(self) -> None:
        self.publish_once()
        before = self.snapshot()
        result = self.run_publish()
        self.assert_refused(result, before, "tag v1.2.3 already exists on the product remote")
        self.assertEqual(git("rev-list", "--count", "main", cwd=self.remote).stdout.strip(), "1")

    def test_stale_lease_leaves_the_remote_unchanged(self) -> None:
        # The race is made deterministic: a pre-push hook moves the remote main
        # between the command's own read and its push.
        self.publish_once()
        foreign_repo = Path(self.tempdir.name) / "foreign"
        foreign_repo.mkdir()
        git("init", "-q", "-b", "main", cwd=foreign_repo)
        git("config", "user.email", "f@example.com", cwd=foreign_repo)
        git("config", "user.name", "F", cwd=foreign_repo)
        (foreign_repo / "x.txt").write_text("x\n", encoding="utf-8")
        git("add", "-A", cwd=foreign_repo)
        git("commit", "-q", "-m", "foreign", cwd=foreign_repo)
        git("push", "-q", str(self.remote), "main:refs/keep/foreign", cwd=foreign_repo)
        foreign = git("rev-parse", "refs/keep/foreign", cwd=self.remote).stdout.strip()

        hook = self.repo / ".git" / "hooks" / "pre-push"
        hook.write_text(
            "#!/bin/sh\n" f'git --git-dir="{self.remote}" update-ref refs/heads/main {foreign}\n',
            encoding="utf-8",
        )
        hook.chmod(0o755)

        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")
        tags_before = git("for-each-ref", "refs/tags", cwd=self.remote).stdout
        result = self.run_publish()

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("the atomic push failed", result.stderr)
        # T-016: the remote may have moved, so the remedy must not claim
        # otherwise.
        self.assertIn("re-read the product remote", result.stderr)
        self.assertNotIn("is unchanged", result.stderr)
        self.assertNotIn("same base", result.stderr)
        self.assertEqual(
            git("rev-parse", "refs/heads/main", cwd=self.remote).stdout.strip(), foreign
        )
        self.assertEqual(git("for-each-ref", "refs/tags", cwd=self.remote).stdout, tags_before)
        self.assertEqual(git("for-each-ref", "refs/tags", cwd=self.repo).stdout.strip(), "")

    def test_failing_push_leaves_the_remote_unchanged(self) -> None:
        self.publish_once()
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho 'server says no' >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)

        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")
        before = self.snapshot()
        result = self.run_publish()

        self.assert_refused(
            result,
            before,
            "the atomic push failed; nothing was published",
        )
        self.assertIn("re-read the product remote", result.stderr)
        self.assertNotIn("is unchanged", result.stderr)
        self.assertEqual(git("rev-list", "--count", "main", cwd=self.remote).stdout.strip(), "1")
        self.assertNotIn(
            "refs/tags/v1.3.0", git("for-each-ref", cwd=self.remote).stdout
        )

    def test_a_refusal_creates_no_local_tag(self) -> None:
        self.publish_once()
        self.push_foreign_commit()
        self.write_product("1.3.0", "2026-01-02", ["hello", "more"])
        self.commit("product 1.3.0")
        self.run_publish()
        self.assertEqual(git("for-each-ref", "refs/tags", cwd=self.repo).stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
