---
step: verify
iteration: 1
change: adopt-example-gate-practices
role: tester
verifier: Zed subagent tester (fresh context)
independent: true
status: complete
updated: 2026-11-29T17:08:56Z
consumes:
  - feedback/iter-01/20-build.md
  - feedback/iter-01/10-plan.md
  - feedback/iter-01/00-frame.md
  - feedback/ledger.md
  - specs/gate-freshness/spec.md
  - specs/verify-stages/spec.md
produces: iter-01/30-verify.md
next: 40-learn.md
---

# Verify: adopt-example-gate-practices

> Чартер: `.agents/agents/tester.md`.

## Независимость проверки

- [x] Верификатор не участвовал в Build этого изменения.
- Верификатор: Zed subagent tester (fresh context)
- Автор Build: Zed agent (DeepSeek v4.1 Flash), developer seat
- Как обеспечена независимость: отдельный субагент-тестировщик с чистым контекстом, без истории Build.

## Стадии проверки

Изменение объявляет `x-verify-stages: spec, code, security, qa` в
`.openspec.yaml`, поэтому секция обязательна: ровно четыре строки, вердикты
`pass`, у каждой содержательное доказательство.

| Стадия | Роль | Вердикт | Доказательство |
| --- | --- | --- | --- |
| spec | tester | pass | AC-1…AC-11 сходятся со сценариями gate-freshness и verify-stages; ручные прогоны на sandbox дали ожидаемые ошибки/warning |
| code | tester | pass | `python3 -B -m unittest discover -s scripts/tests`: Ran 80 tests, OK; `validate_freshness`, `validate_stage_table`, `change_verify_stages` прочитаны и совпадают с дизайном A/B |
| security | tester | pass | изменения только в локальном валидаторе/шаблонах/доках: нет сетевых вызовов, секретов, ввода из недоверенных источников; `grep` по diff не выявил новых зависимостей |
| qa | tester | pass | `make check` exit=0 (тесты, эталон, отчёт, openspec 4 passed, smoke) и `--path examples/feedback --final` → OK (0 warning(s)) |

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 | Свежесть артефактов | Проверено независимо: stale build даёт ошибку на `--gate verify`/`--gate archive`; тесты `test_stale_verify_is_rejected` и др. зелёные |
| T-002 | Стадии проверки | Проверено: missing/duplicate/fail/skip/pass/extra ведут себя как в спеке; тесты зелёные |
| T-003 | Шаблоны | `grep` подтвердил `updated:` в 00…40 и секцию «Стадии проверки» в шаблоне 30-verify |
| T-004 | Документация | Наличие `x-verify-stages`/свежести в SKILL, AGENTS, README, config.yaml, feedback-metrics проверено `grep` |
| T-005 | Эталонный цикл | `--path examples/feedback --final` → OK (0 warning(s)) |
| T-006 | Релизная косметика | `VERSION` = 0.4.0, CHANGELOG содержит `[0.4.0] - 2026-11-29` |
| T-007 | Финальные прогоны | Повторены независимо: `make check` exit=0, `--all --include-archive` без новых ошибок |
| D-001 | Только freshness и стадии | Scope не расширен: в diff нет гранулярных skip-видов и restore |
| D-002 | `updated` необязателен, архив пропускается | Проверено: нет `updated` у активного verify — warning, у архивного — тишина |
| D-003 | Opt-in стадии, фикс. id, вердикты | Проверено: без объявления секция не требуется; неизвестная объявленная стадия — ошибка |
| D-004 | Без новых чартеров | В `.agents/agents/` новых файлов ролей нет |
| D-005 | Архив вне новых правил | `--all --include-archive`: архивный цикл даёт 0 warning о свежести/стадиях |
| D-006 | Канонический `x-verify-stages` | `.openspec.yaml` изменения использует `x-verify-stages`; `openspec validate --all` — 4 passed, 0 failed |
| R-001 | Сломать старые циклы | Проверено прогоном архива и активного цикла без новых ошибок |
| R-002 | CLI отвергнет ключ | `openspec validate --all` зелёный, предупреждений о ключе нет |
| R-003 | Забывают `updated` | Отсутствие метки даёт warning с указанием перезапустить verify; формат описан в SKILL |
| R-004 | Формальные skip | `skip` без содержательной причины — ошибка (проверено вручную и тестом) |
| R-005 | Алиас без `x-` | Канонический ключ в `.openspec.yaml`, README и шаблоне — `x-verify-stages` |

## Трассировка критериев

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | build обновлён после verify | Ручной sandbox: `20-build.md.updated` = 2026-11-26T15:00Z, verify = 2026-11-25T16:00Z; прогон `--gate verify` и `--gate archive` | pass | `error: verify устарел: 20-build.md обновлён позже … — перезапустите verify` на обоих гейтах; тест `test_stale_verify_is_rejected` |
| AC-2 | мусор в updated | `updated: вчера` в 30-verify sandbox, прогон `--gate verify` | pass | `error: updated «вчера» не является ISO 8601 датой/временем`; тест `test_invalid_updated_is_rejected` |
| AC-3 | активный цикл без updated | Удалён `updated` у завершённого verify, прогон `--gate verify` | pass | `warning: у завершённого verify нет updated …`, гейт `OK`; тест `test_missing_updated_is_warning` |
| AC-4 | архивный цикл без updated | Архивный цикл без `updated` в `simtmp/verifyarc`, `--all --include-archive` | pass | `OK (0 warning(s))` — ни ошибок, ни предупреждений о свежести; тест `test_archived_change_is_not_checked_for_freshness` |
| AC-5 | пропущена объявленная стадия | Ручно: удалены строки `code`/`security`; отдельно продублирована `qa` | pass | `нет объявленной стадии «code»`/«security» и `дубликат стадии «qa»`; тесты `test_declared_stage_is_required`, `test_duplicate_stage_is_rejected` |
| AC-6 | стадия провалена | Ручной sandbox: `security=fail`; `qa=skip` с пустым доказательством; `spec=pass` без доказательства | pass | `fail — блокер`, `обоснуйте skip содержательной причиной`, `укажите доказательство стадии`; тесты `test_failed_stage_is_rejected`, `test_skip_requires_a_reason`, `test_pass_requires_evidence` |
| AC-7 | лишняя стадия | Проект без `x-verify-stages` и без секции; затем объявлены `spec,qa` при наличии `code,security` | pass | Без объявления — `OK`; лишние стадии — `warning: стадия «code» вне объявленного списка`, не ошибка; тесты `test_stage_section_without_declaration_is_accepted`, `test_extra_stage_is_warning_with_declaration` |
| AC-8 | активный цикл без updated | Процессный критерий (документация/шаблоны): `grep` по шаблонам 00…40, SKILL (инварианты 16–17, раздел Verify), AGENTS, README, `openspec/config.yaml`, `docs/feedback-metrics.md` | pass | `updated:` присутствует в 5 шаблонах; секция «Стадии проверки» в шаблоне 30-verify (L33); все пять доков упоминают `x-verify-stages`/свежесть |
| AC-9 | verify после последней правки | Процессный критерий (эталон): `--path examples/feedback --final` | pass | `OK (0 warning(s))`; эталон содержит `updated` по возрастанию и 4 `pass`-стадии |
| AC-10 | проект без стадий | Процессный критерий (полный прогон): `env SMOKE_TMP=… make check` | pass | `make_exit=0`: Ran 80 tests OK, example OK, openspec 4 passed, smoke `fresh-change gate smoke passed` |
| AC-11 | архивный цикл без updated | Процессный критерий (регрессия): `--all --include-archive` на реальном репозитории | pass | `OK (2 warning(s))`; предупреждения — про ещё не созданные 30-verify/40-learn активного изменения, архивных ошибок 0 |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-001 | Прогон `--all --include-archive` и активного цикла | Новых ошибок нет |
| R-002 | `openspec validate --all` | 4 passed, 0 failed, предупреждений о ключе нет |
| R-003 | Удаление `updated` у complete verify | Warning с действием «перезапустите verify» |
| R-004 | `skip` без причины в sandbox | Ошибка гейта |
| R-005 | `grep` канонического ключа в `.openspec.yaml`/доках | Используется `x-verify-stages`, алиас не активирован |

## Задачи

Дефектов не обнаружено: все AC подтверждены независимым прогоном.

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| — | нет | — | — | — | — |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-007 | release | Все AC-1…AC-11 подтверждены независимо; блокеров и дефектов нет; остаточный риск R-006 принят | no-release до дополнительной ручной проверки — отклонено, покрытие достаточное | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-006 | Свежесть сравнивается только по timestamp: ручная правка артефакта без обновления `updated` (или расхождение часов) останется незамеченной | low | medium | предупреждение при отсутствии метки, документированное правило «обновляй `updated` при каждой правке» в SKILL/AGENTS | developer | accepted |

## Доказательства

```
$ python3 -B -m unittest discover -s scripts/tests
Ran 80 tests in 0.414s
OK

$ python3 -B scripts/verify-feedback.py --path examples/feedback --final
OK (0 warning(s))

$ openspec validate --all
Totals: 4 passed, 0 failed (4 items)

$ python3 -B scripts/verify-feedback.py --all --include-archive
OK (2 warning(s))   # только про ещё не созданные 30-verify/40-learn активного изменения

$ env PYTHONDONTWRITEBYTECODE=1 SMOKE_TMP=…/simtmp/check make check
make_exit=0: Ran 80 tests OK; example OK; openspec 4 passed; fresh-change gate smoke passed
```

Ручные прогоны (sandbox в `simtmp/`, удалён после проверки; `--root` указывает на
временный корень):

```
# AC-1
20-build.md updated: 2026-11-26T15:00Z, verify: 2026-11-25T16:00Z
--gate verify  → error: verify устарел: 20-build.md обновлён позже … (1 error)
--gate archive → error: verify устарел: 20-build.md обновлён позже … (1 error, 16 warnings)

# AC-2
updated: вчера → error: updated «вчера» не является ISO 8601 датой/временем

# AC-3
без updated    → warning: у завершённого verify нет updated … / OK: verify gate passed

# AC-4
архив без updated, --all --include-archive → OK (0 warning(s))

# AC-5
без code/security → нет объявленной стадии «code», «security»
дубликат qa       → дубликат стадии «qa»

# AC-6
security=fail          → fail — блокер
qa=skip без причины    → обоснуйте skip содержательной причиной
spec=pass без evidence → укажите доказательство стадии

# AC-7
без объявления и секции → OK: verify gate passed
spec,qa + code,security → warning: стадия «code»/«security» вне объявленного списка
```

## Передача в Learn

- Достигнуты ли критерии приёмки: да, AC-1…AC-11 подтверждены независимыми
  прогонами и ручными sandbox-экспериментами.
- Что осталось непокрытым и почему: не покрыт сценарий inline-списка
  `x-verify-stages: [spec, qa]` (поддерживается только блочный список) — это не
  AC, но кандидат в backlog; проверка свежести сознательно не сверяется с git.
- Рекомендация по релизу: release (D-007). `make check` зелёный, регрессия
  архива чистая.
- Главные риски: R-006 (timestamp-only свежесть) — принят; R-003 смягчён
  предупреждением.

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [x] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] Если объявлен `x-verify-stages`, все стадии имеют вердикт; `skip` обоснован, `fail` отсутствует.
- [x] `ledger.md` обновлён.
