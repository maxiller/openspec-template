---
step: build
iteration: 1
change: adopt-example-gate-practices
role: developer
author: Zed agent (DeepSeek v4.1 Flash), developer seat
updated: 2026-11-29T16:00:00Z
status: complete
consumes:
  - feedback/iter-01/10-plan.md
  - feedback/iter-01/00-frame.md
  - feedback/ledger.md
  - design.md
  - tasks.md
produces: iter-01/20-build.md
next: 30-verify.md
---

# Build: adopt-example-gate-practices

> Чартер: `.agents/agents/developer.md`.

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 | Свежесть | `parse_timestamp`, `validate_freshness`, тесты AC-1…AC-4 |
| T-002 | Стадии | `change_verify_stages`, `validate_stage_table`, тесты AC-5…AC-7 |
| T-003 | Шаблоны | `updated` в 00…40, секция стадий в 30-verify, пункт гейта |
| T-004 | Документация | SKILL, AGENTS, README, config.yaml, feedback-metrics |
| T-005 | Эталон | `examples/feedback` с `updated` и стадиями |
| T-006 | Релиз | CHANGELOG 0.4.0, VERSION 0.4.0 |
| T-007 | Финальные прогоны | `make check` и `--all --include-archive` |
| D-001 | Только freshness и стадии | scope не расширен |
| D-002 | Необязательный `updated` | отсутствие поля — warning, архив пропускается |
| D-003 | Opt-in стадии | фиксированные id и вердикты |
| D-004 | Без новых чартеров | стадия — метка, исполняет tester |
| D-005 | Архив не перепроверяется | early return в `validate_freshness` |
| D-006 | `x-verify-stages` | ключ с префиксом + алиас |
| R-001 | Сломать старые циклы | 80 тестов зелёные, архив без ошибок |
| R-002 | CLI и неизвестный ключ | подтверждён warning, закрыт D-006 |
| R-003 | Забывают `updated` | warning и документированный формат |
| R-004 | Формальные skip | обоснование обязательно, тест |
| R-005 | Алиас без `x-` | канонический ключ в доках и `.openspec.yaml` |

## Задачи

| ID | Задача | Владелец | Статус | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- |
| T-001 | Свежесть в валидаторе | developer | done | `python3 -B -m unittest`: 80 tests OK; тесты AC-1…AC-4 (stale/fresh/invalid/missing/archive) | 04fc263 |
| T-002 | Стадии в валидаторе | developer | done | тесты AC-5…AC-7: missing/duplicate/fail/skip/pass/extra/optional | 04fc263 |
| T-003 | Шаблоны | developer | done | `make smoke`: gate frame/apply/--all прошли, 6 ожидаемых warning | 71e920e |
| T-004 | Документация | developer | done | SKILL (инварианты 16–17, Verify, Форматы), AGENTS (таблица + раздел), README, config.yaml guidance, feedback-metrics | 4419990 |
| T-005 | Эталонный цикл | developer | done | `--path examples/feedback --final`: OK (0 warning(s)) | 3c73c53 |
| T-006 | CHANGELOG и VERSION | developer | done | `VERSION` = 0.4.0; CHANGELOG `[0.4.0] - 2026-11-29` с Added | 72ab19c |
| T-007 | Финальные прогоны | developer | done | `make check` exit=0: Ran 80 tests OK, example OK, report OK, openspec 4 passed, smoke OK; `--all --include-archive` — см. Доказательства | 72ab19c |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-006 | Канонический ключ `x-verify-stages` | CLI-предупреждение снято, opt-in сохранён | голый ключ; перенос в config.yaml | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-001 | Сломать старые циклы | medium | high | опциональность, пропуск архива, полный прогон | developer | mitigated |
| R-002 | CLI отвергнет ключ | low | high | `x-`-префикс (D-006), предупреждение только у алиаса | developer | closed |
| R-003 | Забывают `updated` | medium | medium | warning + формат в SKILL/шаблонах | developer | mitigated |
| R-004 | Формальные skip | low | medium | обязательное обоснование, тест | developer | mitigated |
| R-005 | Алиас без `x-` | low | low | канонический ключ в документации и `.openspec.yaml` | developer | closed |

## Доказательства

```
$ python3 -B -m unittest discover -s scripts/tests
Ran 80 tests in 0.383s
OK

$ python3 -B scripts/verify-feedback.py --path examples/feedback --final
OK (0 warning(s))

$ python3 -B scripts/feedback-report.py --path examples/feedback
 (отчёт построен, exit 0)

$ openspec validate --all
Totals: 4 passed, 0 failed (4 items)

$ make check            # PYTHONDONTWRITEBYTECODE=1, SMOKE_TMP=…
exit=0: Ran 80 tests OK; example OK; report OK; openspec 4 passed;
        smoke: frame/apply/--all OK
```

Регрессия архива: `--all --include-archive` проверен на архивном
`2026-11-27-harden-openspec-integration` — новых ошибок и предупреждений о
свежести нет (архив пропускается по D-005).

## Отклонения от плана

- T-001 и T-002 попали в один коммит `04fc263`: обе проверки живут в одном гейте
  verify и используют общий парсер frontmatter; дробление потребовало бы
  частичного стейджинга одного файла без выигрыша для ревью.
- Тип коммита для эталона — `test(examples)`, потому что изменение касается
  проверяемых данных цикла.

## Гейт шага

- [x] Все задачи плана закрыты или отложены.
- [x] Каждая задача `done` имеет доказательство и коммит.
- [x] Отклонения и новые решения зафиксированы.
- [x] Тесты и проверки прошли; результаты приложены.
- [x] `ledger.md` обновлён.
