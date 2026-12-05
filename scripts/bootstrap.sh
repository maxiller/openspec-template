#!/bin/sh
# Verify a clone's machine state, and converge what a clone cannot carry.
#
#   sh scripts/bootstrap.sh             # verify, converge, report
#   sh scripts/bootstrap.sh --dry-run   # the same report, write nothing
#
# Thin wrapper around scripts/bootstrap.py, which holds the rows, the checks and the
# two writes. Run it once in a fresh clone on a new machine; see README.md
# "How to use" and "Compatibility and versions".
#
# On Windows call the Python entry point directly:
#   python scripts\bootstrap.py --dry-run
set -eu

here="$(cd "$(dirname "$0")" && pwd)"

python_bin="${PYTHON:-python3}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
  python_bin="python"
fi
if ! command -v "$python_bin" >/dev/null 2>&1; then
  echo "error: python3 is required (set PYTHON to override)" >&2
  exit 1
fi

exec "$python_bin" "$here/bootstrap.py" "$@"
