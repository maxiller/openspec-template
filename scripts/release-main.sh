#!/bin/sh
# Publish a release to main as a single squashed commit.
#
#   sh scripts/release-main.sh                 # dry run when --dry-run, else publish
#   sh scripts/release-main.sh --dry-run       # print the plan, publish nothing
#   sh scripts/release-main.sh --via-pr        # publish a branch, merge it via a PR
#   sh scripts/release-main.sh --no-wait       # do not wait for CI
#
# `main` is the distribution branch: framework only, one commit per release,
# no development history. Doing that by hand is a five-step recipe that already
# went wrong once (a merge commit landed in main and had to be rewritten). This
# script is that recipe, with the preconditions checked and `make check` run on
# the exact tree that gets published.
#
# What it does:
#   1. checks preconditions (clean tree, VERSION == top CHANGELOG section, tag
#      free locally and on the remote, origin/main is an ancestor of the release
#      commit, current branch is not main);
#   2. builds one commit from the current branch on top of origin/main, dropping
#      openspec/changes/** and openspec/specs/** (their directories and
#      .gitkeep markers stay);
#   3. runs `make check` in a throwaway worktree of that commit;
#   4. publishes with --force-with-lease (main is a snapshot: each release
#      replaces it, so fast-forward is impossible by design) and tags it;
#   5. waits for the CI run of the published commit.
#
# The working tree and the current branch are never modified.
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"

REMOTE="${REMOTE:-origin}"
BRANCH="${BRANCH:-main}"
dry_run=0
via_pr=0
wait_ci=1

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) dry_run=1 ;;
    --via-pr) via_pr=1 ;;
    --no-wait) wait_ci=0 ;;
    -h|--help) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "error: unknown argument «$1»" >&2; exit 2 ;;
  esac
  shift
done

die() {
  echo "error: $*" >&2
  exit 1
}

say() {
  echo "release-main: $*"
}

have() {
  command -v "$1" >/dev/null 2>&1
}

# --- preconditions ---------------------------------------------------------

current_branch="$(git rev-parse --abbrev-ref HEAD)"
[ "$current_branch" = "$BRANCH" ] && \
  die "релиз идёт с ветки разработки, а текущая ветка — сама $BRANCH"

if [ -n "$(git status --porcelain)" ]; then
  git status --short >&2
  die "рабочее дерево грязное: закоммитьте или уберите изменения"
fi

[ -f VERSION ] || die "нет файла VERSION"
version="$(tr -d '[:space:]' < VERSION)"
case "$version" in
  [0-9]*.[0-9]*.[0-9]*) : ;;
  *) die "VERSION не похож на semver: «$version»" ;;
esac

[ -f CHANGELOG.md ] || die "нет CHANGELOG.md"
changelog_version="$(sed -n 's/^## \[\([0-9][0-9.]*\)\].*/\1/p' CHANGELOG.md | head -1)"
[ "$changelog_version" = "$version" ] || \
  die "VERSION ($version) не совпадает с верхней секцией CHANGELOG ($changelog_version)"

tag="v$version"
if git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then
  die "тег $tag уже существует локально"
fi

say "версия $version, тег $tag"

# The release commit is built from HEAD of the working branch; the branch must
# contain everything it should publish.
if ! git merge-base --is-ancestor HEAD "$current_branch"; then
  die "HEAD не принадлежит ветке $current_branch"
fi

excluded="openspec/changes openspec/specs"
keep=".gitkeep"

# --- build the release commit ---------------------------------------------

tmp="$(mktemp -d)"
cleanup() {
  if [ -n "${tree_worktree:-}" ] && [ -d "$tree_worktree" ]; then
    git worktree remove --force "$tree_worktree" >/dev/null 2>&1 || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT

GIT_INDEX_FILE="$tmp/index"
export GIT_INDEX_FILE
git read-tree HEAD
git rm --cached -r -q -- $excluded 2>/dev/null || true

# Keep the directory markers so the published tree still has openspec/specs and
# openspec/changes/archive; the frameworks and the CLI expect them. The list is
# read line by line: a quoted command substitution would collapse into one word
# and silently drop every marker.
git ls-tree -r --name-only HEAD | while IFS= read -r path; do
  case "$path" in
    *"/$keep")
      blob="$(git rev-parse "HEAD:$path")"
      GIT_INDEX_FILE="$tmp/index" git update-index --add --cacheinfo "100644,$blob,$path"
      ;;
  esac
done

tree="$(git write-tree)"
unset GIT_INDEX_FILE

if ! git rev-parse -q --verify "$REMOTE/$BRANCH" >/dev/null; then
  die "нет ссылки $REMOTE/$BRANCH: сделайте git fetch $REMOTE"
fi
base="$(git rev-parse "$REMOTE/$BRANCH")"
files="$(git ls-tree -r --name-only "$tree" | wc -l | tr -d ' ')"

# The commit message is the release summary: subject plus this version's
# CHANGELOG section.
message="$tmp/message"
changelog_blob="$(git rev-parse "$tree:CHANGELOG.md" 2>/dev/null || true)"
if [ -n "$changelog_blob" ]; then
  git cat-file blob "$changelog_blob" > "$tmp/CHANGELOG.md"
  python3 - "$tmp/CHANGELOG.md" "$version" > "$message" <<'PY'
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
version = sys.argv[2]
pattern = re.compile(
    r"^## \[" + re.escape(version) + r"\][^\n]*\n(.*?)(?=^## \[|\Z)",
    re.M | re.S,
)
match = pattern.search(text)
print(match.group(1).strip() if match else "")
PY
else
  : > "$message"
fi

subject="feat: openspec-template $version — feedback-loop framework over OpenSpec"
{
  printf '%s\n\n' "$subject"
  printf 'Squashed release snapshot: main carries the product, the development\n'
  printf 'history stays in the working repository.\n\n'
  cat "$message"
} > "$tmp/commit-message"

# One commit object serves both purposes: `make check` runs on it and it is
# what gets published, so the checked tree and the shipped tree cannot drift.
# No ref points to it until the push succeeds.
release_commit="$(git commit-tree "$tree" -p "$base" -F "$tmp/commit-message")"

rm -rf "$tmp/tree"
git worktree add --detach "$tmp/tree" "$release_commit" >/dev/null 2>&1 || \
  die "не удалось создать временный worktree"
tree_worktree="$tmp/tree"

say "родитель $base, файлов в релизе: $files, ветка $current_branch"

if [ "$dry_run" = "1" ]; then
  say "--dry-run: ничего не опубликовано"
  say "на публикации будет проверено, что тег $tag свободен и на $REMOTE"
  say "было бы: commit $release_commit → make check → push --force-with-lease $REMOTE $BRANCH → tag $tag" \
      "$( [ "$via_pr" = "1" ] && echo '(через PR)' || echo '(push)' )"
  exit 0
fi

# --- verify the exact tree that will be published --------------------------

# main holds squash snapshots, so it shares no ancestry with the development
# branch: the release commit is built on top of main and replaces the branch.
# --force-with-lease below still refuses if main moved after this fetch.

say "make check на дереве релиза"
if ! ( cd "$tmp/tree" && make check > "$tmp/check.log" 2>&1 ); then
  tail -40 "$tmp/check.log" >&2
  die "make check упал на дереве релиза"
fi
say "make check пройден"

if ! have gh; then
  [ "$via_pr" = "1" ] && die "--via-pr требует gh, но его нет в PATH"
  say "gh не найден: пуш и тег выполнятся через git, ожидание CI пропущено"
fi

# A tag that exists only on the remote is the worse case: the push of main
# would succeed and the tag push would then be rejected, leaving a half release.
if [ -n "$(git ls-remote --tags "$REMOTE" "refs/tags/$tag" 2>/dev/null || true)" ]; then
  die "тег $tag уже существует на $REMOTE"
fi

# --- publish --------------------------------------------------------------

if [ "$via_pr" = "1" ]; then
  have gh || die "--via-pr требует gh"
  branch="release/v$version"
  git push "$REMOTE" "$release_commit:refs/heads/$branch" || die "не удалось опубликовать ветку $branch"
  pr_url="$(gh pr create --base "$BRANCH" --head "$branch" \
    --title "$subject" --body-file "$message" 2>&1 | tail -1)" || \
    die "не удалось создать PR: $pr_url"
  say "PR: $pr_url"
  gh pr merge "$pr_url" --squash --delete-branch >/dev/null || \
    die "не удалось слить PR $pr_url"
  git fetch "$REMOTE" "$BRANCH" >/dev/null 2>&1 || true
  released="$(git rev-parse "$REMOTE/$BRANCH")"
  say "main = $released"
else
  git push --force-with-lease="$BRANCH:$base" "$REMOTE" \
    "$release_commit:refs/heads/$BRANCH" || die "пуш не выполнен"
  released="$(git rev-parse "$REMOTE/$BRANCH")"
  say "main = $released"
fi

# --- tag and CI ----------------------------------------------------------

# Tagging needs git, not gh: the tag is part of the release, not of the
# forge integration.
git tag -a "$tag" "$released" -m "$version" 2>/dev/null || \
  say "тег $tag уже существует локально"
git push "$REMOTE" "refs/tags/$tag" || die "не удалось опубликовать тег $tag"
say "тег $tag опубликован"

if [ "$wait_ci" = "1" ] && have gh; then
  run_id=""
  for _ in 1 2 3 4 5 6; do
    run_id="$(gh run list --commit "$released" --limit 1 --json databaseId \
      --jq '.[0].databaseId // empty' 2>/dev/null || true)"
    [ -n "$run_id" ] && break
    sleep 10
  done
  if [ -n "$run_id" ]; then
    say "ждём CI: run $run_id"
    gh run watch "$run_id" --exit-status >/dev/null 2>&1 || {
      gh run view "$run_id" --log-failed 2>&1 | tail -40 >&2
      die "CI на $released упал; релиз опубликован, но красный"
    }
    say "CI зелёный"
  else
    say "CI-ран для $released не нашёлся; проверите вручную"
  fi
fi

say "готово: $version → $BRANCH ($released), тег $tag"
