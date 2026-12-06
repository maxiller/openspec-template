from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-config-injection.sh"
CONFIG = ROOT / "openspec" / "config.yaml"

# A fake CLI records the project config exactly like the real one exposes it:
# `rules` for proposal/specs/design/tasks and `operationGuidance` for
# apply/archive. FAKE_OPENSPEC_DROP_ARTIFACT removes one rule for an artifact,
# reproducing a silent config-parser drop without touching the real CLI.
FAKE_CLI = textwrap.dedent(
    '''\
    #!/usr/bin/env python3
    import json
    import os
    import sys
    from pathlib import Path

    def lists_by_path():
        lines = [
            line
            for line in Path("openspec/config.yaml").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        entries = {}
        stack = []
        for line in lines:
            depth = len(line) - len(line.lstrip(" "))
            body = line.strip()
            if body.startswith("- "):
                key = tuple(name for _, name in stack)
                entries.setdefault(key, []).append(body[2:])
                continue
            if ":" not in body:
                continue
            key, _, value = body.partition(":")
            while stack and stack[-1][0] >= depth:
                stack.pop()
            if not value.strip():
                stack.append((depth, key.strip()))
        return entries

    args = sys.argv[1:]
    if args and args[0] == "new":
        sys.exit(0)
    if args and args[0] == "instructions":
        artifact = args[1]
        entries = lists_by_path()
        if artifact in ("proposal", "specs", "design", "tasks"):
            rules = entries.get(("rules", artifact), [])
            if os.environ.get("FAKE_OPENSPEC_DROP_ARTIFACT") == artifact and rules:
                rules = rules[1:]
            print(json.dumps({"rules": rules}))
        else:
            guidance = entries.get(("operations", artifact, "guidance"), [])
            print(json.dumps({"operationGuidance": guidance}))
        sys.exit(0)
    sys.exit(2)
    '''
)


class ConfigInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.fake = Path(self.tempdir.name) / "openspec-fake"
        self.fake.write_text(FAKE_CLI, encoding="utf-8")
        self.fake.chmod(0o755)
        self.env = dict(os.environ)
        self.env["OPENSPEC"] = str(self.fake)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def run_check(self, drop: str | None = None) -> subprocess.CompletedProcess[str]:
        env = dict(self.env)
        if drop:
            env["FAKE_OPENSPEC_DROP_ARTIFACT"] = drop
        else:
            env.pop("FAKE_OPENSPEC_DROP_ARTIFACT", None)
        return subprocess.run(
            ["sh", str(SCRIPT)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def test_declared_rules_and_guidance_reach_the_cli(self) -> None:
        completed = self.run_check()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("guidance and rules reach the CLI", completed.stdout)

    def test_dropped_rule_fails_the_check(self) -> None:
        # F-1: before this change the check looked only at apply/archive
        # guidance, so a dropped rules.specs entry passed silently.
        completed = self.run_check(drop="specs")
        self.assertNotEqual(completed.returncode, 0, completed.stdout)
        self.assertIn("rules.specs", completed.stderr)
        self.assertIn("but the CLI applied", completed.stderr)

    def test_config_specs_rule_requires_rfc2119_keywords(self) -> None:
        # F-1: the rule the agent sees where it writes the spec.
        text = CONFIG.read_text(encoding="utf-8")
        self.assertIn("SHALL", text)
        self.assertIn("MUST", text)


if __name__ == "__main__":
    unittest.main()
