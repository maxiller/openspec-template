#!/bin/sh
# Live gate smoke test (GAP-1/GAP-4): a freshly scaffolded change with copied
# step templates must walk the gates without a placeholder deadlock, and the
# apply gate must not be greener than the frame gate.
#
# Simulates the worst case — ALL step templates copied at once, only frame and
# ledger filled — then runs the same commands an agent would: --gate frame,
# --gate apply, --all (the pre-commit mode). Runs against a temporary copy of
# the repository, so the working tree is never dirtied.
set -eu

repo="$(cd "$(dirname "$0")/.." && pwd)"
# SMOKE_TMP: override the scratch directory (e.g. in sandboxed environments
# where mktemp is unavailable); the caller then owns its cleanup.
if [ -n "${SMOKE_TMP:-}" ]; then
  tmp="${SMOKE_TMP%/}"
  trap - EXIT
else
  tmp="$(mktemp -d)"
  trap 'rm -rf "$tmp"' EXIT
fi
work="$tmp/smoke"
mkdir -p "$work/scripts" "$work/openspec/changes" \
  "$work/.agents/skills/feedback-loop/templates"
cp "$repo/scripts/verify-feedback.py" "$work/scripts/"
cp "$repo/.agents/skills/feedback-loop/templates/"*.md \
  "$work/.agents/skills/feedback-loop/templates/"
cd "$work"

change="smoke-gates"
mkdir -p "openspec/changes/$change/feedback/iter-01"
cp .agents/skills/feedback-loop/templates/ledger.md \
  "openspec/changes/$change/feedback/ledger.md"
for step in 00-frame 10-plan 20-build 30-verify 40-learn; do
  cp ".agents/skills/feedback-loop/templates/$step.md" \
    "openspec/changes/$change/feedback/iter-01/$step.md"
done
printf 'schema: spec-driven\ncreated: %s\nskip_specs: true\n' "$(date +%F)" \
  > "openspec/changes/$change/.openspec.yaml"
printf '%s\n' \
  '## 1. Implementation' \
  '' \
  "- [ ] T-001: Форма профиля" \
  > "openspec/changes/$change/tasks.md"
printf '%s\n' \
  '# Proposal' \
  '' \
  'Проблема: пользователи не могут завести профиль.' \
  'Изменение: добавляем форму профиля.' \
  > "openspec/changes/$change/proposal.md"

# Fill frame and ledger minimally but strictly: one real row per table, the
# rest left as copied templates (draft tolerance must absorb them).
python3 - "$(pwd)/openspec/changes/$change" <<'PYEOF'
import sys
from pathlib import Path

change_dir = Path(sys.argv[1])
iter_dir = change_dir / "feedback" / "iter-01"

frame = (iter_dir / "00-frame.md").read_text(encoding="utf-8")
frame = frame.replace("iteration: <NN>", "iteration: 1")
frame = frame.replace("change: <change>", "change: smoke-gates")
frame = frame.replace("author: <name>", "author: PO")
frame = frame.replace("status: draft", "status: complete")
frame = frame.replace("- [ ] ", "- [x] ")
frame = frame.replace(
    "| T-001 |  |  | open |  |",
    "| T-001 | Сформулировать проблему | PO | done | проблема описана |",
)
frame = frame.replace(
    "| D-001 |  |  |  | proposed |",
    "| D-001 | Ограничить scope | мотивация | альтернатива | accepted |",
)
frame = frame.replace(
    "| R-001 |  |  |  |  |  | open |",
    "| R-001 | Размытие scope | низкая | среднее | чек-лист | PO | mitigated |",
)
(iter_dir / "00-frame.md").write_text(frame, encoding="utf-8")

ledger = (change_dir / "feedback" / "ledger.md").read_text(encoding="utf-8")
ledger = ledger.replace(
    "| T-001 | 1 |  |  | open |  |  |  |  |",
    "| T-001 | 1 | Сформулировать проблему | PO | done | frame |"
    " проблема описана |  |  |",
)
ledger = ledger.replace(
    "| D-001 | 1 |  |  |  | proposed |  |  |  |",
    "| D-001 | 1 | Ограничить scope | мотивация | альтернатива | accepted"
    " | frame | 2026-11-27 |  |",
)
ledger = ledger.replace(
    "| R-001 | 1 |  |  |  |  |  | open |  |",
    "| R-001 | 1 | Размытие scope | низкая | среднее | чек-лист | PO"
    " | mitigated | frame |",
)
(change_dir / "feedback" / "ledger.md").write_text(ledger, encoding="utf-8")
PYEOF

echo "== gate frame =="
python3 scripts/verify-feedback.py --change "$change" --gate frame
echo "== gate apply =="
python3 scripts/verify-feedback.py --change "$change" --gate apply
echo "== all (pre-commit mode) =="
python3 scripts/verify-feedback.py --all
echo "OK: fresh-change gate smoke passed"
