#!/usr/bin/env bash
# Initialize a project from this template.
#
# Runs `openspec init` and removes the template-only ignore block so that
# openspec/specs/ and openspec/changes/ are versioned in the new project.
#
# Usage:
#   ./scripts/init-project.sh [openspec init options]
#   ./scripts/init-project.sh --keep-ignored [openspec init options]
#
# --keep-ignored keeps specs/changes ignored, for projects whose specs live in
# a separate OpenSpec store.

set -euo pipefail

keep_ignored=false
init_args=()

for arg in "$@"; do
  if [[ "$arg" == "--keep-ignored" ]]; then
    keep_ignored=true
  else
    init_args+=("$arg")
  fi
done

if ! command -v openspec >/dev/null 2>&1; then
  echo "error: openspec CLI not found. Install it first: https://openspec.dev/docs/installation" >&2
  exit 1
fi

if [ ${#init_args[@]} -gt 0 ]; then
  openspec init "${init_args[@]}"
else
  openspec init
fi

if [ "$keep_ignored" = true ]; then
  echo "Kept specs/changes ignored (--keep-ignored)."
  exit 0
fi

if [ ! -f .gitignore ]; then
  echo "warning: .gitignore not found; specs/changes may need manual un-ignoring." >&2
  exit 0
fi

if ! grep -q '^# >>> openspec-template:template-only$' .gitignore; then
  echo "template-only ignore block not found; nothing to remove."
  exit 0
fi

tmp_file="$(mktemp)"
awk '
  /^# >>> openspec-template:template-only$/ { skip = 1; next }
  /^# <<< openspec-template:template-only$/ { skip = 0; next }
  !skip { print }
' .gitignore > "$tmp_file"
mv "$tmp_file" .gitignore

echo "Removed template-only ignore block: specs/ and changes/ are now versioned."
