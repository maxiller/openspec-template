#!/usr/bin/env bash
# Initialize a project from this template.
#
# Thin wrapper around scripts/init_project.py, which is the cross-platform
# implementation (no mktemp/awk). It runs `openspec init`, removes the
# template-only ignore block so openspec/specs/ and openspec/changes/ are
# versioned, and fails if the post-condition cannot be guaranteed.
#
# Usage:
#   ./scripts/init-project.sh [openspec init options]
#   ./scripts/init-project.sh --keep-ignored [openspec init options]
#   ./scripts/init-project.sh --skills-scope project --scope project --tools github-copilot
#   ./scripts/init-project.sh --no-hooks   # do not install the feedback-loop pre-commit hook
#
# On Windows call the Python entry point directly:
#   python scripts/init_project.py

set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

python_bin="${PYTHON:-python3}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
  python_bin="python"
fi
if ! command -v "$python_bin" >/dev/null 2>&1; then
  echo "error: python3 is required (set PYTHON to override)" >&2
  exit 1
fi

exec "$python_bin" "$here/init_project.py" "$@"
