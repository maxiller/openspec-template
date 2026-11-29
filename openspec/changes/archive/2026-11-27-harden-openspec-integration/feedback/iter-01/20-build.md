---
step: build
iteration: 1
change: harden-openspec-integration
role: developer
author: GLM 5.3 (zed agent)
status: complete
# consumes: пути относительно корня изменения
consumes:
  - feedback/iter-01/10-plan.md
  - feedback/ledger.md
  - tasks.md
produces: iter-01/20-build.md
next: 30-verify.md
---

# Build: harden-openspec-integration

> Перед началом прочитайте `.agents/agents/developer.md`.

## Учтённые входы

Открытые пункты ledger (T-001…T-016, D-001…D-015, R-001…R-007) учтены по
design.md/tasks.md; судьба каждого ID:

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 | Маршрутизация apply-гейта waiver XOR цикл | выполнен: маршрутизация validate_gate_apply — ветка waiver без 00-frame.md, тесты AC-1/AC-2 (1e9c396) |
| T-002 | Сверка change: с именем каталога | выполнен: change_name_of + проверка в validate_step, тесты AC-3 (1e9c396) |
| T-003 | Документация под реальные команды 2.1.1 | выполнен: правки по таблице B2 + grep-шаг CI (2150f54, 192e2be) |
| T-004 | Контракт поэтапного владения | выполнен: AGENTS/README/SKILL/config.yaml + тест-регрессия гейта frame (2150f54, 1e9c396) |
| T-005 | Проверка версии CLI | выполнен: MIN_OPENSPEC_VERSION, parse_cli_version, meets_minimum (9efb21d) |
| T-006 | Три-стэйт activate_skills_scope | выполнен: already/activated/None, тест двойного вызова (9efb21d) |
| T-007 | Состояние openspec-* скиллов после init | выполнен: CI-шаг project-scope + README (192e2be, 2150f54) |
| T-008 | CI-защита от openspec update | выполнен: шаг хэшей до/после update, локальный прогон — diff пуст (192e2be) |
| T-009 | ID с пустой описательной колонкой | выполнен: strict ошибка / draft warning по колонке ID, тесты AC-10 (1e9c396) |
| T-010 | Структура ledger в apply-гейте | выполнен: validate_ledger(final=False) в обеих ветках, тест AC-11 (1e9c396) |
| T-011 | Условная независимость verify | выполнен: has_independence_context, тесты обоих случаев AC-12 (1e9c396) |
| T-012 | E2E-джоба полного цикла | перенесён в iter-02 по D-015; AC-13 остаётся открытым |
| T-013 | Хелпер скаффолдинга | перенесён в iter-02 по D-015; AC-14 остаётся открытым |
| T-014 | consumes без абсолютных путей | выполнен: шаблоны на относительные пути, тест AC-15 (4442a60) |
| T-015 | Docstring на несуществующий флаг | выполнен: pre-commit header через core.hooksPath, --no-hooks в sh-header (4442a60) |
| T-016 | Нормализация iteration «01»/«1» | выполнен: валидатор принимает оба формата, комментарий в шаблонах, уточнение в SKILL (1e9c396, 4442a60, 2150f54) |
| D-001…D-015 | Решения Plan | реализованы в группах 1–5; отступлений от дизайна нет, кроме D-016 (см. ниже) |
| R-001 | Ужесточение вскроет скрытые дефекты | реализовался частично: ложное срабатывание на строке-заглушке «Учтённых входов» frame — закрыто решением D-016; прогоны --all/--path --final зелёные |
| R-002 | openspec update меняет формат коробки | адресован: CI-шаг 192e2be, локальная проверка в tmp-клоне — хэши идентичны |
| R-003 | Коробка перегенерирует артефакты | не реализовался: подтверждено в Plan; без изменений |
| R-004 | Объём итерации | адресован: T-012/T-013 отложены по D-015 |
| R-005 | D-008 легитимирует формальную самопроверку | адресован: описание контекста обязательно, метрика self_verifications сохранена в отчёте |
| R-006 | Ожидание генерации артефактов CLI | адресован: во всех текстах явно «создаёт только каталог с .openspec.yaml» |
| R-007 | Нестабильность CI-шага update | частично адресован: локальный прогон прошёл; финальная проверка — первый CI-пуш (см. R-008) |

## Что сделано

Шесть групп коммитов по tasks.md (валидатор → документация → bootstrap →
эргономика шаблонов → CI → релизная косметика). Изменены
`scripts/verify-feedback.py`, `scripts/init_project.py`,
`.agents/skills/feedback-loop/` (SKILL.md, templates/), `AGENTS.md`, `README.md`,
`CONTRIBUTING.md`, `openspec/config.yaml`, `.github/workflows/validate.yml`,
`.githooks/pre-commit`, `scripts/init-project.sh`, `CHANGELOG.md` и тесты
`scripts/tests/`.

## Задачи

| ID | Задача | Владелец | Статус | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- |
| T-001 | Маршрутизация apply-гейта: waiver XOR цикл | developer | done | `python3 -m unittest discover -s scripts/tests` — 57 tests OK на коммите 1e9c396 (уточнено на Learn: на HEAD f3ea677 — 64 tests, см. T-017), включая test_apply_gate_accepts_valid_waiver_without_cycle (AC-1) и test_apply_gate_waiver_names_missing_field (AC-2) | 1e9c396 |
| T-002 | Сверка change: с именем каталога | developer | done | unittest OK: mismatch → ошибка, совпадение → чисто, --path без change-контекста → пропуск (AC-3) | 1e9c396 |
| T-003 | Реальные команды 2.1.1 в документации | developer | done | grep-шаг «Docs must not reference non-existent CLI commands» — чист (локальный прогон GREP-STEP-OK); README/CONTRIBUTING упоминают неинтерактивную архивацию с флагом -y (AC-4) | 2150f54 |
| T-004 | Контракт поэтапного владения | developer | done | unittest OK: test_gate_frame_does_not_require_design_or_tasks — гейт frame с draft design/tasks без ошибок (AC-5); тексты в AGENTS/README/SKILL/config.yaml | 2150f54 |
| T-005 | Проверка версии CLI | developer | done | unittest OK: parse_cli_version("openspec/2.1.1 linux") == (2,1,1); meets_minimum: (2,0,9) — False, (2,1,0)/(2,1,1) — True (AC-6) | 9efb21d |
| T-006 | Три-стэйт activate_skills_scope | developer | done | unittest OK: второй вызов возвращает already, файл не меняется (AC-7) | 9efb21d |
| T-007 | Состояние openspec-* скиллов после init | developer | done | CI-шаг «Test bootstrap script (project scope with skills)»: openspec-propose существует, git check-ignore пуст; README описывает различие шаблон/проект (AC-8) | 192e2be |
| T-008 | CI: openspec update не трогает фреймворк | developer | done | Локальный прогон шага в tmp-клоне: init=0, update=0, diff before/after хэшей — HASHES-IDENTICAL (AC-9) | 192e2be |
| T-009 | ID с пустой описательной колонкой | developer | done | unittest OK: strict → ошибка «ID без описания», draft → warning; «нет» без ID легально (AC-10) | 1e9c396 |
| T-010 | Структура ledger в apply-гейте | developer | done | unittest OK: ledger без «Риски» → обе ветки apply падают с «нет секции «Риски»» (AC-11) | 1e9c396 |
| T-011 | Условная независимость verify | developer | done | unittest OK: author==verifier без описания контекста — ошибка, с описанием — warning (AC-12) | 1e9c396 |
| T-012 | E2E-джоба полного цикла | developer | deferred | перенос в iter-02 по D-015 (R-004); AC-13 открыт | — |
| T-013 | Хелпер скаффолдинга | developer | deferred | перенос в iter-02 по D-015; дизайн пересмотреть с учётом openspec new change; AC-14 открыт | — |
| T-014 | consumes без абсолютных путей | developer | done | unittest OK: test_template_consumes_resolve_from_change_root — заполненный шаблон без warnings (AC-15) | 4442a60 |
| T-015 | Docstring без несуществующих флагов | developer | done | .githooks/pre-commit header — core.hooksPath (нет --install-hooks); init-project.sh header дополнен --no-hooks; сверка с --help скриптов | 4442a60 |
| T-016 | Нормализация iteration | developer | done | unittest OK: test_iteration_leading_zero_is_accepted («01» в iter-01), test_iteration_mismatch_is_still_rejected («2» — ошибка) | 1e9c396 |

## Отклонения от плана

| Пункт плана | Отклонение | Причина | Новый ID |
| --- | --- | --- | --- |
| D-006: ID ищется в любой ячейке строки-заглушки | сужение: ID ищется только в колонке ID | ложное срабатывание на легальном тексте «Как учтено» (R-001 реализовался частично) | D-016 |
| tasks.md: группы = коммиты | добавлен отдельный fix-коммит b7d823d (восстановлен закомментированный skillsScope в config.yaml) | случайный локальный прогон init-project.sh в каталоге шаблона при отладке CI-шага раскомментировал настройку; побочный эффект устранён, история не переписывалась | — |
| 20-build.md и ledger.md коммитятся с последним срезом | артефакты feedback/ не коммитятся | openspec/changes/ игнорируется template-only блоком .gitignore по правилам шаблона (CONTRIBUTING.md: «specs/ и changes/ игнорируются только в шаблоне»); force-add нарушал бы дизайн delta-only шаблона | — |

## Решения

| ID | Решение | Обоснование | Альтернативы | Последствия | Статус |
| --- | --- | --- | --- | --- | --- |
| D-016 | Проверка «ID без описания» (D-006) ищет ID только в колонке ID | прогон --all дал ложное срабатывание: строка-заглушка «нет» во «Учтённых входах» frame упоминала T-101…T-115 в тексте колонки «Как учтено» — упоминание чужих ID в тексте легально | проверять все ячейки (ломает легальные тексты); проверять только первую колонку (ID не всегда первый) | шаблонные draft-строки с ID и пустой описательной колонкой по-прежнему ловятся | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-008 | Новые CI-шаги (update-защита, project-scope скиллы, grep) проверены локально в tmp-клонах, но не прогонялись в GitHub Actions | низкая | среднее | Verify сверяет workflow-файл с дизайном D1–D3; первый пуш ветки покажет зелёный прогон | developer | open |

## Доказательства

- Коммиты (в порядке групп): `1e9c396` (валидатор+тесты), `2150f54` (контракт
  в документации), `9efb21d` (bootstrap), `4442a60` (шаблоны+hooks),
  `192e2be` (CI), `b7d823d` (fix config.yaml), `f3ea677` (CHANGELOG/README).
- Тесты: `python3 -m unittest discover -s scripts/tests -v` — 64 tests OK на HEAD
  f3ea677 (уточнено на Learn по T-017: изначально заявлено 57 — число на момент
  коммита 1e9c396; 9efb21d добавил 6 init-тестов, 4442a60 — ещё 1).
- Эталонный пример: `python3 scripts/verify-feedback.py --path examples/feedback
  --final` — OK (0 warnings).
- Активные изменения: `python3 scripts/verify-feedback.py --all` — OK.
- Весь набор: `make check` — зелёный (тесты, эталонный цикл, отчёт,
  openspec validate --all, openspec doctor).
- OpenSpec: `openspec validate --all` — 1 passed, 0 failed.
- CI-шаг update-защиты, локальный прогон в tmp-клоне: init exit 0, update
  exit 0, `diff before.txt after.txt` — пуст (хэши framework-файлов идентичны).
- grep-шаг документации: `grep -rEn 'openspec (propose|apply)\b' … | grep -v
  2\.1\.1 | grep -v .agents/skills/openspec-` — пусто.

## Передача в Verify

- Что проверять в первую очередь: трассировка AC-1…AC-12, AC-15, AC-16 на
  тесты и тексты; AC-8/AC-9 — сверка шагов workflow с дизайном D1–D3
  (GitHub Actions локально не прогонялись, см. R-008).
- Известные ограничения: AC-13/AC-14 отложены в iter-02 (D-015) — считаются
  осознанно открытыми; новые CI-шаги ждут первого пуша ветки.
- Как запустить: `python3 -m unittest discover -s scripts/tests -v`;
  `make check`; `python3 scripts/verify-feedback.py --all` и `--path
  examples/feedback --final`; `openspec validate --all`.
- Открытые задачи и риски: T-012, T-013 (deferred, iter-02), R-001 closed,
  R-002/R-005/R-007 mitigated, R-008 open — переданы Verify.

## Гейт шага

- [x] Все задачи плана закрыты или отложены с причиной.
- [x] Для каждой задачи есть доказательство и коммит.
- [x] Новые решения и риски занесены в `ledger.md`.
- [x] Quality gates разработчика пройдены.
- [x] Тестировщику хватает данных для воспроизведения.
