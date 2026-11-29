---
step: plan
iteration: 1
change: adopt-example-gate-practices
role: developer
author: Zed agent (DeepSeek v4.1 Flash), developer seat
updated: 2026-11-29T14:30:00Z
status: complete
consumes:
  - feedback/iter-01/00-frame.md
  - feedback/ledger.md
  - design.md
produces: iter-01/10-plan.md
next: 20-build.md
---

# Plan: adopt-example-gate-practices

> Чартер: `.agents/agents/developer.md`.

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 | Свежесть артефактов | Группа 1 tasks.md, дизайн A |
| T-002 | Стадии проверки | Группа 2 tasks.md, дизайн B |
| T-003 | Шаблоны | Группа 3 tasks.md |
| T-004 | Документация | Группа 4 tasks.md |
| T-005 | Эталонный цикл | Группа 5 tasks.md |
| T-006 | Релизная косметика | Группа 5 tasks.md |
| T-007 | Финальные прогоны | Группа 6 tasks.md |
| D-001 | Только freshness и стадии | Scope не расширялся |
| D-002 | `updated` необязателен, архив пропускается | Дизайн A1–A2 |
| D-003 | Opt-in стадии, фиксированные id, вердикты | Дизайн B1–B2 |
| D-004 | Без новых чартеров | Роль стадии — метка, исполняет tester |
| D-005 | Архив и examples вне правил | `validate_freshness` выходит при `change_dir is None` или архивности |
| R-001 | Сломать старые циклы | Отсутствие `updated` — warning; прогон `--include-archive` |
| R-002 | CLI отвергнет `verify_stages` | Подтверждено: warning; решено D-006 (`x-verify-stages`) |
| R-003 | Забывают обновлять `updated` | Комментарий в шаблонах + warning |
| R-004 | Формальные skip | Содержательное обоснование обязательно |

## Подход

Три точки изменения в `scripts/verify-feedback.py`:

1. `parse_timestamp` + `validate_freshness` — вызывается из `validate_feedback`
   на каждую итерацию; данные о статусах уже собраны.
2. `change_verify_stages` + `validate_stage_table` — конфигурация читается из
   `change_dir`, таблица проверяется внутри `validate_step` для verify.
3. Динамическое требование секции стадий: `validate_step` получает
   `stages: tuple[str, ...]`.

Документация и шаблоны — отдельными коммитами; эталон `examples/feedback`
обновляется так, чтобы `test_example_is_valid` оставался зелёным.

## Задачи

| ID | Задача | Владелец | Статус | Зависит от | Критерий готовности | Проверка |
| --- | --- | --- | --- | --- | --- | --- |
| T-001 | Свежесть в валидаторе | developer | open | — | AC-1…AC-4 тестами | `python3 -m unittest scripts.tests.test_verify_feedback` |
| T-002 | Стадии в валидаторе | developer | open | T-001 (общий рефакторинг) | AC-5…AC-7 тестами | то же |
| T-003 | Шаблоны | developer | open | T-002 | `make smoke` | `make smoke` |
| T-004 | Документация | developer | open | T-001, T-002 | AC-8 | ревью diff |
| T-005 | Эталонный цикл | developer | open | T-001, T-002 | AC-9 | `--path examples/feedback --final` |
| T-006 | CHANGELOG, VERSION | developer | open | T-004 | запись и версия | ревью diff |
| T-007 | Финальные прогоны | developer | open | T-001…T-006 | AC-10, AC-11 | `make check`, `--all --include-archive` |

## Решения

| ID | Решение | Обоснование | Альтернативы | Последствия | Статус |
| --- | --- | --- | --- | --- | --- |
| D-006 | Канонический ключ `x-verify-stages`, алиас `verify_stages` | CLI предупреждает о неизвестном ключе и советует `x-`; R-002 закрыт | перенос в `config.yaml`; только голый ключ | в `.openspec.yaml` изменения пишем `x-verify-stages`; алиас документируем как legacy | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-005 | Алиас без `x-` снова даст предупреждение CLI | low | low | канонический ключ в шаблонах и README | developer | open |

## План проверки

- Автотесты: юнит-тесты валидатора (freshness и stages), `test_example_is_valid`,
  `make smoke` (свежий change с шаблонами).
- Эталон: `--path examples/feedback --final`.
- Регрессия: `--all --include-archive` на существующем архиве (AC-11),
  `openspec validate --all` (R-002, D-006).
- Ручное: просмотр сообщений гейта — они должны называть артефакт и стадию.

## Передача в Build

- Порядок: T-001 → T-002 → T-003 → T-004 → T-005/T-006 → T-007.
- Не менять без решения: формат ledger, имена артефактов шагов, список
  вердиктов, набор фиксированных стадий.
- Блокеры: нет; риск R-002 снят решением D-006.

## Гейт шага

- [x] Каждая задача имеет DoD и проверку.
- [x] Каждое решение имеет обоснование и альтернативы.
- [x] Каждый риск имеет вероятность, влияние, смягчение и владельца.
- [x] План проверки покрывает критерии приёмки.
- [x] `ledger.md` обновлён, открытые пункты frame адресованы.
