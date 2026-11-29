# Tasks: harden-openspec-integration

Группы соответствуют коммитам (см. CONTRIBUTING.md): один коммит — одна
законченная функция. Каждая задача связана с задачей реестра (T-0xx), критерием
приёмки (AC-n) и решением дизайна (D-0xx). Отложено в iter-02: T-012 (AC-13),
T-013 (AC-14) — см. design.md, D-015 и ledger.md.

## 1. Гейты и валидатор (коммит 1)

- [x] 1.1 T-001 / D-004: маршрутизация `validate_gate_apply` — ветка waiver
  XOR цикл; валидный waiver проходит без `00-frame.md`, незаполненный — ошибка
  с именем поля. Тесты: apply+валидный waiver (AC-1), apply+waiver без поля
  (AC-2). DoD: юнит-тесты зелёные, `--gate apply` на waiver-фикстуре из теста
  проходит.
- [x] 1.2 T-010 / D-007: apply-гейт проверяет структуру ledger через
  `validate_ledger(final=False)` в обеих ветках (цикл — напрямую, waiver — через
  `_validate_waiver_ledger`). Тест: ledger без секции «Риски» → apply падает с
  указанием секции (AC-11).
- [x] 1.3 T-002 / D-005: сверка frontmatter `change:` с именем каталога
  (`change_name_of`, проверка в `validate_step`, только активные изменения).
  Тесты: несовпадение = ошибка, совпадение = нет ошибки, `--path` без
  change-контекста = пропуск (AC-3).
- [x] 1.4 T-009 / D-006: строка с ID и пустой описательной колонкой — strict
  ошибка / не-strict warning; явное «нет» без ID легально. Тесты на оба
  сценария AC-10 (артефакт и ledger).
- [x] 1.5 T-011 / D-008: условная независимость verify — `has_independence_context`;
  author==verifier без описания контекста = ошибка, с описанием = warning
  (AC-12). Тесты на оба случая.
- [x] 1.6 T-016 / D-009: нормализация `iteration` (принимать «01» и «1»),
  комментарий в шаблонах артефактов, уточнение в SKILL.md. Тест: `iteration: 01`
  в `iter-01` проходит.
- [x] 1.7 T-004 (часть) / D-010: тест-регрессия «гейт frame не требует
  design/tasks»: draft design.md/tasks.md + complete frame → гейт frame без
  ошибок (AC-5).
- [x] 1.8 Прогон группы: `python3 -m unittest discover -s scripts/tests -v`,
  `verify-feedback.py --path examples/feedback --final`, `--all` — без новых
  ошибок (R-001).

## 2. Контракт интеграции в документации (коммит 2)

- [x] 2.1 T-004 / D-010: поэтапное владение по таблице из design.md B1 —
  AGENTS.md (2 правки), README.md (2 правки), SKILL.md (новый подраздел +
  правка «Перед openspec apply»), `openspec/config.yaml` (+1 строка guidance).
  DoD: контракт зафиксирован во всех четырёх местах; формулировки сверены с
  принципом «дополнять, а не запрещать».
- [x] 2.2 T-003 / D-011: реальные команды 2.1.1 по таблице design.md B2 —
  docstring `verify-feedback.py`, SKILL.md, CONTRIBUTING.md (`openspec archive
  <change> -y`), README.md (`openspec new change`, `archive -y`). DoD: во всех
  правках упомянуты только команды, существующие в 2.1.1 (сверка по
  `openspec --help`); архивная инструкция упоминает `-y` (AC-4).

## 3. Bootstrap и идемпотентность (коммит 3)

- [x] 3.1 T-005 / D-012: проверка версии CLI в `init_project.py`
  (`MIN_OPENSPEC_VERSION = (2, 1, 0)`, `parse_cli_version`, `meets_minimum`,
  error до `openspec init`). Тесты: parse формата «2.1.1»; ниже/равна/выше
  минимума; сообщение содержит фактическую и требуемую версии (AC-6).
- [x] 3.2 T-006 / D-013: три-стэйт `activate_skills_scope`
  (already/activated/None); повторный вызов — без warning и без изменения
  файла. Тест: двойной вызов на фикстуре (AC-7).

## 4. Эргономика (коммит 4)

- [x] 4.1 T-014: шаблоны артефактов — `consumes:` без путей, привязанных к
  каталогу изменения (заменить на `proposal.md`, `feedback/ledger.md`).
  DoD: гейт на артефакте из шаблона без правки consumes не даёт предупреждений
  (AC-15); существующие артефакты не затронуты.
- [x] 4.2 T-015: дефект T-114 — `.githooks/pre-commit` L2 ссылается на
  несуществующий `--install-hooks`; правка на фактический механизм
  (`core.hooksPath`); header `scripts/init-project.sh` дополнить `--no-hooks`.
  DoD: ни один docstring/header не ссылается на несуществующие флаги (AC-16);
  сверка с `--help` скриптов.

## 5. CI (коммит 5)

- [x] 5.1 T-008 / D-014: шаг «openspec update must not touch framework» —
  хэши `.agents/skills/feedback-loop/`, `.agents/agents/`, `scripts/`,
  `.githooks/`, `AGENTS.md`, `openspec/config.yaml` до/после `openspec update`
  в tmp-инициализированном клоне; diff пуст (AC-9).
- [x] 5.2 T-007: расширение «Test bootstrap script» — init с `--scope project
  --tools github-copilot`: скиллы `openspec-*` созданы и не игнорируются
  (AC-8); README «Если нужны скиллы» дополнен описанием пост-init состояния.
- [x] 5.3 AC-4 (машинная часть): grep-шаг «нет несуществующих команд»
  (`openspec (propose|apply)\b` вне CHANGELOG и явных цитат «нет в 2.1.1»).

## 6. Релизная косметика (коммит 6)

- [x] 6.1 CHANGELOG.md (Unreleased: Fixed/Added по группам 1–5), README
  «Совместимость и версии» — минимум CLI 2.1.0, если требуется.
- [x] 6.2 Финальный прогон: `make check` (тесты, эталонный цикл, отчёт,
  `openspec validate --all`) — всё зелёное; `verify-feedback.py --all`.

## Отложено (iter-02, фиксация в ledger.md и 40-learn.md)

- T-012 / AC-13 — E2E-джоба полного цикла (D-015).
- T-013 / AC-14 — хелпер скаффолдинга; пересмотреть дизайн с учётом коробочного
  `openspec new change` (D-015).
