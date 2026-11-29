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
#   1. --gate archive (== --final) on the change;
#   2. openspec archive <change> -y;
#   3. --archived-only: the produced archive must itself be a valid cycle.
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"

if [ "$#" -ne 1 ]; then
  echo "usage: sh scripts/archive-change.sh <change>" >&2
  exit 2
fi
change="$1"

openspec_bin="${OPENSPEC:-}"
if [ -z "$openspec_bin" ]; then
  if command -v openspec >/dev/null 2>&1; then
    openspec_bin="openspec"
  elif [ -x node_modules/.bin/openspec ]; then
    openspec_bin="$repo/node_modules/.bin/openspec"
  fi
fi
if [ -z "$openspec_bin" ]; then
  echo "error: openspec CLI not found; archiving requires it." >&2
  echo "       install it globally or add it as a devDependency." >&2
  exit 1
fi

python3 scripts/verify-feedback.py --change "$change" --gate archive

"$openspec_bin" archive "$change" -y

python3 scripts/verify-feedback.py --archived-only

echo "archived: $change"
