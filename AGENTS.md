# Agent roles and process

## Начальный индекс (START HERE)

Этот файл — **обязательная точка входа** для любого агента в проекте, независимо
от инструмента (Zed, Claude Code, Copilot, OpenCode, CI). Прочитайте его
полностью перед первым действием, затем — в этом порядке:

1. `.agents/skills/feedback-loop/SKILL.md` — обязательный процесс изменения.
2. `.agents/agents/<role>.md` — чартер роли текущего шага.
3. `openspec/config.yaml` — контекст и правила, которые OpenSpec инжектит в
   каждый артефакт, `apply` и `archive`.

Слой фреймворка **обязателен и накладывается поверх коробочного OpenSpec**.
Механика коробочного OpenSpec (`openspec new change`, `openspec validate`,
`openspec archive`, скиллы `/openspec-*`) — инструменты *внутри* шагов, а не
отдельный или заменяющий процесс. Изменение нельзя вести, минуя `feedback-loop`;
единственное исключение — явный `feedback/waiver.md` для `trivial` (см. ниже).

Если инструмент автоматически не читает `.agents/`, передайте агенту путь к
этому файлу и к чартеру роли в контекст задачи.

## Единый процесс

`feedback-loop` — обязательный процесс по умолчанию: frame → plan → build →
verify → learn. Артефакт каждого шага — вход для следующего; открытые пункты
переносятся через общий реестр, пока не будут закрыты, заменены или приняты.

| Шаг | OpenSpec-механика | Роль |
| --- | --- | --- |
| Intake | `openspec new change`, proposal, specs | `product-owner` |
| Frame | proposal, specs | `product-owner` |
| Plan | design, tasks | `developer` |
| Build | реализация, коммиты | `developer` |
| Verify | независимая проверка | `tester` |
| Learn | archive, вход следующего цикла | `product-owner` |

Артефакты: `openspec/changes/<change>/feedback/iter-NN/`, реестр —
`feedback/ledger.md`. Перед шагом прочитайте чартер роли в `.agents/agents/`.
Шаблоны артефактов и инструкции по запуску — в
`.agents/skills/feedback-loop/`.

### Intake

До Frame изменение нужно завести: `openspec new change <name>` → `proposal.md`
(владелец продукта) → дельты `specs/<capability>/spec.md` (владелец продукта) →
`--gate frame`. Подробнее — секция «Intake» в
`.agents/skills/feedback-loop/SKILL.md`. Черновик от `/openspec-propose`
допустим и дорабатывается на Frame.

### Поэтапное владение

Артефакты принадлежат шагам: `proposal.md` и `specs/` — собственность Frame
(product-owner), `design.md` и `tasks.md` — собственность Plan (developer).
Если коробочный скилл (например, `/openspec-propose`) сгенерировал артефакты
нескольких шагов сразу, результат считается draft и дорабатывается на месте
на соответствующем шаге: перегенерация не требуется и не запрещается. Гейт
шага проверяет полноту только своего артефакта. Создание изменения —
`openspec new change <name>` (команда создаёт только каталог с `.openspec.yaml`,
остальные артефакты создаёт агент); архивация — `sh scripts/archive-change.sh
<change>` (гейт archive → `openspec archive` → строгая проверка архива). Прямой
`openspec archive` гейт обходит, поэтому в процессе не используется.

## Делегирование по шагам (чистота контекста)

Каждый шаг выполняйте в **отдельном контексте**: делегируйте его субагенту с
ролью этого шага. Это снижает загрязнение контекста и делает проверку
независимой.

| Шаг | Субагент-роль |
| --- | --- |
| Frame | `product-owner` |
| Plan | `developer` |
| Build | `developer` |
| Verify | `tester` — **не тот же агент, что Plan/Build** |
| Learn | `product-owner` при участии всех |

Контракт передачи субагенту (передавайте всё перечисленное явно):

- изменение и итерация: `openspec/changes/<change>/`, `iter-NN`;
- шаг и путь его артефакта (`feedback/iter-NN/<file>`);
- что прочитать: `proposal.md`, `specs/`, `design.md`, предыдущий артефакт,
  `ledger.md` — с путями, а не «по памяти»;
- открытые ID из `ledger.md`, которые шаг обязан учесть в «Учтённые входы»;
- гейт шага: `python3 scripts/verify-feedback.py --change <change> --gate <step>`;
- кому и что передать дальше (короткое резюме: что учесть, что открыто, что
  блокирует).

Verify-субагент получает Build только как артефакт и доказательства, но не
историю рассуждений автора Build. Строковое сравнение `author`/`verifier` —
лишь нижняя граница; реальная независимость — отдельный контекст.

## Гейты

Единая таблица. Гейт не пройден — шаг не завершён, следующий не начинается.

| Гейт | Команда | Условие |
| --- | --- | --- |
| Frame | `--change <c> --gate frame` | `00-frame.md` complete; есть проблема, метрики, scope, критерии |
| Plan | `--change <c> --gate plan` | + `10-plan.md` complete; задачи с DoD, решения, риски |
| Build | `--change <c> --gate build` | + `20-build.md` complete; доказательства и коммиты по задачам |
| Verify | `--change <c> --gate verify` | + `30-verify.md` complete; независимость, трассировка `AC-*`, verify не старше frame/plan/build, объявленные стадии |
| Learn | `--change <c> --gate learn` | + `40-learn.md` complete; метрики сверены, есть вход цикла |
| Apply | `--change <c> --gate apply` | frame complete, ledger, содержательный `proposal.md` и `specs/` **или** `skip_specs: true` |
| Archive | `--change <c> --gate archive` | ровно `--final`: все шаги complete, открытые пункты перенесены, `tasks.md` закрыт |

Все гейты — часть `scripts/verify-feedback.py`. `--gate archive` не может быть
мягче `--final`. Перед архивом также обязателен `--final`.

### Свежесть и стадии

- `updated` (ISO 8601) в frontmatter каждого артефакта шага. Если frame, plan
  или build обновлён позже завершённого verify — гейт verify/archive падает.
  Поле необязательно: без него валидатор предупреждает, но не блокирует.
- `x-verify-stages` в `.openspec.yaml` изменения включает многостадийный verify
  (`spec`, `code`, `security`, `qa`). Тогда в `30-verify.md` нужна секция
  «Стадии проверки» с вердиктами `pass`/`skip`/`fail`; `fail` — блокер, `skip`
  требует обоснования. Без объявления секция необязательна. Канонический ключ
  с префиксом `x-`, потому что голый `verify_stages` даёт предупреждение
  коробочного `openspec validate` (алиас поддерживается).

## Trivial и `skip_specs`

Исключение — `trivial`: документация, опечатки, форматирование без изменения
поведения. Для него создайте `feedback/waiver.md` с причиной, владельцем, датой
и решением `D-###`, а в `.openspec.yaml` изменения укажите `skip_specs: true`
(иначе коробочный `openspec validate` потребует дельту спек). Waiver нельзя
совмещать с шагами полного цикла и с изменёнными `specs/`. Решение о waiver
фиксируется в `ledger.md`.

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

## Релиз

`main` — ветка поставки: только код фреймворка, один squash-коммит на релиз,
истории разработки там нет. Релиз идёт **только** через скрипт:

```sh
sh scripts/release-main.sh --dry-run   # план: версия, родитель, число файлов, тег
sh scripts/release-main.sh             # публикация: один коммит, тег, ожидание CI
sh scripts/release-main.sh --via-pr    # то же, но через PR и squash-merge
```

Скрипт сам проверяет предпосылки (чистое дерево, `VERSION` = верхняя секция
`CHANGELOG`, свободный тег локально и на сервере), прогоняет `make check` на том
дереве, которое публикует, и отправляет `--force-with-lease`: `main` — снимок,
каждый релиз заменяет его единственный коммит. Прямой пуш в `main` ловит
CI-джоба `main-history`: merge-коммит в истории `main` — ошибка.

Версия меняется вручную (`VERSION` + секция в `CHANGELOG.md`) **до** запуска
скрипта: скрипт не придумывает номер версии.

## Коммиты

- Один коммит — одна законченная функция или её часть.
- Две независимые функции — отдельные коммиты.
- Код, тесты и документация одной функции — вместе.
- Рефакторинг, не требуемый функцией, — отдельный коммит.
- Подробные правила: `CONTRIBUTING.md`.
- Локальный `pre-commit` (`.githooks/pre-commit`) запускает
  `verify-feedback.py --all`; обход процесса коммитом не проходит.

## Проверки

- `make check` — все проверки одной командой (тесты, эталонный цикл, отчёт,
  OpenSpec, smoke гейтов пресного изменения).- `python3 scripts/verify-feedback.py --change <change> --final` — перед архивом.
- `python3 scripts/verify-feedback.py --change <change> --gate <step>` — гейт шага.
- `python3 scripts/verify-feedback.py --all` — в CI и в `pre-commit`; изменение
  без `feedback/` при закрытых задачах — ошибка.
- `python3 scripts/feedback-report.py --all --include-archive` — метрики цикла
  (полнота, трассировка, waiver, время до verify).
- `python3 -m unittest discover -s scripts/tests -v` — тесты валидатора, отчёта и
  инициализатора.
- `openspec validate --all` — обязательна.
