# Feedback ledger: adopt-example-gate-practices

Единый реестр цикла, сквозной для итераций. Обновляется каждым шагом. Строки
не удаляются: меняется только статус. ID сквозные в пределах изменения.

Если в секции намеренно нет пунктов, оставьте одну явную строку «нет» с
заглушкой в описательной колонке (например, `Задача` = `Нет`); служебные
колонки (`Iteration`, `Статус`) на распознавание такой строки не влияют.

## Задачи

| ID | Iteration | Задача | Владелец | Статус | Шаг | Критерий готовности | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T-001 | 1 | Свежесть артефактов: поле `updated`, сравнение verify с frame/plan/build, strict/draft, пропуск архива | developer | done | frame | AC-1…AC-4 покрыты юнит-тестами; ошибки называют новее-артефакт | тесты AC-1…AC-4; 80 tests OK | 04fc263 |
| T-002 | 1 | Стадии проверки: чтение `x-verify-stages`/`verify_stages` из `.openspec.yaml`, секция «Стадии проверки», вердикты и обоснованные skip | developer | done | frame | AC-5…AC-7 покрыты юнит-тестами | тесты AC-5…AC-7: missing/duplicate/fail/skip/pass/extra | 04fc263 |
| T-003 | 1 | Шаблоны: `updated` в 00…40, секция «Стадии проверки» в 30-verify с комментарием об opt-in | developer | done | frame | шаблоны копируются и проходят smoke-гейты | `make smoke`: frame/apply/--all OK, 6 ожидаемых warning | 71e920e |
| T-004 | 1 | Документация: SKILL, AGENTS, README, `openspec/config.yaml`, `docs/feedback-metrics.md` | developer | done | frame | AC-8: новые поля и секция описаны, гейт-таблица обновлена | SKILL (16–17, Verify, Форматы), AGENTS, README, config, metrics | 4419990 |
| T-005 | 1 | Эталонный цикл `examples/feedback` демонстрирует freshness и стадии | developer | done | frame | AC-9: `--path examples/feedback --final` зелёный | `--final`: OK (0 warning(s)) | 3c73c53 |
| T-006 | 1 | Релизная косметика: CHANGELOG (Unreleased), VERSION | developer | done | frame | версия и запись changelog соответствуют изменению | VERSION 0.4.0; CHANGELOG `[0.4.0] - 2026-11-29` | 72ab19c |
| T-007 | 1 | Финальный прогон `make check` и `--all --include-archive` | developer | done | frame | AC-10, AC-11: все проверки зелёные | `make check` exit=0; 80 tests; openspec 4 passed; smoke OK; `--all --include-archive` OK | 72ab19c |

## Решения

| ID | Iteration | Решение | Обоснование | Альтернативы | Статус | Шаг | Дата | Commit/ADR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-001 | 1 | Берём из примера только freshness и стадии; гранулярные skip-виды и restore-механизм — non-goals | freshness закрывает реальный разрыв «зелёный verify на старом коде», стадии окупаются как opt-in; остальное не имеет потребителя в шаблоне | перенести весь набор сразу (ритуал без пользы); не переносить ничего (разрыв остаётся) | accepted | frame | 2026-11-29 |  |
| D-002 | 1 | `updated` — необязательное поле ISO 8601; правило действует только для активных изменений; strict — ошибка, draft — warning | не ломает старые циклы и архив, остаётся машинно проверяемым без git-состояния | обязательное поле у всех (ломает архив); сверка с git HEAD (зависимость от репозитория) | accepted | frame | 2026-11-29 |  |
| D-003 | 1 | Стадии объявляются в `.openspec.yaml` изменения; фиксированные id `spec`, `code`, `security`, `qa`; вердикты `pass`/`skip`/`fail`; skip требует обоснования | opt-in на изменение, а не на проект; обоснованный skip лучше фиктивного pass | обязательные стадии всем (лишняя церемония); свободные id стадий (нет машинной сверки) | accepted | frame | 2026-11-29 |  |
| D-004 | 1 | Не вводим отдельные роли-чартеры для стадий; роль стадии — метка, исполняет её `tester` или его субагенты | шаблон держит три роли; размножение чартеров увеличивает поверхность без гейта | добавить четыре чартера (дублирование tester.md) | accepted | frame | 2026-11-29 |  |
| D-005 | 1 | Валидатор не требует `updated` и секцию стадий для архивных изменений и `examples/` вне change-контекста | это исторические данные; иначе обновление шаблона делает CI красным на прошлом | миграция архива (переписывание истории) | accepted | frame | 2026-11-29 |  |
| D-006 | 1 | Канонический ключ — `x-verify-stages`; алиас `verify_stages` поддерживается, но документируется как вызывающий предупреждение коробки | `openspec validate` предупреждает о неизвестном ключе и советует `x-`-префикс; R-002 закрыт без отказа от per-change настройки | перенести настройку в `openspec/config.yaml` (теряется opt-in на изменение); только `verify_stages` (предупреждение в каждом проекте) | accepted | plan | 2026-11-29 |  |

## Риски

| ID | Iteration | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус | Шаг |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-001 | 1 | Ужесточение сломает существующие активные циклы и архив | medium | high | поля необязательны, архив пропускается, прогон `--all --include-archive` | developer | mitigated | frame |
| R-002 | 1 | Коробочный `openspec validate` отвергнет `verify_stages` в `.openspec.yaml` | low | high | проверить в Plan/Build; при отказе перенести настройку в `openspec/config.yaml` | developer | closed | frame |
| R-003 | 1 | `updated` забывают обновлять, метка врёт | medium | medium | warning при отсутствии, раздел «Как фиксировать» в SKILL, проверка в гейте | developer | mitigated | frame |
| R-004 | 1 | Стадии превратятся в формальный `skip` | low | medium | требование содержательного обоснования, предупреждение о стадии вне списка | developer | mitigated | frame |
| R-005 | 1 | Алиас `verify_stages` без `x-` снова вызовет предупреждение `openspec validate` | low | low | канонический ключ в документации и шаблоне — `x-verify-stages`; алиас явно назван legacy | developer | closed | plan |

## Журнал шагов

| Iteration | Шаг | Артефакт | Роль | Статус | Дата | Комментарий |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | frame | `iter-01/00-frame.md` | product-owner | complete | 2026-11-29 | Гейт frame пройден |
| 1 | plan | `iter-01/10-plan.md` | developer | complete | 2026-11-29 | Дизайн A–D, 7 задач |
| 1 | build | `iter-01/20-build.md` | developer | complete | 2026-11-29 | 5 коммитов, 80 тестов, make check |
| 1 | verify | `iter-01/30-verify.md` | tester | pending |  |  |
| 1 | learn | `iter-01/40-learn.md` | product-owner | pending |  |  |
