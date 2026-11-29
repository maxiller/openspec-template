---
step: build
iteration: 1
change: add-password-reset
role: developer
author: Developer
status: complete
updated: 2026-11-25T15:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/10-plan.md
  - openspec/changes/add-password-reset/feedback/ledger.md
  - openspec/changes/add-password-reset/tasks.md
produces: iter-01/20-build.md
next: 30-verify.md
---

# Build: add-password-reset

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-002 | Выдача reset-токена | Реализована в `auth/reset.py` |
| D-002 | Одноразовый токен | Добавлена пометка `used_at` |
| R-002 | Утечка токена в логи | Тело запроса исключено из логов |

## Что сделано

Добавлены таблица `password_reset_tokens`, сервис выдачи и endpoint
`POST /auth/reset`. Токен хранится в виде SHA-256 хеша.

## Задачи

| ID | Задача | Владелец | Статус | Доказательство | Commit |
| --- | --- | --- | --- | --- | --- |
| T-002 | Реализовать выдачу reset-токена | Developer | done | `pytest tests/auth/test_reset.py` — 6 passed | `a1b2c3d` |
| T-003 | Добавить endpoint сброса | Developer | done | `pytest tests/api/test_reset.py` — 5 passed | `f6a7b8c` |

## Отклонения от плана

| Пункт плана | Отклонение | Причина | Новый ID |
| --- | --- | --- | --- |
| — | Нет отклонений | — | — |

## Решения

| ID | Решение | Обоснование | Альтернативы | Последствия | Статус |
| --- | --- | --- | --- | --- | --- |
| D-002 | Токен одноразовый | Исключает повторное использование | Многоразовый токен | Нужна пометка used_at | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | Утечка токена в логи | Низкая | Высокое | Запрет логирования тела запроса | Developer | mitigated |

## Доказательства

- Коммиты: `a1b2c3d`, `f6a7b8c`.
- Тесты: `pytest tests/auth/test_reset.py tests/api/test_reset.py` — 11 passed.
- Линт и типы: `ruff check`, `mypy` — без ошибок.
- Безопасность: токен хранится в виде хеша, тело запроса не логируется.

## Передача в Verify

- Что проверять в первую очередь: одноразовость и код 410.
- Известные ограничения: старые сессии не инвалидируются.
- Как запустить: `pytest tests/auth tests/api`.
- Открытые задачи и риски: R-003.

## Гейт шага

- [x] Все задачи плана закрыты или отложены с причиной.
- [x] Для каждой задачи есть доказательство и коммит.
- [x] Новые решения и риски занесены в `ledger.md`.
- [x] Quality gates разработчика пройдены.
- [x] Тестировщику хватает данных для воспроизведения.
