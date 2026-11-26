# Agent roles and process

## Единый процесс

`feedback-loop` — обязательный процесс по умолчанию. Команды OpenSpec — механика
внутри шагов, а не отдельный процесс.

| Шаг | OpenSpec-механика | Роль |
| --- | --- | --- |
| Frame | proposal, specs | `product-owner` |
| Plan | design, tasks | `developer` |
| Build | реализация, коммиты | `developer` |
| Verify | независимая проверка | `tester` |
| Learn | archive, вход следующего цикла | `product-owner` |

Артефакты: `openspec/changes/<change>/feedback/iter-NN/`, реестр —
`feedback/ledger.md`. Перед шагом прочитайте чартер роли в `.agents/agents/`.

Единственное исключение — `trivial`: изменения документации или опечатки без
изменения поведения. Для него создайте `feedback/waiver.md` с причиной,
владельцем и датой; решение о waiver фиксируется в ledger.

Проверку выполняет независимый агент, сессия или человек. Автор Build не может
быть верификатором того же изменения.

## Роли

- продуктовая задача, discovery, scope, приоритеты, критерии приёмки —
  `.agents/agents/product-owner.md`;
- архитектура, реализация, тесты, CI, эксплуатация —
  `.agents/agents/developer.md`;
- стратегия тестирования, независимая проверка, регрессия, приёмка —
  `.agents/agents/tester.md`.

Если задача затрагивает несколько ролей, работайте последовательно и передавайте
результат через артефакты. Не смешивайте discovery, реализацию и независимую
проверку в одном проходе.

Роли не заменяют `openspec/config.yaml` и не дают дополнительных прав доступа.

## Коммиты

- Один коммит — одна законченная функция или её часть.
- Две независимые функции — отдельные коммиты.
- Код, тесты и документация одной функции — вместе.
- Рефакторинг, не требуемый функцией, — отдельный коммит.
- Подробные правила: `CONTRIBUTING.md`.

## Проверки

- `make check` — все проверки одной командой (тесты, эталонный цикл, отчёт, OpenSpec).
- `python3 scripts/verify-feedback.py --change <change> --final` — перед архивом.
- `python3 scripts/verify-feedback.py --all` — в CI; изменение без `feedback/` — ошибка.
- `python3 scripts/feedback-report.py --all --include-archive` — метрики цикла (полнота, трассировка, waiver, время до verify).
- `python3 -m unittest discover -s scripts/tests -v` — тесты валидатора и отчёта.
- `openspec validate --all` — обязательна.
