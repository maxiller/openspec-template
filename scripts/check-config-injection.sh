#!/bin/sh
# Verify that openspec/config.yaml actually reaches the CLI.
#
# A guidance entry written as a plain scalar that contains ": " is parsed by
# the CLI as a mapping, the whole operation is dropped, and the agent never
# sees the framework's instructions for apply/archive. The failure is silent:
# commands still work, only a line on stderr hints at it.
#
# The check runs the real CLI against a throwaway copy of the project config
# and compares what the project declares with what the CLI reports.
#
#   sh scripts/check-config-injection.sh
#
# Exits 0 when the CLI is absent (the check needs a CLI to be meaningful and
# CI always has one).
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
config="$repo/openspec/config.yaml"

if [ ! -f "$config" ]; then
  echo "check-config-injection: $config not found" >&2
  exit 1
fi

# The interpreter and the CLI lookup are shared (scripts/lib/python.sh); a
# missing CLI is this check's own skip, in its own words (design §7).
. "$repo/scripts/lib/python.sh"

# Static part: a plain scalar (list item or mapping value) that contains a
# colon followed by a space is parsed as a mapping, so the whole list is
# dropped by the CLI. This is cheap and covers rules.* and guidance alike.
if ! "$python_bin" - "$config" <<'PY'
import re
import sys

config = sys.argv[1]
problems = []
for number, line in enumerate(open(config, encoding="utf-8").read().splitlines(), 1):
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        continue
    if stripped.startswith("- "):
        value = stripped[2:]
        if value.startswith(('"', "'")):
            continue
        if ": " in value or value.endswith(":"):
            problems.append((number, stripped))
    elif re.match(r"^[a-zA-Z][^:]*: [^\s>|\[]", stripped):
        # A mapping value starting with a scalar is fine; only a second
        # colon-space inside an unquoted value is suspicious.
        head, _, rest = stripped.partition(": ")
        if ": " in rest and not rest.startswith(('"', "'")):
            problems.append((number, stripped))

if problems:
    for number, line in problems:
        print(
            f"check-config-injection: line {number}: an unquoted value contains "
            f"\": \" and will be parsed as a mapping:\n  {line}",
            file=sys.stderr,
        )
    print(
        "check-config-injection: quote such values in double quotes; "
        "otherwise the CLI drops the whole list silently",
        file=sys.stderr,
    )
    sys.exit(1)
PY
then
  exit 1
fi

openspec_bin="$(resolve_openspec "$repo" 2>/dev/null)" || openspec_bin=""
if [ -z "$openspec_bin" ]; then
  echo "check-config-injection: openspec CLI not found; skipping"
  exit 0
fi

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/openspec"
cp "$config" "$work/openspec/config.yaml"

if ! (cd "$work" && "$openspec_bin" new change injection-probe >/dev/null 2>&1); then
  echo "check-config-injection: could not scaffold a probe change" >&2
  exit 1
fi

status=0
for operation in apply archive; do
  if ! (cd "$work" && "$openspec_bin" instructions "$operation" \
      --change injection-probe --json) >"$work/$operation.json" 2>"$work/$operation.err"; then
    echo "check-config-injection: openspec instructions $operation failed" >&2
    cat "$work/$operation.err" >&2
    status=1
    continue
  fi
  if ! "$python_bin" - "$operation" "$config" "$work/$operation.json" "$work/$operation.err" <<'PY'
import json
import re
import sys

operation, config_path, json_path, err_path = sys.argv[1:5]
failed = False

stderr_text = open(err_path, encoding="utf-8").read()
if "ignoring" in stderr_text and "guidance" in stderr_text:
    print(
        f"check-config-injection: CLI dropped operation guidance for '{operation}':\n"
        + stderr_text.strip(),
        file=sys.stderr,
    )
    failed = True

# Count what the project declares for this operation. Counting follows the
# YAML structure (a block is "deeper indent than its parent"), not fixed
# indent widths, so re-indenting the file legally cannot fail the check.
def indent_of(line):
    return len(line) - len(line.lstrip(" "))

lines = [
    line
    for line in open(config_path, encoding="utf-8").read().splitlines()
    if line.strip() and not line.lstrip().startswith("#")
]

declared = 0
operation_indent = None
guidance_indent = None
for line in lines:
    depth = indent_of(line)
    body = line.strip()
    if operation_indent is None:
        if re.match(rf"{operation}:\s*$", body):
            operation_indent = depth
        continue
    if depth <= operation_indent:
        # Left the operation block.
        break
    if guidance_indent is None:
        if body == "guidance:":
            guidance_indent = depth
        continue
    if depth <= guidance_indent:
        # Left the guidance list.
        break
    if body.startswith("- "):
        declared += 1

payload = json.load(open(json_path, encoding="utf-8"))
applied = payload.get("operationGuidance") or []
if declared != len(applied):
    print(
        f"check-config-injection: '{operation}' declares {declared} guidance "
        f"entries but the CLI applied {len(applied)}",
        file=sys.stderr,
    )
    failed = True
elif declared == 0:
    print(
        f"check-config-injection: '{operation}' declares no guidance; the "
        "project contract is empty",
        file=sys.stderr,
    )
    failed = True
sys.exit(1 if failed else 0)
PY
  then
    status=1
  fi
done

if [ "$status" -ne 0 ]; then
  exit 1
fi

# Artifact rules: the same silent-drop failure applies to rules.proposal,
# rules.specs, rules.design, and rules.tasks. Compare each declared list with
# the `rules` array the CLI applies for that artifact; fail on a dropped entry.
for artifact in proposal specs design tasks; do
  if ! (cd "$work" && "$openspec_bin" instructions "$artifact" \
      --change injection-probe --json) >"$work/rules-$artifact.json" \
      2>"$work/rules-$artifact.err"; then
    echo "check-config-injection: openspec instructions $artifact failed" >&2
    cat "$work/rules-$artifact.err" >&2
    status=1
    continue
  fi
  if ! "$python_bin" - "$artifact" "$config" "$work/rules-$artifact.json" \
      "$work/rules-$artifact.err" <<'PY'
import json
import sys

artifact, config_path, json_path, err_path = sys.argv[1:5]
failed = False

stderr_text = open(err_path, encoding="utf-8").read()
if "ignoring" in stderr_text and "rule" in stderr_text:
    print(
        f"check-config-injection: CLI dropped rules for '{artifact}':\n"
        + stderr_text.strip(),
        file=sys.stderr,
    )
    failed = True

# Structural YAML-subset walk: a list item belongs to the innermost mapping
# key above it. This follows indentation, so re-indenting the config cannot
# break the count.
lines = [
    line
    for line in open(config_path, encoding="utf-8").read().splitlines()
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

declared = len(entries.get(("rules", artifact), []))
payload = json.load(open(json_path, encoding="utf-8"))
applied = payload.get("rules")
if not isinstance(applied, list):
    print(
        f"check-config-injection: '{artifact}' JSON has no rules array",
        file=sys.stderr,
    )
    failed = True
elif declared != len(applied):
    print(
        f"check-config-injection: 'rules.{artifact}' declares {declared} entries "
        f"but the CLI applied {len(applied)}",
        file=sys.stderr,
    )
    failed = True
elif declared == 0:
    print(
        f"check-config-injection: 'rules.{artifact}' declares no rules; the "
        "project contract is empty",
        file=sys.stderr,
    )
    failed = True
sys.exit(1 if failed else 0)
PY
  then
    status=1
  fi
done

if [ "$status" -ne 0 ]; then
  exit 1
fi
echo "check-config-injection: guidance and rules reach the CLI"
