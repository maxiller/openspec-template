# Feedback ledger: harden-e2e-framework-gaps

Единый реестр цикла, сквозной для итераций. Обновляется каждым шагом. Строки
не удаляются: меняется только статус. ID сквозные в пределах изменения.

## Задачи

| ID | Iteration | Задача | Владелец | Статус | Шаг | Критерий готовности | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T-001 | 1 | F1: закавычить guidance в config.yaml и добавить scripts/check-config-injection.sh в make check и CI | developer | done | build | AC-1: скрипт видит 7 записей apply и 4 archive, stderr пуст | см. 20-build.md | e03a6e2 |
| T-002 | 1 | F2: маркер отсутствия — ячейка целиком нет/no/none, без префиксного срабатывания | developer | done | build | AC-2: unit-тесты на «Нет теста на пустое имя» и «No retry on timeout» | см. 20-build.md | 7cece4d |
| T-003 | 1 | F3: цель openspec в Makefile останавливается на ошибке и вызывает validate --strict | developer | done | build | AC-3: падение validate валит make check | см. 20-build.md | 2a34a93 |
| T-004 | 1 | F4: scripts/archive-change.sh и замена команды архивации во всех инструкциях | developer | done | build | AC-4: инструкции ссылаются только на хелпер; --all --include-archive --final в make check и CI | см. 20-build.md | cb53ac9 |
| T-005 | 1 | F5: гейты plan/apply/final требуют design.md и tasks.md | developer | done | build | AC-5: три проверки валятся на отсутствующем/незакрытом артефакте | см. 20-build.md | 449735e |
| T-006 | 1 | F6: очистка артефактов шаблона в init_project.py, флаг --keep-template-artifacts, отчёт, проверка в CI | developer | done | build | AC-6: после init под openspec/ только .gitkeep; повторный init идемпотентен | см. 20-build.md | 0766ccc |
| T-007 | 1 | F7: блокирующая матрица CI 2.1.1 и 2.2.0, advisory job на latest, диапазон в README | developer | done | build | AC-7: матрица и advisory job в workflow, диапазон в README | см. 20-build.md | de9c825 |
| T-008 | 1 | F8: резолв node_modules/.bin/openspec и npx --no-install в init и Makefile, падение без CLI с ALLOW_MISSING_OPENSPEC | developer | done | build | AC-8: проектная установка находится; без CLI make check падает | см. 20-build.md | f4e0bec |
| T-009 | 1 | F9: плейсхолдер шаблона только по шаблону <...> в is_substantive | developer | done | build | AC-9: `<` и `>` вне плейсхолдера не отбраковываются | см. 20-build.md | 7cece4d |
| T-010 | 1 | F10: секция Intake в SKILL.md и строка Intake в AGENTS.md | developer | done | build | AC-10: 4 шага intake и роль product-owner задокументированы | см. 20-build.md | b5911cf |
| T-011 | 1 | F11: правило rules.proposal о заголовках proposal и упоминание в чартере product-owner | developer | done | build | AC-11: правило и чартер называют «Why» и «What Changes» | см. 20-build.md | b5911cf |
| T-012 | 1 | F12: разные тексты для consumes «ещё не создан» и «не разрешается в архивном цикле» | developer | done | build | AC-12: оба сообщения воспроизводятся в тестах | см. 20-build.md | afde6d7 |
| T-013 | 1 | F13: явный отказ для --all, --final, --gate при store: в конфигурации и ограничение в README | developer | done | build | AC-13: команды падают с объяснением, --path работает | см. 20-build.md | b2101b2 |
| T-014 | 1 | F14: строгий is_commit_ref, честное сообщение SKIP_FEEDBACK_HOOK, waiver без placeholder-шума | developer | done | build | AC-14: три поведения покрыты тестами | см. 20-build.md | 25b4577 |
| T-015 | 1 | VERSION 0.5.0, запись в CHANGELOG, синхронизация документации | developer | done | build | AC-15: версия и запись согласованы, документация отражает новые правила | см. 20-build.md | de9c825 |
| T-016 | 1 | Оформить design.md и tasks.md по принятым решениям | developer | done | plan | гейт plan: design.md с альтернативами, tasks.md с DoD и ссылками на AC | design.md и tasks.md созданы, --gate plan пройден |  |
| T-017 | 1 | Независимая проверка AC-1…AC-15 в отдельном контексте | tester | done | verify | 30-verify.md с трассировкой AC → сценарий → проверка и независимостью | 30-verify.md: 13 AC pass, AC-9 и AC-12 fail (T-018, T-019), рекомендация no-release (D-013) |  |
| T-018 | 1 | F9: is_substantive отвергает содержательный текст с парой знаков сравнения (TEMPLATE_PLACEHOLDER_RE склеивает «< … >» через запятую) | developer | done | verify | AC-9: «retry < 3 s, timeout > 5 s» признаётся содержательным в доказательстве и в proposal | см. 20-build.md (второй проход) | ec56023 |
| T-019 | 1 | F12: сообщения consumes не реализуют сценарии спеки (для design.md печатается «не разрешается в этом изменении», сообщения для архивного цикла нет) | developer | done | verify | AC-12: design.md получает «ещё не создан», архивный цикл — свой текст либо сценарии переписаны под поведение | см. 20-build.md (второй проход) | ec56023 |
| T-020 | 1 | Выровнять текст спек и AC с реализацией: guidance для archive 4 → 5, `--all --include-archive --final` vs `--archived-only`, отсутствующий сценарий у AC-15 | product-owner | done | verify | дельты спек и frame не противоречат config.yaml и Makefile | см. 20-build.md (второй проход) | ec56023 |
| T-021 | 1 | F6: машинно отличать артефакты шаблона от пользовательских при повторном init (реализация R-002) | developer | done | verify | повторный init без флага не удаляет пользовательские спеки и изменения | см. 20-build.md (второй проход) | ec56023 |
| T-022 | 1 | F2: маркером считается только целая ячейка «—»/«–», а не любая ячейка, начинающаяся с них | developer | done | verify | is_placeholder(«— см. T-002») возвращает False | см. 20-build.md (второй проход) | ec56023 |
| T-023 | 1 | F1: check-config-injection считает объявленные записи по YAML, а не по префиксам отступа (реализация R-003) | developer | done | verify | легальный переотступ config.yaml не валит проверку | см. 20-build.md (второй проход) | ec56023 |

## Решения

| ID | Iteration | Решение | Обоснование | Альтернативы | Статус | Шаг | Дата | Commit/ADR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D-001 | 1 | F6, вариант C: артефакты фреймворка остаются в шаблоне, init нового проекта их удаляет (с флагом --keep-template-artifacts) | нужны dogfooding и CI на собственных спеках; чистый результат достигается при init, когда проект ещё пуст | A: вынести спеки вне openspec/; B: генерировать при первом изменении | accepted | frame | 2026-11-29 |  |
| D-002 | 1 | F7: блокирующая матрица CI 2.1.1 + 2.2.0, advisory job на @latest | проверенная совместимость должна ломать сборку, а будущая версия — только предупреждать | один пин 2.1.1; только @latest; матрица без advisory | accepted | frame | 2026-11-29 |  |
| D-003 | 1 | F5: гейты plan/apply/final требуют design.md и tasks.md | иначе фреймворк мягче коробочного контракта и изменение проходит без плана | полагаться на коробочный validate; рекомендация в документации вместо проверки | accepted | frame | 2026-11-29 |  |
| D-004 | 1 | F13: store-режим не поддерживается, команды падают с объяснением, --path работает | честнее, чем молча проверять не те пути; поддержка store требует пересмотра модели путей | полная поддержка store; тихое предупреждение | accepted | frame | 2026-11-29 |  |
| D-005 | 1 | F1: закавычить все элементы guidance и проверять инъекцию скриптом | дефект в данных конфигурации, а не в CLI; проверка ловит регресс | ручной контроль; свой YAML-парсер для проверки | accepted | frame | 2026-11-29 |  |
| D-006 | 1 | F8: резолв проектного CLI (node_modules/.bin, npx --no-install) и падение make check без CLI, opt-out ALLOW_MISSING_OPENSPEC=1 | молчаливый пропуск проверок опаснее падения; проектная установка — обычная практика | мягкий пропуск с предупреждением; требование глобальной установки | accepted | frame | 2026-11-29 |  |
| D-007 | 1 | F4: единая точка архивации scripts/archive-change.sh, прямая команда из инструкций убирается | гейт становится обязательным шагом, а не рекомендацией | оставить команду и надеяться на дисциплину; pre-commit-хук на архив | accepted | frame | 2026-11-29 |  |
| D-008 | 1 | F2 и F9: узкие правила распознавания (ячейка целиком, шаблон <...>) вместо эвристик по префиксу и по любому < или > | минимум ложных срабатываний при сохранении защиты от незаполненных шаблонов | список запрещённых слов; отказ от проверки плейсхолдеров | accepted | frame | 2026-11-29 |  |
| D-009 | 1 | F10 и F11: intake как документированная процедура в SKILL/AGENTS и обязательные заголовки proposal в rules.proposal и чартере | вход в изменение должен быть воспроизводим без подсказок человека | только чартер; только AGENTS | accepted | frame | 2026-11-29 |  |
| D-010 | 1 | F14: is_commit_ref принимает только SHA или ссылку на commit/PR; SKIP_FEEDBACK_HOOK без обещания записи в ledger; waiver без placeholder-шума | проверка должна либо проверять, либо молчать; ложные обещания хуже отсутствия | реализовать запись в ledger; оставить как есть | accepted | frame | 2026-11-29 |  |
| D-011 | 1 | Версия 0.5.0 (minor) и запись в CHANGELOG | изменение поведения валидатора и init — минимум minor по правилам README | patch 0.4.1; major 1.0.0 | accepted | frame | 2026-11-29 |  |
| D-012 | 1 | Полный цикл frame → plan → build → verify → learn, без waiver | изменение меняет поведение валидатора, init и CI; trivial-исключение неприменимо | waiver как trivial; частичный цикл | accepted | frame | 2026-11-29 |  |
| D-013 | 1 | Отложить релиз до исправления дефектов, затем перепроверить тем же верификатором (не принимать долг) | AC-9 не выполнен на сценарии собственной спеки изменения; AC-12 и числа AC-1/AC-4 расходятся с реализацией, поэтому приёмка формально не подтверждена | release с принятым долгом (аналог D-015 в архивном цикле); release после правки одной регулярки | accepted | verify | 2026-11-29 | ec56023 |

## Риски

| ID | Iteration | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус | Шаг |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R-001 | 1 | Ужесточение гейтов (F5) сломает текущие незавершённые циклы у пользователей шаблона | medium | medium | миграционная запись в CHANGELOG; прогон --all --include-archive в CI | developer | mitigated | frame |
| R-002 | 1 | F6: очистка openspec/ при повторном init живого проекта удалит пользовательские спеки и изменения | medium | high | --keep-template-artifacts, отчёт об очистке, явное предупреждение в README; Plan должен уточнить формулировку и место предупреждения | product-owner | open | frame |
| R-003 | 1 | Проверка инъекции guidance (F1) окажется хрупкой к формату вывода CLI | medium | medium | опираться на operationGuidance в --json; advisory job на @latest покажет дрейф формата | developer | mitigated | frame |
| R-004 | 1 | Поддержка 2.2.0 (F7) вскроет новые несовместимости и раздует scope изменения | medium | medium | сначала матрица, затем отдельный коммит на совместимость; остаток — вход следующего цикла | developer | open | frame |
| R-005 | 1 | Падение make check без CLI (F8) сломает окружения без сети и офлайн-разработку | low | medium | ALLOW_MISSING_OPENSPEC=1 документирован в README и сообщении об ошибке | developer | mitigated | frame |
| R-006 | 1 | Сценарий инициализации в CI и E2E-архивация разойдутся, если очистка уберёт нужные каталоги | low | medium | сохранять каталоги и .gitkeep; AC-6 и AC-4 проверяются в CI | developer | mitigated | frame |
| R-007 | 1 | Выпуск 0.5.0 с T-018/T-019 сохранит ложный отказ правила F9 и обещание несуществующих сообщений consumes | high | medium | не выпускать до исправления T-018 и выравнивания T-020 — исправлено в ec56023, требуется повторная проверка | developer | mitigated | verify |
| R-008 | 1 | check-config-injection ложно падает на легальном переотстроенном config.yaml и учит обходить проверку | low | low | T-023: считать записи YAML-парсером — сделано, подсчёт по структуре | developer | mitigated | verify |

## Журнал шагов

| Iteration | Шаг | Артефакт | Роль | Статус | Дата | Комментарий |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | frame | `iter-01/00-frame.md` | product-owner | complete | 2026-11-29 | 14 находок E2E-разбора оформлены как требования и AC-1…AC-15 |
| 1 | plan | `iter-01/10-plan.md` | developer | complete | 2026-11-29 | 15 задач, 12 решений, 6 рисков; порядок работ согласован с ужесточением валидатора |
| 1 | build | `iter-01/20-build.md` | developer | complete | 2026-11-29 | 13 коммитов, 94 unit-теста, E2E на свежем клоне и 3 негатива |
| 1 | verify | `iter-01/30-verify.md` | tester | complete | 2026-11-29 | 15 AC: 13 pass, AC-9 и AC-12 fail (T-018, T-019); T-020…T-023; D-013 no-release |
| 1 | learn | `iter-01/40-learn.md` | product-owner | pending |  |  |
