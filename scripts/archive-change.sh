#!/bin/sh
# Archive a change through its gate — the only sanctioned way to archive.
#
# `openspec archive <change> -y` on its own skips the feedback gate entirely:
# a change with an unfinished cycle archives cleanly, and `--all` stops seeing
# it because it is no longer active. This wrapper keeps the gate mandatory.
#
#   sh scripts/archive-change.sh <change>
#
# Steps:
#   0. plan the Purpose of every capability the change adds (its first ADDED
#      requirement); refuse before anything else when one has none;
#   1. --gate archive (== --final) on the change;
#   2. openspec archive <change> -y;
#   3. --archived-only: the produced archive must itself be a valid cycle;
#   4. fill the planned Purpose, then `openspec validate --all --strict`: a
#      failure exits non-zero and names the failing spec.
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"

if [ "$#" -ne 1 ]; then
  echo "usage: sh scripts/archive-change.sh <change>" >&2
  exit 2
fi
change="$1"

# The interpreter and the CLI lookup are shared (scripts/lib/python.sh); a
# missing CLI is this wrapper's own refusal, in its own words (design §7).
. "$repo/scripts/lib/python.sh"

openspec_bin="$(resolve_openspec "$repo" 2>/dev/null)" || openspec_bin=""
if [ -z "$openspec_bin" ]; then
  echo "error: openspec CLI not found; archiving requires it." >&2
  echo "       install it globally or add it as a devDependency." >&2
  exit 1
fi

plan="$(mktemp)"
trap 'rm -f "$plan"' EXIT
"$python_bin" scripts/_internal.py purpose-plan --change "$change" --out "$plan"

"$python_bin" scripts/verify-feedback.py --change "$change" --gate archive

"$openspec_bin" archive "$change" -y

"$python_bin" scripts/verify-feedback.py --archived-only

"$python_bin" scripts/_internal.py purpose-fill --plan "$plan"
OPENSPEC="$openspec_bin" "$python_bin" scripts/_internal.py strict-specs

echo "archived: $change"
