## 1. Валидатор: точность правил

- [x] T-002: F2 — маркер отсутствия распознаётся только как целая ячейка (`нет|no|none` + категория, `—`/`–`); unit-тесты на «Нет теста на пустое имя» и «No retry on timeout». Проверка: `python3 -m unittest discover -s scripts/tests -v`.
- [x] T-009: F9 — плейсхолдер шаблона только по образцу `<...>`; unit-тесты на знаки сравнения в тексте. Проверка: тесты + `--gate build` на артефакте с «>».
- [x] T-012: F12 — два разных сообщения `consumes` («ещё не создан» / «не разрешается в архивном цикле»); unit-тесты на оба.
- [x] T-014: F14 — строгий `is_commit_ref`, честный текст `SKIP_FEEDBACK_HOOK`, waiver-режим без placeholder-шума; unit-тесты.

## 2. Валидатор: строгость гейтов

- [x] T-005: F5 — `--gate plan` требует `design.md`, `--gate apply` (не-waiver) требует `tasks.md`, `--final` требует закрытый `tasks.md`; unit-тесты на все три отказа и на waiver-путь. Проверка: `--gate plan`, `--gate apply`, `--final`.
- [x] T-013: F13 — при `store:` в конфиге команды `--all`/`--final`/`--gate` падают с объяснением, `--path` работает; unit-тесты. Проверка: `--path examples/feedback --final` зелёный.

## 3. Инфраструктура и инъекция конфигурации

- [x] T-001: F1 — закавычить все элементы `operations.apply.guidance` и `operations.archive.guidance`; добавить `scripts/check-config-injection.sh` (SKIP без CLI; проверка stderr + `operationGuidance` 7/4). Проверка: `sh scripts/check-config-injection.sh` + `openspec instructions apply --json 2>err` с пустым err.
- [x] T-003: F3 — цель `openspec` в `Makefile`: `set -e`, `validate --all --strict`, `doctor`. Проверка: временный невалидный change → `make openspec` ≠ 0.
- [x] T-008: F8 — резолв CLI (`which` → `node_modules/.bin/openspec` → `npx --no-install`) в `init_project.py` и `Makefile`; падение без CLI, обход `ALLOW_MISSING_OPENSPEC=1`. Проверка: unit-тесты резолва + прогон без глобального CLI.
- [x] T-004: F4 — `scripts/archive-change.sh` (гейт → archive → строгая проверка); заменить команду архивации во всех инструкциях; `--all --include-archive --final` в `make check` и CI. Проверка: незавершённый цикл не архивируется.

## 4. Инициализация нового проекта

- [x] T-006: F6 — `init_project.py` удаляет артефакты шаблона (`openspec/specs/*` кроме `.gitkeep`, `openspec/changes/*` кроме `archive/.gitkeep`), сохраняет каталоги, печатает отчёт, флаг `--keep-template-artifacts`, идемпотентность; unit-тесты. Проверка: свежий клон → init → под `openspec/` только `.gitkeep`.

## 5. Документация, правила и версия

- [x] T-010: F10 — секция `## Intake` в `SKILL.md` и строка Intake в таблице шагов `AGENTS.md`.
- [x] T-011: F11 — правило о `## Why`/`## What Changes` в `rules.proposal` и в чартере product-owner.
- [x] T-015: версия и документация — `VERSION` 0.5.0, `CHANGELOG.md`, README (F6, F7, F8, F13, архивация через хелпер, миграционная заметка).

## 6. CI

- [x] T-007: F7 — блокирующая матрица CLI 2.1.1 + 2.2.0, advisory job на `@latest`, шаги: инъекция guidance, строгая архивная проверка, чистота `openspec/` после init.
