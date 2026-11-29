---
step: verify
iteration: 1
change: add-password-reset
role: tester
verifier: Independent Tester
independent: true
status: complete
updated: 2026-11-25T16:00:00Z
consumes:
  - openspec/changes/add-password-reset/feedback/iter-01/20-build.md
  - openspec/changes/add-password-reset/feedback/iter-01/00-frame.md
  - openspec/changes/add-password-reset/feedback/ledger.md
  - openspec/specs/auth/spec.md
produces: iter-01/30-verify.md
next: 40-learn.md
---

# Verify: add-password-reset

## Независимость проверки

- [x] Верификатор не участвовал в Build этого изменения.
- Верификатор: Independent Tester
- Автор Build: Developer
- Как обеспечена независимость: отдельная сессия.

## Стадии проверки

Секция демонстрирует объявленные стадии (`x-verify-stages`: spec, code,
security, qa) и допустимые вердикты.

| Стадия | Роль | Вердикт | Доказательство |
| --- | --- | --- | --- |
| spec | tester | pass | трассировка AC-1…AC-3 сходится со сценариями specs/ |
| code | tester | pass | `pytest tests/auth tests/api`: 12 passed |
| security | tester | pass | токен одноразовый, в логах не найден |
| qa | tester | pass | ручной сценарий reset: письмо → ссылка → новый пароль |

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-002 | Выдача reset-токена | Проверена одноразовость |
| D-002 | Одноразовый токен | Проверен повторный запрос |
| R-002 | Утечка токена в логи | Проверены логи запроса |

## Трассировка критериев

«Сценарий спеки» — заголовок `Scenario:` из `openspec/specs/`. «Критерий приёмки»
может содержать стабильный ID (`AC-1`) или текст критерия.

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | Request reset creates a one-time token | `test_request_reset_creates_token` | pass | `pytest` лог |
| AC-2 | Valid reset link changes the password | `test_reset_password_success` | pass | `pytest` лог |
| AC-3 | Expired or used token returns 410 | `test_reset_expired_and_used` | pass | `pytest` лог |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-002 | Проверка логов после запроса | Токен не найден |

## Задачи

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| T-004 | Проверить сценарии сброса | P1 | Tester | done | `pytest tests/auth tests/api` |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-003 | release | Все критерии подтверждены | Выпуск с остаточным риском | accepted |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-003 | Старые сессии остаются активными | Средняя | Среднее | Принято как остаточный риск | Product Owner | accepted |

## Доказательства

- Автотесты: `pytest tests/auth tests/api` — 11 passed.
- Ручная проверка: письмо и ссылка в тестовом окружении.
- Логи: тело запроса не содержит токен.

## Передача в Learn

- Достигнуты ли критерии приёмки: да, все три.
- Что осталось непокрытым и почему: инвалидация старых сессий вне scope.
- Рекомендация по релизу: release.
- Главные риски: R-003 принят.

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [x] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] `ledger.md` обновлён.
