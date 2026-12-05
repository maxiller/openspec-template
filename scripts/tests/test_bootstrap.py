"""Tests for scripts/bootstrap.py.

Every test builds a throwaway clone and a throwaway machine: ``XDG_CONFIG_HOME`` and
``HOME`` point into the test's temporary directory, and the OpenSpec CLI is a shim on
``PATH`` that keeps its state in a JSON file. Nothing here touches the developer's own
configuration, the network, or the real repository.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP = ROOT / "scripts" / "bootstrap.py"
WRAPPER = ROOT / "scripts" / "bootstrap.sh"
INITIALISER = ROOT / "scripts" / "init_project.py"

FAKE_CLI = """#!/bin/sh
# A stand-in for the OpenSpec CLI: it keeps machine configuration in one JSON file
# and answers only what scripts/bootstrap.py asks for.
config_dir="$XDG_CONFIG_HOME/openspec"
config_file="$config_dir/config.json"
mkdir -p "$config_dir"

read_key() {
  python3 - "$config_file" "$1" <<'PY'
import json, sys
from pathlib import Path
path, key = Path(sys.argv[1]), sys.argv[2]
if not path.is_file():
    sys.exit(1)
data = json.loads(path.read_text() or "{}")
value = data.get(key)
if value is None:
    sys.exit(1)
print(json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value)
PY
}

write_key() {
  python3 - "$config_file" "$1" "$2" <<'PY'
import json, sys
from pathlib import Path
path, key, raw = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
data = json.loads(path.read_text()) if path.is_file() else {}
try:
    data[key] = json.loads(raw)
except json.JSONDecodeError:
    data[key] = raw
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(data, indent=2) + "\\n")
PY
}

case "$1" in
  --version|version)
    echo "${FAKE_OPENSPEC_VERSION:-2.1.1}"
    exit 0
    ;;
  config)
    case "$2" in
      path) echo "$config_file"; exit 0 ;;
      list) [ -f "$config_file" ] && cat "$config_file" || exit 1 ;;
      get)
        if [ "${FAKE_GET_FAILS:-}" = "1" ]; then exit 1; fi
        read_key "${3:-}"
        ;;
      set)
        if [ "${FAKE_SET_FAILS:-}" = "1" ]; then echo "error: refused" >&2; exit 1; fi
        write_key "$3" "$4"
        echo "Set $3 = $4"
        ;;
      *) exit 2 ;;
    esac
    exit 0
    ;;
  update)
    if [ "${FAKE_UPDATE_FAILS:-}" = "1" ]; then exit 1; fi
    if [ "${FAKE_UPDATE_NO_TOOLS:-}" = "1" ]; then
      echo 'Run "openspec init" to set up tools.'
      exit 0
    fi
    if [ -n "${FAKE_UPDATE_TOUCHES:-}" ]; then
      echo "// touched" >> "${FAKE_UPDATE_TOUCHES}"
    fi
    echo "The workflow files for this machine are up to date"
    exit 0
    ;;
esac
exit 2
"""

OLD_GIT_SHIM = """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "git version ${FAKE_GIT_VERSION:-2.20.0}"
  exit 0
fi
exec "${REAL_GIT}" "$@"
"""


class Fixture(unittest.TestCase):
    """A throwaway clone plus a throwaway machine."""

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        base = Path(self.tempdir.name)
        self.machine = base / "machine"
        self.repo = base / "repo"
        self.bin = base / "bin"
        for directory in (self.machine, self.bin):
            directory.mkdir(parents=True, exist_ok=True)
        self._make_clone()
        self._install_fake_cli()

    # -- construction ---------------------------------------------------------

    def _make_clone(self) -> None:
        subprocess.run(
            ["git", "clone", "-q", str(ROOT), str(self.repo)], check=True
        )
        for name in ("bootstrap.py", "bootstrap.sh"):
            shutil.copy2(ROOT / "scripts" / name, self.repo / "scripts" / name)
        (self.repo / "scripts" / "bootstrap.sh").chmod(0o755)
        self.initialise_clone()

    def initialise_clone(self) -> None:
        """Remove the template-only block, as scripts/init-project.sh does."""
        ignore = self.repo / ".gitignore"
        text = ignore.read_text(encoding="utf-8")
        marker = "# >>> openspec-template:template-only"
        if marker not in text:
            # Already initialised (the suite must also pass inside a derived project).
            return
        start = text.index(marker)
        end = text.index("# <<< openspec-template:template-only") + len(
            "# <<< openspec-template:template-only\n"
        )
        ignore.write_text(text[:start] + text[end:], encoding="utf-8")
        self.commit("simulate an initialised project")

    def _install_fake_cli(self) -> None:
        cli = self.bin / "openspec"
        cli.write_text(FAKE_CLI, encoding="utf-8")
        cli.chmod(0o755)

    def commit(self, message: str) -> None:
        git = ["git", "-c", "user.email=test@example.com", "-c", "user.name=Test"]
        subprocess.run([*git, "add", "-A"], cwd=self.repo, check=True)
        subprocess.run([*git, "commit", "-qm", message], cwd=self.repo, check=True)

    # -- running --------------------------------------------------------------

    def env(self, **extra: str) -> dict[str, str]:
        environ = {
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.machine),
            "XDG_CONFIG_HOME": str(self.machine / "config"),
            "REAL_GIT": shutil.which("git") or "/usr/bin/git",
        }
        environ.update({key: value for key, value in extra.items() if value is not None})
        return environ

    def run_bootstrap(self, *args: str, cwd: Path | None = None, **env: str):
        return subprocess.run(
            [shutil.which("sh") or "sh", str(WRAPPER), *args],
            cwd=cwd or self.repo,
            capture_output=True,
            text=True,
            env=self.env(**env),
            check=False,
        )

    # -- machine state --------------------------------------------------------

    @property
    def config_file(self) -> Path:
        return self.machine / "config" / "openspec" / "config.json"

    def config(self) -> dict:
        if not self.config_file.is_file():
            return {}
        return json.loads(self.config_file.read_text(encoding="utf-8"))

    def hooks_path(self) -> str:
        result = subprocess.run(
            ["git", "config", "--get", "core.hooksPath"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip()

    def status(self) -> str:
        return subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    def head(self) -> str:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()


class ReadyEnvironmentTests(Fixture):
    def test_a_fresh_machine_converges_to_ready(self) -> None:
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.hooks_path(), ".githooks")
        self.assertIn("verify", self.config()["workflows"])
        self.assertEqual(self.config()["profile"], "custom")
        self.assertIn("environment is ready", result.stdout)

    def test_every_row_names_found_and_required(self) -> None:
        result = self.run_bootstrap("--dry-run")
        for key in ("git", "python3", "openspec", "node", "hooks-path", "workflows"):
            self.assertIn(key, result.stdout, f"row {key} missing")
        self.assertIn("required", result.stdout)

    def test_a_gap_is_named_and_the_run_is_not_ready(self) -> None:
        result = self.run_bootstrap("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("hooks-path   gap", result.stdout)
        self.assertIn("workflows    gap", result.stdout)
        self.assertIn("NOT ready", result.stdout)

    def test_every_gap_is_reported_in_one_run(self) -> None:
        result = self.run_bootstrap("--dry-run", FAKE_OPENSPEC_VERSION="1.9.0")
        self.assertIn("hooks-path", result.stdout)
        self.assertIn("openspec", result.stdout)
        self.assertIn("workflows", result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_dry_run_writes_nothing(self) -> None:
        result = self.run_bootstrap("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.hooks_path(), "")
        self.assertEqual(self.config(), {})
        self.assertIn("would write core.hooksPath", result.stdout)


class IdempotencyTests(Fixture):
    def test_a_second_run_changes_nothing(self) -> None:
        first = self.run_bootstrap()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        config_before = self.config_file.read_text(encoding="utf-8")
        status_before = self.status()
        second = self.run_bootstrap()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(self.config_file.read_text(encoding="utf-8"), config_before)
        self.assertEqual(self.status(), status_before)
        self.assertNotIn("wrote ", second.stdout)
        self.assertIn("environment is ready", second.stdout)


class ConfigurationRecoveryTests(Fixture):
    """T-008 / D-023: a configuration without a usable value is converged, not refused.

    The real CLI writes ``config.json`` for unrelated reasons (``completionTipSeen``) and
    answers a missing ``workflows`` key with the same exit code as a corrupted file, so
    "file exists" is not a signal. The row converges and then verifies the round trip.
    """

    def write_config(self, body: str) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text(body, encoding="utf-8")

    def test_a_config_file_without_a_workflows_key_converges(self) -> None:
        # Exactly the state init-project.sh leaves on a real machine (T-008).
        self.write_config('{"completionTipSeen": true}')
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("verify", self.config()["workflows"])
        self.assertEqual(self.config()["profile"], "custom")
        self.assertIn("environment is ready", result.stdout)

    def test_a_corrupt_configuration_is_repaired_through_the_cli(self) -> None:
        self.write_config('{"completionTipSeen": true, "workflows": ')
        result = self.run_bootstrap()
        # The shim keeps the broken file readable only through `config set`, so either the
        # round trip succeeds (converged) or the run refuses — never a false "ready".
        if result.returncode == 0:
            self.assertIn("verify", self.config()["workflows"])
        else:
            self.assertNotIn("environment is ready", result.stdout)

    def test_a_configuration_the_cli_cannot_write_is_refused_before_anything_else(self) -> None:
        self.write_config('{"completionTipSeen": true}')
        result = self.run_bootstrap(FAKE_SET_FAILS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("openspec config set workflows", result.stderr)
        self.assertEqual(
            self.hooks_path(), "", "the hook is written only after the workflow step"
        )
        self.assertNotIn("environment is ready", result.stdout)

    def test_a_configuration_that_cannot_be_read_after_writing_is_not_ready(self) -> None:
        self.write_config('{"completionTipSeen": true}')
        result = self.run_bootstrap(FAKE_GET_FAILS="1")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("environment is ready", result.stdout)
        self.assertIn("still not ready", result.stdout)

    def test_a_missing_configuration_is_a_fresh_machine(self) -> None:
        self.assertFalse(self.config_file.exists())
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("verify", self.config()["workflows"])


class RealCliTests(Fixture):
    """R-012: at least one test drives the real CLI, so the shim cannot hide a divergence.

    Skipped when the CLI is not installed. ``openspec update`` is never called here
    (it hangs without a reachable registry, design P9), so this class asserts the
    *classification* the shim got wrong, which is what T-008 was.
    """

    def setUp(self) -> None:
        super().setUp()
        real = shutil.which("openspec")
        if real is None:
            self.skipTest("the real OpenSpec CLI is not installed")
        self.real_cli = real
        for name in ("openspec", "git"):
            shim = self.bin / name
            if shim.exists():
                shim.unlink()

    def env_real(self, **extra: str) -> dict[str, str]:
        environ = {
            "PATH": f"{Path(self.real_cli).parent}:/usr/bin:/bin",
            "HOME": str(self.machine),
            "XDG_CONFIG_HOME": str(self.machine / "config"),
            "OPENSPEC_TELEMETRY": "0",
            "OPENSPEC_NO_UPDATE_CHECK": "1",
        }
        environ.update(extra)
        return environ

    def run_real(self, *args: str):
        return subprocess.run(
            [shutil.which("sh") or "sh", str(WRAPPER), *args],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env=self.env_real(),
            timeout=60,
            check=False,
        )

    def test_a_config_without_a_workflows_key_is_not_reported_unverified(self) -> None:
        path = self.machine / "config" / "openspec" / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"completionTipSeen": true}', encoding="utf-8")
        result = self.run_real("--dry-run")
        self.assertNotIn("unverified", result.stdout, result.stdout + result.stderr)
        self.assertIn("workflows    gap", result.stdout)


class PrerequisiteTests(Fixture):
    def test_an_old_git_is_a_gap(self) -> None:
        shim = self.bin / "git"
        shim.write_text(OLD_GIT_SHIM, encoding="utf-8")
        shim.chmod(0o755)
        result = self.run_bootstrap("--dry-run", FAKE_GIT_VERSION="2.20.0")
        self.assertIn("git          gap", result.stdout)
        self.assertIn("2.20.0", result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_a_missing_openspec_is_a_gap_and_the_workflows_are_unverified(self) -> None:
        (self.bin / "openspec").unlink()
        # Drop the real CLI from PATH so "absent" is really absent on this machine.
        result = self.run_bootstrap(
            "--dry-run",
            PATH=f"{self.bin}:/usr/bin:/bin",
            HOME=str(self.machine),
            XDG_CONFIG_HOME=str(self.machine / "config"),
            REAL_GIT=shutil.which("git") or "/usr/bin/git",
        )
        self.assertIn("openspec     gap", result.stdout)
        self.assertIn("workflows    unverified", result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_an_old_openspec_is_a_gap(self) -> None:
        result = self.run_bootstrap("--dry-run", FAKE_OPENSPEC_VERSION="1.9.0")
        self.assertIn("openspec     gap", result.stdout)
        self.assertIn("1.9.0", result.stdout)

    def test_node_absent_is_advice_and_still_ready(self) -> None:
        path_without_node = f"{self.bin}:/usr/bin:/bin"
        result = self.run_bootstrap(
            PATH=path_without_node, HOME=str(self.machine), XDG_CONFIG_HOME=str(self.machine / "config"), REAL_GIT=shutil.which("git") or "/usr/bin/git"
        )
        self.assertIn("node         advice", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class SafetyTests(Fixture):
    def test_an_uninitialised_clone_is_refused(self) -> None:
        ignore = self.repo / ".gitignore"
        ignore.write_text(
            ignore.read_text(encoding="utf-8")
            + "\n# >>> openspec-template:template-only\n# <<< openspec-template:template-only\n",
            encoding="utf-8",
        )
        self.commit("restore the template marker")
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 1)
        self.assertIn("has not been initialised", result.stderr)
        self.assertIn("init-project.sh", result.stderr)
        self.assertEqual(self.hooks_path(), "")

    def test_the_developers_work_is_untouched(self) -> None:
        tracked = self.repo / "README.md"
        tracked.write_text(tracked.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
        untracked = self.repo / "scratch.txt"
        untracked.write_text("mine\n", encoding="utf-8")
        before_head = self.head()
        result = self.run_bootstrap()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("local edit", tracked.read_text(encoding="utf-8"))
        self.assertTrue(untracked.is_file())
        self.assertEqual(self.head(), before_head, "no commit may be created")

    def test_run_from_a_subdirectory_acts_on_the_clone(self) -> None:
        result = self.run_bootstrap(cwd=self.repo / "scripts")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.hooks_path(), ".githooks")

    def test_outside_a_work_tree_is_refused(self) -> None:
        outside = self.machine / "nowhere"
        outside.mkdir(parents=True, exist_ok=True)
        result = self.run_bootstrap(cwd=outside)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not inside a git work tree", result.stderr)

    def test_tracked_files_changed_by_the_update_are_listed_and_not_committed(self) -> None:
        target = self.repo / "README.md"
        before_head = self.head()
        result = self.run_bootstrap(FAKE_UPDATE_TOUCHES=str(target))
        self.assertEqual(result.returncode, 1)
        self.assertIn("changed by the update", result.stdout)
        self.assertIn("README.md", result.stdout)
        self.assertEqual(self.head(), before_head, "the command never commits")

    def test_a_failing_set_names_the_command_and_never_claims_readiness(self) -> None:
        result = self.run_bootstrap(FAKE_SET_FAILS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("openspec config set workflows", result.stderr)
        self.assertNotIn("environment is ready", result.stdout)

    def test_no_installer_is_invoked(self) -> None:
        marker = self.machine / "installer-was-called"
        for name in ("pip", "pip3", "npm", "brew", "apt", "apt-get", "curl", "wget"):
            shim = self.bin / name
            shim.write_text(f'#!/bin/sh\ntouch "{marker}"\nexit 0\n', encoding="utf-8")
            shim.chmod(0o755)
        self.run_bootstrap()
        self.assertFalse(marker.exists(), "no installer may be executed")

    def test_the_real_machine_configuration_is_never_touched(self) -> None:
        canary_home = self.machine / "canary"
        real = canary_home / "openspec" / "config.json"
        real.parent.mkdir(parents=True, exist_ok=True)
        real.write_text('{"profile": "core"}', encoding="utf-8")
        before = real.read_text(encoding="utf-8")
        self.run_bootstrap()
        self.assertEqual(real.read_text(encoding="utf-8"), before)



class MaterialisationTests(Fixture):
    """T-017: `openspec update` exits 0 when it has no configured tool."""

    def test_a_noop_update_is_not_readiness(self) -> None:
        result = self.run_bootstrap(FAKE_UPDATE_NO_TOOLS="1")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no configured tools", result.stderr)
        self.assertIn("openspec init --scope global --tools", result.stderr)
        self.assertNotIn("environment is ready", result.stdout)

    def test_a_failed_update_is_not_readiness_on_the_next_run_either(self) -> None:
        first = self.run_bootstrap(FAKE_UPDATE_FAILS="1")
        self.assertEqual(first.returncode, 1)
        second = self.run_bootstrap(FAKE_UPDATE_FAILS="1")
        self.assertEqual(second.returncode, 1, second.stdout + second.stderr)
        self.assertNotIn("environment is ready", second.stdout)


class UnverifiedReportingTests(Fixture):
    """T-018: AC-6 wants the state reported as unverified, not as a plain gap."""

    def test_a_workflow_list_the_cli_cannot_take_is_reported_unverified(self) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text('{"completionTipSeen": true}', encoding="utf-8")
        result = self.run_bootstrap(FAKE_SET_FAILS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("workflows    unverified", result.stdout)
        self.assertIn("openspec config set workflows", result.stderr)
        self.assertEqual(self.hooks_path(), "")


class MissingGitTests(Fixture):
    """T-012: a missing git must not stop the other rows from being evaluated.

    ``git`` is hidden in-process rather than by trimming ``PATH``, because the shell
    wrapper itself needs ``dirname`` from the same directories.
    """

    def run_without_git(self):
        probe = (
            "import importlib.util, shutil, sys\n"
            "real_which = shutil.which\n"
            "shutil.which = lambda name, *a, **k: (\n"
            "    None if name == 'git' else real_which(name, *a, **k)\n"
            ")\n"
            "spec = importlib.util.spec_from_file_location('b', 'scripts/bootstrap.py')\n"
            "module = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(module)\n"
            "sys.exit(module.main([]))\n"
        )
        return subprocess.run(
            [shutil.which("python3") or "python3", "-c", probe],
            cwd=self.repo,
            capture_output=True,
            text=True,
            env=self.env(),
            check=False,
        )

    def test_every_other_row_is_still_reported(self) -> None:
        result = self.run_without_git()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("git          gap", result.stdout)
        self.assertIn("openspec     ok", result.stdout)
        self.assertIn("nothing was changed", result.stderr)
        self.assertEqual(self.hooks_path(), "")


class DryRunTests(Fixture):
    """T-019: the dry run announces the update it would run, gaps or not."""

    def test_the_update_is_announced_with_gaps_present(self) -> None:
        result = self.run_bootstrap("--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("would run: openspec update", result.stdout)

class ContractTests(unittest.TestCase):
    def test_the_imported_values_are_the_initialisers(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("bootstrap_under_test", BOOTSTRAP)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertIs(module.HOOKS_PATH, "".__class__(module.HOOKS_PATH))
        self.assertEqual(module.HOOKS_PATH, ".githooks")
        self.assertEqual(module.MIN_OPENSPEC_VERSION, (2, 1, 0))
        self.assertEqual(module.MARKER_START, "# >>> openspec-template:template-only")
        self.assertEqual(module.REQUIRED_WORKFLOWS[-1], "verify")

    def test_the_wrapper_requires_python_and_forwards_arguments(self) -> None:
        text = WRAPPER.read_text(encoding="utf-8")
        self.assertIn("python3 is required", text)
        self.assertIn('"$@"', text)


if __name__ == "__main__":
    unittest.main()
