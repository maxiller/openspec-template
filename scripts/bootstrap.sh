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
# The interpreter lookup is scripts/lib/python.sh, shared with the sibling
# wrappers. When neither python3 nor $PYTHON is on PATH it prints
#   error: python3 is required (set PYTHON to override)
# and exits 1.
#
# On Windows call the Python entry point directly:
#   python scripts\bootstrap.py --dry-run
set -eu

here="$(cd "$(dirname "$0")" && pwd)"

. "$here/lib/python.sh"

exec "$python_bin" "$here/bootstrap.py" "$@"
