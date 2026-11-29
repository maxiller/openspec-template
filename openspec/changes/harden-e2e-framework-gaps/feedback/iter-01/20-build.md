---
step: build
iteration: 1
change: harden-e2e-framework-gaps
role: developer
author: Developer-Agent
status: complete
updated: 2026-11-29T21:02Z
consumes:
  - feedback/iter-01/10-plan.md
  - feedback/ledger.md
  - tasks.md
produces: iter-01/20-build.md
next: 30-verify.md
---

# Build: harden-e2e-framework-gaps

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-002, T-009, T-012, T-014 | неточные правила валидатора | коммит 7cece4d (F2, F9), 25b4577 (F14), afde6d7 (F12) |
| T-005, T-013 | гейты и store | коммиты 449735e (F5), b2101b2 (F13) |
| T-001, T-003, T-008, T-004 | инфраструктура | коммиты e03a6e2, 2a34a93, f4e0bec, cb53ac9 |
| T-006 | очистка в init | коммит 0766ccc |
| T-010, T-011 | документация процесса | коммит b5911cf |
| T-007, T-015 | CI и релиз | коммит de9c825 |
| R-002 | очистка может удалить пользовательское | флаг `--keep-template-artifacts`, отчёт по каждому пути, предупреждение в README, миграционная заметка в CHANGELOG |
| R-004 | 2.2.0 может вскрыть несовместимости | матрица проверена на 2.1.1 и 2.2.0; продуктовая совместимость 2.2.0 подтверждена вручную (init, update, new change, archive, make check) |
| D-007 | архивация только через хелпер | инструкции AGENTS/SKILL/README/CONTRIBUTING/config заменены; `--archived-only` в make и CI |

## Что сделано

Изменены три слоя: правила валидатора (`scripts/verify-feedback.py`), запуск и
инициализация (`Makefile`, `scripts/init_project.py`, два новых шелла-хелпера),
и инструкции/CI (`AGENTS.md`, `SKILL.md`, чартер PO, `config.yaml`, README,
CONTRIBUTING, workflow, `VERSION`/`CHANGELOG`). Ни одна проверка не ослаблена:
новые правила строже, а где правило было слишком грубым (F2, F9) — сужено до
намерения.

Порядок из плана выдержан: сначала артефакты Plan, затем правила валидатора, затем
инфраструктура, затем init, затем документация и CI. Каждый коммит оставлял
`--all` зелёным.

## Задачи

| ID | Задача | Владелец | Статус | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- |
| T-002 | F2: маркер отсутствия — целая ячейка | developer | done | `python3 -m unittest discover -s scripts/tests`: 94 tests OK, включая `test_description_starting_with_none_word_is_content` и `test_row_described_as_none_phrase_is_substantive` | 7cece4d |
| T-009 | F9: плейсхолдер только по образцу | developer | done | тот же прогон: `test_comparison_signs_are_substantive` («retry < 3 s» — содержание) | 7cece4d |
| T-012 | F12: два текста `consumes` | developer | done | `test_consumes_distinguishes_missing_step_artifact` проверяет оба сообщения и отсутствие старого текста | afde6d7 |
| T-014 | F14: строгая ссылка, честный hook, waiver без шума | developer | done | `test_commit_ref_rejects_hex_substring`, `test_waiver_ledger_template_rows_do_not_warn` | 25b4577 |
| T-005 | F5: обязательные design.md и tasks.md | developer | done | `test_plan_gate_requires_design`, `test_apply_gate_requires_tasks`, существующий финальный тест на незакрытый tasks | 449735e |
| T-013 | F13: отказ store-режиму | developer | done | `test_declared_store_is_reported`, `test_no_store_declaration_passes`; вручную: `--all` exit 1 с объяснением, `--path ... --final` зелёный | b2101b2 |
| T-001 | F1: guidance доходит до CLI | developer | done | `sh scripts/check-config-injection.sh` → «guidance reaches the CLI for apply and archive»; `openspec instructions apply --json` → `operationGuidance` 7, stderr пуст; намеренно раскавыченный конфиг даёт exit 1 с номером строки | e03a6e2 |
| T-003 | F3: `make openspec` не глотает ошибку | developer | done | в сгенерированном проекте с пустым изменением: `make openspec` → exit 2, `Totals: 0 passed, 1 failed` | 2a34a93 |
| T-008 | F8: резолв проектного CLI | developer | done | `test_find_openspec_prefers_local_dev_dependency`, `test_find_openspec_uses_npx_only_with_node_modules`; вручную: PATH без глобального CLI + `node_modules/.bin/openspec` → init прошёл; PATH без любого CLI → exit 1 с тремя вариантами, `ALLOW_MISSING_OPENSPEC=1` → пропуск с предупреждением | f4e0bec |
| T-004 | F4: архивация через гейт | developer | done | `sh scripts/archive-change.sh half` на незавершённом цикле → exit 1, каталог остался в `changes/`; на валидном waiver → архив + «archived: triv» и `--archived-only` зелёный | cb53ac9 |
| T-006 | F6: пустой `openspec/` в новом проекте | developer | done | свежий клон (33 файла) → `init-project.sh` → под `openspec/specs` и `openspec/changes` только `.gitkeep`; повторный запуск: «No template artifacts to remove»; `--keep-template-artifacts` сохраняет 33 файла; `test_template_artifacts_exclude_keep_files` | 0766ccc |
| T-010 | F10: Intake | developer | done | секция `## Intake` в SKILL.md (4 шага), строка Intake в таблице шагов AGENTS.md | b5911cf |
| T-011 | F11: заголовки proposal | developer | done | `rules.proposal` содержит требование `## Why`/`## What Changes`; `openspec instructions proposal --json` → rules 4, stderr пуст; чартер PO обновлён | b5911cf |
| T-015 | Версия и документация | developer | done | `VERSION` = 0.5.0, раздел 0.5.0 в CHANGELOG с 14 находками и тремя миграционными пунктами, README: диапазон CLI, store, `ALLOW_MISSING_OPENSPEC`, хелпер архивации, очистка init | de9c825 |
| T-007 | F7: матрица CLI в CI | developer | done | workflow: `matrix.openspec-version: ["2.1.1", "2.2.0"]` (блокирующая), джоб `validate-latest` с `continue-on-error: true`, шаги `--strict`, config-check, `--archived-only`, проверка чистоты `openspec/` после init | de9c825 |

## Отклонения от плана

| Пункт плана | Отклонение | Причина | Новый ID |
| --- | --- | --- | --- |
| `archive-check` = `--all --include-archive --final` | введён режим `--archived-only`, make и CI используют его | `--final` по всем активным изменениям делает `make check` красным на любом незавершённом цикле — то есть во время обычной разработки. Проверка архивов осталась строгой, активные изменения проверяет `verify` | — |
| шаг «Simulate init» в CI | добавлена проверка, что после init под `openspec/` нет файлов кроме `.gitkeep` | AC-6 должен быть машинно проверен, а не только вручную | — |
| archived cycle `2026-11-27-…` | строка «Нет новых задач: …» заменена на `| — | нет | — | — | — |` | новое правило F2 сделало её содержательной, а статус «—» — недопустимым; нормализация описана в CHANGELOG | 27fca0c |
| шаблон пропозала | из `proposal.md` убраны `<change>` и знаки сравнения в описании F9 | apply-гейт падал на собственном тексте (F9 в действии) — это и было воспроизведением дефекта | — |

## Решения

| ID | Решение | Обоснование | Альтернативы | Последствия | Статус |
| --- | --- | --- | --- | --- | --- |
| D-001 | артефакты шаблона удаляет init | dogfooding + чистый старт | вынести спеки; генерировать | повторный init живого проекта опасен, закрыто флагом и предупреждением | accepted |
| D-002 | матрица 2.1.1 + 2.2.0, advisory @latest | проверенное блокирует, будущее предупреждает | один пин; только @latest | джоб дороже, но ловит дрейф | accepted |
| D-003 | гейты требуют design.md и tasks.md | иначе мягче коробочного контракта | полагаться на validate | миграция в CHANGELOG | accepted |
| D-004 | store — явный отказ | честнее молчаливой проверки | поддержка store | ограничение в README | accepted |
| D-005 | инъекция проверяется по JSON + статический скан | статический скан поймал тот же дефект в новом правиле `rules.proposal` | только JSON; только ручной контроль | ещё одна точка в `make check` | accepted |
| D-006 | резолв CLI и падение без него | молчаливый пропуск опасен | мягкий пропуск | офлайн требует переменной | accepted |
| D-007 | единая точка архивации | гейт обязателен | дисциплина; хук | лишний шаг в инструкциях | accepted |
| D-008 | узкие правила распознавания | меньше ложных срабатываний | списки слов; без проверки | понадобилась нормализация одного архивного цикла | accepted |
| D-009 | intake и заголовки proposal в документации | воспроизводимый вход | только чартер; только AGENTS | норма в двух местах | accepted |
| D-010 | точность мелочей без нового аудита | не расширяет scope | реализовать аудит hook | — | accepted |
| D-011 | 0.5.0 minor | поведение валидатора меняется | patch; major | миграционная заметка | accepted |
| D-012 | полный цикл без waiver | trivial неприменим | waiver; частичный цикл | дороже, но честнее | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-001 | ужесточение ломает незавершённые циклы | средняя | среднее | миграционные пункты в CHANGELOG; нормализация архивного цикла в этом же изменении | developer | mitigated |
| R-002 | очистка в init удалит пользовательское | средняя | высокое | флаг, отчёт, предупреждение в README; перенос в `40-learn.md` | developer | open |
| R-003 | проверка инъекции хрупкая | средняя | среднее | опора на `operationGuidance`; статический скан без CLI; advisory job | developer | mitigated |
| R-004 | 2.2.0 вскроет несовместимости | средняя | среднее | продуктовая проверка 2.2.0 вручную прошла; остаточные расхождения — вход следующего цикла | developer | open |
| R-005 | падение без CLI в офлайне | низкая | среднее | `ALLOW_MISSING_OPENSPEC=1` в README и в тексте ошибки | developer | mitigated |
| R-006 | очистка и E2E разойдутся | низкая | среднее | `.gitkeep` сохраняются, проверка в CI | developer | mitigated |

## Доказательства

Все команды — из корня репозитория, Python 3.9.6, OpenSpec 2.1.1 (и 2.2.0 —
временная установка в отдельном префиксе).

- Коммиты: 7cece4d, 25b4577, 27fca0c, afde6d7, 449735e, b2101b2, e03a6e2,
  2a34a93, f4e0bec, cb53ac9, 0766ccc, b5911cf, de9c825.
- Unit-тесты: `python3 -m unittest discover -s scripts/tests -v` — `Ran 94 tests`, `OK`.
- Гейты этого изменения: `--gate frame`, `--gate plan`, `--gate apply` — OK.
- Валидатор по дереву: `python3 scripts/verify-feedback.py --all` — `OK (3 warning(s))`
  (предупреждения — ещё не созданные артефакты build/verify/learn).
- Архивы: `python3 scripts/verify-feedback.py --archived-only` — `OK (0 warning(s))`.
- Эталон: `--path examples/feedback --final` — `OK (0 warning(s))`.
- OpenSpec: `openspec validate --all --strict` — `Totals: 6 passed, 0 failed`.
- Инъекция: `sh scripts/check-config-injection.sh` — «guidance reaches the CLI for
  apply and archive»; `operationGuidance` = 7 (apply) и 4 (archive), stderr пуст.
- `make check` (репозиторий) — exit 0.
- E2E на свежем клоне: до init 33 файла под `openspec/`, после init — только
  `openspec/specs/.gitkeep` и `openspec/changes/archive/.gitkeep`;
  `make check` — exit 0.
- Негативы E2E: архив незавершённого цикла — exit 1, цикл на месте; `make openspec`
  с невалидным изменением — exit 2; `store:` в конфиге — exit 1 с объяснением.

## Второй проход Build: дефекты независимой проверки

Независимая проверка (30-verify.md) нашла шесть дефектов; четыре из них —
дефекты реализации этого изменения, два относятся к тексту требований.

| ID | Что было сломано | Что сделано | Доказательство |
| --- | --- | --- | --- |
| T-018 | шаблон плейсхолдера `<[^<>\n]{1,80}>` склеивал пару знаков сравнения, и `--gate build`/`--gate apply` отвергали честный текст | плейсхолдером считается только ячейка, целиком состоящая из одного токена в угловых скобках; вторая (перекрывавшая) копия регулярки удалена | `is_substantive("retry < 3 s, timeout > 5 s")` → True; `is_substantive("<change>")` → False; `test_comparison_signs_are_substantive` |
| T-019 | для `design.md`, `proposal.md`, `tasks.md` печаталось «не разрешается в этом изменении» вместо «ещё не создан» | ожидаемые артефакты изменения распознаются отдельно (`is_expected_artifact`) | `test_consumes_distinguishes_missing_step_artifact` |
| T-021 | повторный init в живом проекте удалял пользовательские спеки и изменения (R-002 без машинной защиты) | очистка выполняется только в свежем клоне шаблона (есть template-only блок) и пропускается на любом повторном запуске | свежий клон → init → под `openspec/` только `.gitkeep`; в том же клоне создать `openspec/specs/mine/spec.md` → повторный init → файл на месте, сообщение «Kept template artifacts: this is not a fresh clone…» |
| T-022 | ячейка, начинающаяся с «—», считалась маркером отсутствия («— см. T-002») | маркером считается только целая ячейка | `test_dash_leading_note_is_content` |
| T-023 | `check-config-injection.sh` считал записи по фиксированному отступу и падал на законном переотступе | подсчёт по структуре YAML (глубина вложенности) | переотступленный `config.yaml` → «guidance reaches the CLI»; незакавыченный элемент с `": "` → exit 1 с номером строки |
| T-020 | текст требований расходился с реализацией (число записей guidance, `--archived-only` вместо `--all --include-archive --final`, отсутствующий сценарий у AC-15, сценарий архивного цикла) | дельты спек и AC в frame приведены к фактическому поведению; добавлено требование «Релиз отражает изменение поведения» со сценарием для AC-15 | `openspec validate harden-e2e-framework-gaps` — valid; трассировка AC-15 ссылается на существующий сценарий |

Дополнительно: цель `check` в `Makefile` теперь зависит от `verify` — раньше
`make check` вообще не валидировал активные изменения, поэтому красный `--all`
не валил общий прогон (это же замечание независимой проверки).

Коммит второго прохода: ec56023. Прогоны после правок: `python3 -m unittest
discover -s scripts/tests` — `Ran 95 tests`, `OK`; `openspec validate --all
--strict` — `Totals: 6 passed, 0 failed`; `--archived-only` — OK; `--path
examples/feedback --final` — OK; `check-config-injection` — OK.

## Второй проход Build: дефекты независимой проверки

Независимая проверка (30-verify.md) нашла шесть дефектов; четыре из них —
дефекты реализации этого изменения, два относятся к тексту требований.

| ID | Что было сломано | Что сделано | Доказательство |
| --- | --- | --- | --- |
| T-018 | шаблон плейсхолдера `<[^<>\n]{1,80}>` склеивал пару знаков сравнения, и `--gate build`/`--gate apply` отвергали честный текст | плейсхолдером считается только ячейка, целиком состоящая из одного токена в угловых скобках; вторая (перекрывавшая) копия регулярки удалена | `is_substantive("retry < 3 s, timeout > 5 s")` → True; `is_substantive("<change>")` → False; `test_comparison_signs_are_substantive` |
| T-019 | для `design.md`, `proposal.md`, `tasks.md` печаталось «не разрешается в этом изменении» вместо «ещё не создан» | ожидаемые артефакты изменения распознаются отдельно (`is_expected_artifact`) | `test_consumes_distinguishes_missing_step_artifact` |
| T-021 | повторный init в живом проекте удалял пользовательские спеки и изменения (R-002 без машинной защиты) | очистка выполняется только в свежем клоне шаблона (есть template-only блок) и пропускается на любом повторном запуске | свежий клон → init → под `openspec/` только `.gitkeep`; в том же клоне создать `openspec/specs/mine/spec.md` → повторный init → файл на месте, сообщение «Kept template artifacts: this is not a fresh clone…» |
| T-022 | ячейка, начинающаяся с «—», считалась маркером отсутствия («— см. T-002») | маркером считается только целая ячейка | `test_dash_leading_note_is_content` |
| T-023 | `check-config-injection.sh` считал записи по фиксированному отступу и падал на законном переотступе | подсчёт по структуре YAML (глубина вложенности) | переотступленный `config.yaml` → «guidance reaches the CLI»; незакавыченный элемент с `": "` → exit 1 с номером строки |
| T-020 | текст требований расходился с реализацией (число записей guidance, `--archived-only` вместо `--all --include-archive --final`, отсутствующий сценарий у AC-15, сценарий архивного цикла) | дельты спек и AC в frame приведены к фактическому поведению; добавлено требование «Релиз отражает изменение поведения» со сценарием для AC-15 | `openspec validate harden-e2e-framework-gaps` — valid; трассировка AC-15 ссылается на существующий сценарий |

Дополнительно: цель `check` в `Makefile` теперь зависит от `verify` — раньше
`make check` вообще не валидировал активные изменения, поэтому красный `--all`
не валил общий прогон (это же замечание независимой проверки).

Коммит второго прохода: ec56023. Прогоны после правок: `python3 -m unittest
discover -s scripts/tests` — `Ran 95 tests`, `OK`; `openspec validate --all
--strict` — `Totals: 6 passed, 0 failed`; `--archived-only` — OK; `--path
examples/feedback --final` — OK; `check-config-injection` — OK.

## Третий проход Build: неблокирующие замечания

Второй проход независимой проверки подтвердил все AC и оставил три
неблокирующих замечания; они закрыты до тега.

| ID | Что было | Что сделано | Доказательство |
| --- | --- | --- | --- |
| T-024 | текст требования говорил «contains … 1–80 символов без переносов», а код требует, чтобы значение целиком было одним токеном до 120 символов | требование переписано под фактическое правило; в сценарий добавлено, что пара и более угловых скобок — содержание; закреплено тестом на границы 120/121 | `test_placeholder_token_boundaries`; `openspec validate harden-e2e-framework-gaps` — valid без предупреждения о длине |
| T-025 | README и CHANGELOG предупреждали о «повторной» инициализации, хотя после T-021 опасен только первый запуск | формулировки приведены к фактическому поведению: очистка однократная, повторный запуск безопасен | README «Внимание при первом запуске…»; CHANGELOG, раздел Migration |
| T-026 | пути с плейсхолдером (`feedback/iter-<NN>/00-frame.md`) перестали пропускаться молча после ужесточения правила, и smoke печатал 27 предупреждений | введён отдельный `PLACEHOLDER_TOKEN_RE` для путей: путь с незаполненным токеном не проверяется, как и раньше | `sh scripts/smoke-gates.sh` → `OK (5 warning(s))`, 3 упоминания `consumes` (как до изменения); `test_consumes_skips_template_placeholder_paths` |

Прогоны после правок: `python3 -m unittest discover -s scripts/tests` — `Ran 97
tests`, `OK`; `make check` — exit 0 (включая `verify`, `config-check`,
`archive-check`, smoke).

## Второй проход Build: дефекты независимой проверки

Независимая проверка (30-verify.md) нашла шесть дефектов; четыре из них —
дефекты реализации этого изменения, два относятся к тексту требований.

| ID | Что было сломано | Что сделано | Доказательство |
| --- | --- | --- | --- |
| T-018 | шаблон плейсхолдера `<[^<>\n]{1,80}>` склеивал пару знаков сравнения, и `--gate build`/`--gate apply` отвергали честный текст | плейсхолдером считается только ячейка, целиком состоящая из одного токена в угловых скобках; вторая (перекрывавшая) копия регулярки удалена | `is_substantive("retry < 3 s, timeout > 5 s")` → True; `is_substantive("<change>")` → False; `test_comparison_signs_are_substantive` |
| T-019 | для `design.md`, `proposal.md`, `tasks.md` печаталось «не разрешается в этом изменении» вместо «ещё не создан» | ожидаемые артефакты изменения распознаются отдельно (`is_expected_artifact`) | `test_consumes_distinguishes_missing_step_artifact` |
| T-021 | повторный init в живом проекте удалял пользовательские спеки и изменения (R-002 без машинной защиты) | очистка выполняется только в свежем клоне шаблона (есть template-only блок) и пропускается на любом повторном запуске | свежий клон → init → под `openspec/` только `.gitkeep`; в том же клоне создать `openspec/specs/mine/spec.md` → повторный init → файл на месте, сообщение «Kept template artifacts: this is not a fresh clone…» |
| T-022 | ячейка, начинающаяся с «—», считалась маркером отсутствия («— см. T-002») | маркером считается только целая ячейка | `test_dash_leading_note_is_content` |
| T-023 | `check-config-injection.sh` считал записи по фиксированному отступу и падал на законном переотступе | подсчёт по структуре YAML (глубина вложенности) | переотступленный `config.yaml` → «guidance reaches the CLI»; незакавыченный элемент с `": "` → exit 1 с номером строки |
| T-020 | текст требований расходился с реализацией (число записей guidance, `--archived-only` вместо `--all --include-archive --final`, отсутствующий сценарий у AC-15, сценарий архивного цикла) | дельты спек и AC в frame приведены к фактическому поведению; добавлено требование «Релиз отражает изменение поведения» со сценарием для AC-15 | `openspec validate harden-e2e-framework-gaps` — valid; трассировка AC-15 ссылается на существующий сценарий |

Дополнительно: цель `check` в `Makefile` теперь зависит от `verify` — раньше
`make check` вообще не валидировал активные изменения, поэтому красный `--all`
не валил общий прогон (это же замечание независимой проверки).

Коммит второго прохода: ec56023. Прогоны после правок: `python3 -m unittest
discover -s scripts/tests` — `Ran 95 tests`, `OK`; `openspec validate --all
--strict` — `Totals: 6 passed, 0 failed`; `--archived-only` — OK; `--path
examples/feedback --final` — OK; `check-config-injection` — OK.

## Третий проход Build: неблокирующие замечания

Второй проход независимой проверки подтвердил все AC и оставил три
неблокирующих замечания; они закрыты до тега.

| ID | Что было | Что сделано | Доказательство |
| --- | --- | --- | --- |
| T-024 | текст требования говорил «contains … 1–80 символов без переносов», а код требует, чтобы значение целиком было одним токеном до 120 символов | требование переписано под фактическое правило; в сценарий добавлено, что пара и более угловых скобок — содержание; закреплено тестом на границы 120/121 | `test_placeholder_token_boundaries`; `openspec validate harden-e2e-framework-gaps` — valid без предупреждения о длине |
| T-025 | README и CHANGELOG предупреждали о «повторной» инициализации, хотя после T-021 опасен только первый запуск | формулировки приведены к фактическому поведению: очистка однократная, повторный запуск безопасен | README «Внимание при первом запуске…»; CHANGELOG, раздел Migration |
| T-026 | пути с плейсхолдером (`feedback/iter-<NN>/00-frame.md`) перестали пропускаться молча после ужесточения правила, и smoke печатал 27 предупреждений | введён отдельный `PLACEHOLDER_TOKEN_RE` для путей: путь с незаполненным токеном не проверяется, как и раньше | `sh scripts/smoke-gates.sh` → `OK (5 warning(s))`, 3 упоминания `consumes` (как до изменения); `test_consumes_skips_template_placeholder_paths` |

Прогоны после правок: `python3 -m unittest discover -s scripts/tests` — `Ran 97
tests`, `OK`; `make check` — exit 0 (включая `verify`, `config-check`,
`archive-check`, smoke).

## Передача в Verify

- Что проверять в первую очередь: AC-2 и AC-9 (правила распознавания на границах),
  AC-4 (нельзя ли всё ещё обойти гейт архива), AC-6 (что именно удаляет init и
  что происходит на повторном запуске), AC-8 (поведение без CLI).
- Известные ограничения: Windows не прогонялся; advisory-джоб на `@latest`
  локально не исполнялся (только 2.1.1 и 2.2.0); store-режим намеренно не
  поддерживается.
- Как запустить: `make check`; `sh scripts/check-config-injection.sh`;
  `sh scripts/archive-change.sh <change>`; `python3 scripts/verify-feedback.py
  --archived-only`.
- Открытые задачи и риски: R-002 и R-004 — перенести в `40-learn.md`.

## Гейт шага

- [x] Все задачи плана закрыты или отложены с причиной.
- [x] Для каждой задачи есть доказательство и коммит.
- [x] Новые решения и риски занесены в `ledger.md`.
- [x] Quality gates разработчика пройдены.
- [x] Тестировщику хватает данных для воспроизведения.
