# Tasks: adopt-example-gate-practices

Группы соответствуют коммитам (см. `CONTRIBUTING.md`): один коммит — одна
законченная функция. Каждая задача связана с ID реестра (T-0xx), критериями
приёмки (AC-n) и решениями дизайна (D-0xx).

## 1. Свежесть артефактов (коммит 1)

- [x] T-001 / D-002, D-005: `updated` во frontmatter, парсер ISO 8601,
  `validate_freshness` (verify против frame/plan/build; strict/draft; пропуск
  архива и `--path`). Тесты: AC-1 (устаревший verify — ошибка), AC-2
  (неформат — ошибка), AC-3 (нет метки — warning), AC-4 (архив — тишина).

## 2. Стадии проверки (коммит 2)

- [x] T-002 / D-003, D-006: парсер `x-verify-stages`/`verify_stages` из
  `.openspec.yaml`, секция «Стадии проверки», вердикты `pass`/`skip`/`fail`,
  обязательные стадии, дубликаты, обоснование skip, лишняя стадия — warning.
  Тесты: AC-5 (нет/дубликат стадии), AC-6 (fail, skip без причины, pass без
  доказательства), AC-7 (без объявления; лишняя стадия).

## 3. Шаблоны (коммит 3)

- [x] T-003: `updated:` с комментарием в 00…40; секция «Стадии проверки» в
  `30-verify.md` с placeholder-строкой и пояснением opt-in. DoD: `make smoke`
  зелёный, скопированный шаблон не даёт новых ошибок.

## 4. Документация (коммит 4)

- [x] T-004 / AC-8: SKILL (инвариант свежести, раздел стадий, шаг Verify),
  AGENTS (таблица гейтов, роли), README (раздел и пример `.openspec.yaml`),
  `openspec/config.yaml` (guidance apply/archive), `docs/feedback-metrics.md`
  (метрика устаревших verify). DoD: все пять файлов описывают оба механизма,
  канонический ключ — `x-verify-stages`.

## 5. Эталон и релиз (коммит 5)

- [x] T-005 / AC-9: `examples/feedback` — `updated` по возрастанию и секция
  стадий с четырьмя `pass`. DoD: `--path examples/feedback --final` зелёный.
- [x] T-006: `CHANGELOG.md` (Unreleased: Added), `VERSION` → `0.4.0`.

## 6. Финальная проверка

- [x] T-007 / AC-10, AC-11: `make check` (юнит-тесты, эталон, отчёт,
  `openspec validate --all`, smoke) и
  `verify-feedback.py --all --include-archive` — всё зелёное; новых ошибок на
  архиве нет. DoD: вывод команд зафиксирован в `20-build.md`.

## Non-goals

- Гранулярные skip-виды, restore-механизм, отдельные чартеры стадий — вне
  scope (D-001).
