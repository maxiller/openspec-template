#!/bin/sh
# Publish the product to its own repository.
#
#   sh scripts/publish-product.sh --dry-run   # print the plan, publish nothing
#   sh scripts/publish-product.sh             # publish one commit + one tag
#
# Thin wrapper around scripts/publish_product.py, which is the cross-platform
# implementation (the flags, the guards and the atomic push are all parsed
# there). A project publishes a product only when `publish.yaml` exists at the
# repository root; without it this command reports single-repository mode.
#
# On Windows call the Python entry point directly:
#   python scripts\publish_product.py --dry-run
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

exec "$python_bin" "$here/publish_product.py" "$@"
