# The shell entry points' one interpreter lookup and one CLI helper (design §6).
#
# Sourced by scripts/bootstrap.sh, scripts/publish-product.sh,
# scripts/init-project.sh, scripts/archive-change.sh and
# scripts/check-config-injection.sh. POSIX sh, so the `sh` wrappers and the
# `bash` wrapper read the same file.
#
# It sets `python_bin` for the caller's own `exec`, and defines
# `resolve_openspec` for the callers that need the OpenSpec CLI. What a missing
# CLI means stays each caller's own policy (design §7); a missing interpreter
# does not, because no wrapper can run at all without one.
#
# `$PYTHON` overrides the interpreter; otherwise `python3`, then `python`.

python_bin="${PYTHON:-python3}"
if ! command -v "$python_bin" >/dev/null 2>&1; then
  python_bin="python"
fi
if ! command -v "$python_bin" >/dev/null 2>&1; then
  echo "error: python3 is required (set PYTHON to override)" >&2
  exit 1
fi

# resolve_openspec <repo-root>
#
# Print the OpenSpec CLI for that repository -- the one on PATH, else the
# project's own devDependency -- on one line, through the shared rule in
# scripts/_internal.py. It runs from the repository root, which is where that
# rule looks for node_modules. It prints nothing and returns non-zero when
# there is no CLI, so the caller refuses or skips in its own words.
resolve_openspec() {
  (cd "$1" && "$python_bin" "$1/scripts/_internal.py" find-openspec)
}
