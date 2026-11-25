# OpenSpec template

Шаблон нового проекта на базе [OpenSpec](https://openspec.dev). Репозиторий
хранит **только дельту** — проектные настройки, которые добавляются поверх
актуальной версии фреймворка. Всё остальное создаёт и обновляет сам OpenSpec.

## Как пользоваться

1. Нажмите **Use this template** на GitHub (или склонируйте репозиторий).
2. Установите CLI OpenSpec версии **2.1 или новее**:
   ```sh
   curl -fsSL https://openspec.dev/cli/install.sh | sh
   ```
   либо `npm install -g @fission-ai/openspec@latest` (Node.js ≥ 22.20.0).
3. В корне проекта выполните:
   ```sh
   ./scripts/init-project.sh
   ```
   Скрипт запускает `openspec init` и снимает template-only игнор с `specs/` и
   `changes/`, чтобы в новом проекте они версионировались. Аргументы
   передаются в `init`, например `--tools zed`.
4. Начните с шага **Frame** процесса `feedback-loop` (см. ниже):
   сформулируйте проблему, метрики, scope и критерии приёмки. Запустите навык
   `feedback-loop` (`/feedback-loop` в Claude Code, `$feedback-loop` в Codex)
   или попросите агента работать по нему. Дальше `proposal`, `design` и `tasks`
   создаются как механика шагов.

Если спецификации живут в отдельном store, не снимайте игнор:

```sh
./scripts/init-project.sh --keep-ignored
```

`openspec init` может напечатать подсказку про `/openspec-propose` — это
стандартный цикл CLI. В этом шаблоне используйте `feedback-loop`; подсказка не
меняет процесс.

`openspec init` не перезаписывает `openspec/config.yaml` и
`openspec/schemas/`. Отдельный случай: при явном `--copilot-cloud` init может
**дописать** в `config.yaml` настройку `githubCopilot`. Это единственное
известное исключение из правила «конфиг не меняется».

### Если нужны скиллы в репозитории

Для GitHub Copilot cloud agent или CI, которые не видят домашний каталог:

```sh
openspec init --scope project --tools github-copilot
```

Закоммитьте `.agents/skills/` и ссылки нужного инструмента, а в
`openspec/config.yaml` раскомментируйте `skillsScope: project`.

Не используйте `--tools all --scope project`: он создаёт десятки каталогов
инструментов, которые не должны попадать в коммит. Перечисляйте инструменты
явно. Файл `.agents/skills/.openspec-target` генерируется и игнорируется git.

Важно различать: встроенные скиллы `openspec-*` генерируются CLI и в дельту не
входят; кастомные скиллы, созданные для шаблона, — входят.

## Что лежит в репозитории

```
AGENTS.md              ← дельта: единый процесс, роли, коммиты, проверки
CONTRIBUTING.md        ← дельта: атомарные коммиты и чек-лист
.agents/
├── agents/            ← дельта: чартеры ролей
│   ├── product-owner.md
│   ├── developer.md
│   └── tester.md
└── skills/
    └── feedback-loop/ ← дельта: процесс цикла обратной связи
        ├── SKILL.md
        └── templates/
openspec/
├── config.yaml        ← дельта: контекст, правила, операции, схема
└── schemas/           ← дельта: проектные схемы (если нужны)
scripts/
├── init-project.sh    ← дельта: init + снятие template-only игнора
├── verify-feedback.py ← дельта: машинная проверка артефактов цикла
└── tests/             ← дельта: unit-тесты валидатора
examples/
└── feedback/          ← дельта: эталонный заполненный цикл
docs/
└── feedback-metrics.md ← дельта: метрики пилота
.github/workflows/
└── validate.yml       ← дельта: CI-проверки шаблона
```

`openspec/specs/` и `openspec/changes/` создаются `openspec init` и не входят в
репозиторий-шаблон. В новом проекте `init-project.sh` снимает игнор, и они
версионируются как обычно.

В репозиторий намеренно **не** попадают:

- `openspec/specs/` и `openspec/changes/` — template-only игнор;
- сгенерированные встроенные скиллы `openspec-*` и ссылки на них;
- копии встроенных схем — они поставляются с CLI;
- `.agents/skills/.openspec-target`;
- сгенерированные файлы инструментов, если их создаёт `init`.

## Кастомизация

### 1. Контекст, правила и операции (`config.yaml`)

Это основной и самый дешёвый способ настройки. В шаблоне уже включён короткий
контракт процесса; дополняйте его под проект.

```yaml
schema: spec-driven

context: |
  Работай по процессу feedback-loop.
  Перед шагом прочитай чартер роли в .agents/agents/<role>.md.

rules:
  proposal:
    - Начинай с проблемы и доказательств, а не с решения.
  tasks:
    - Каждая задача имеет критерий готовности и проверку.

operations:
  apply:
    guidance:
      - Перед коммитом запускай релевантные тесты.
```

Правила:

- `context` попадает **во все** артефакты, `apply` и `archive`. Держите его
  коротким: только то, что агент не может узнать из кода.
- `rules` привязаны к id артефакта и **дополняют** встроенные инструкции.
- `operations` управляет тем, *как* выполняется `apply`/`archive`.
- Комментарии в YAML агенту не передаются.

### 2. Своя схема (только если меняется структура артефактов)

```sh
openspec schema fork spec-driven team-flow
# отредактируйте openspec/schemas/team-flow/schema.yaml и templates/
openspec schema validate team-flow
```

Затем укажите её в `config.yaml`:

```yaml
schema: team-flow
```

Проверить, какая копия используется:

```sh
openspec schema which team-flow
openspec schemas
```

> **Важно:** форк — это снимок. `openspec update` не трогает
> `openspec/schemas/`, поэтому форк перестаёт получать улучшения встроенной
> схемы. Форкайте только при реальной необходимости.

### 3. Набор workflow (профиль)

Профиль — машинная настройка, а не часть репозитория. По умолчанию ставится
`core` (6 workflow). Дополнительные (`verify`, `bulk-archive`, `new`,
`continue`, `ff`, `onboard`) включаются так:

```sh
openspec config profile
openspec update
```

Для независимой проверки включите `verify`. Если workflow недоступен,
используйте шаблон `30-verify.md` вручную.

## Feedback loop

Процесс лежит в `.agents/skills/feedback-loop/`. Он ведёт изменение по шагам,
где артефакт каждого шага — вход для следующего:

| Шаг | Роль | Артефакт | Что фиксирует |
| --- | --- | --- | --- |
| Frame | владелец продукта | `00-frame.md` | проблема, метрики, scope, критерии приёмки, риски |
| Plan | разработчик | `10-plan.md` | задачи с DoD, решения, риски, план проверки |
| Build | разработчик | `20-build.md` | сделанное, отклонения, доказательства, новые риски |
| Verify | тестировщик | `30-verify.md` | трассировка критериев, дефекты, остаточные риски |
| Learn | владелец продукта | `40-learn.md` | результат против метрик, выводы, вход следующего цикла |

Структура:

```
openspec/changes/<change>/feedback/
├── ledger.md            накопительный реестр, сквозной для итераций
├── waiver.md            только для trivial-исключения
└── iter-01/
    ├── 00-frame.md
    ├── 10-plan.md
    ├── 20-build.md
    ├── 30-verify.md
    └── 40-learn.md
```

Повторный цикл — `iter-02/`, `iter-03/` и так далее. Предыдущие итерации не
перезаписываются. `ledger.md` — источник правды по статусам задач, решений и
рисков; step-артефакты содержат повествование и доказательства.

Следующий шаг обязан учесть открытые пункты предыдущего с указанием ID. Статусы
меняются, строки не удаляются. Verify выполняет независимый агент, сессия или
человек; автор Build не может быть верификатором.

Для `trivial`-изменений (документация, опечатки без изменения поведения)
создайте `feedback/waiver.md` с причиной, владельцем, датой и
`behavior_change: false`. Waiver запрещён, если в изменении есть
`specs/`. Решение фиксируется в ledger.

`--all` считает отсутствие `feedback/` у активного изменения ошибкой: процесс
обязателен. Если изменение начато коробочным `/openspec-propose`, его нужно
перевести на `feedback-loop` или оформить waiver. Параллельные процессы не
поддерживаются.

## Роли

Чартеры лежат в `.agents/agents/`:

| Роль | Ответственность |
| --- | --- |
| `product-owner` | проблема, scope, приоритет, критерии приёмки, приёмка |
| `developer` | design, tasks, код, тесты, CI, эксплуатация |
| `tester` | независимая проверка, автотесты, риски, release-решение |

`AGENTS.md` задаёт маршрутизацию и требует прочитать чартер перед шагом.
Чартеры не дают дополнительных прав доступа.

## Правила коммитов

Каждый коммит содержит одну законченную функцию или её часть. Две независимые
функции коммитятся разными коммитами; код, тесты и документация одной функции
идут вместе. Полные правила и чек-лист — в `CONTRIBUTING.md`.

Давайте кастомным скиллам собственные имена: `openspec update` заменяет только
известные встроенные ID, а не любой каталог с префиксом `openspec-`. Не
полагайтесь на префикс как на защиту от замены.

## Проверки и CI

Для проверок нужен Python 3.10+.

```sh
# активное изменение: структура, ID, обязательные поля
python3 scripts/verify-feedback.py --change <change>

# перед архивом: все шаги complete, проверка независима
python3 scripts/verify-feedback.py --change <change> --final

# все изменения в проекте
python3 scripts/verify-feedback.py --all

# включая архив, для метрик
python3 scripts/verify-feedback.py --all --include-archive

# сам шаблон: эталонный пример
python3 scripts/verify-feedback.py --path examples/feedback --final

# OpenSpec
openspec validate --all
openspec doctor

# unit-тесты валидатора
python3 -m unittest discover -s scripts/tests -v
```

Валидатор проверяет наличие шагов, роли, статусы, обязательные секции, ID,
поля задач/решений/рисков, доказательства, независимость verify и трассировку.
CI выполняет эти проверки, симуляцию `init` и `schema validate`.
Метрики пилота описаны в `docs/feedback-metrics.md`.

## Ограничения и нюансы

- `openspec init --copilot-cloud` может дописать `githubCopilot` в
  `config.yaml`.
- `openspec update` заменяет только известные встроенные скиллы; кастомные
  каталоги с другими именами сохраняются.
- `openspec update` требует права записи в глобальный
  `~/.config/openspec/config.json`.
- `--tools all --scope project` создаёт много незаигноренных каталогов; не
  используйте его без необходимости.

## Обновление фреймворка

```sh
openspec update
```

Команда обновляет скиллы и не трогает `config.yaml` и `openspec/schemas/`.
После обновления CLI:

1. Проверьте схемы: `openspec schema validate <name>`.
2. Если форк отстал — перефоркайте и перенесите различия.
3. Прогоните `python3 scripts/verify-feedback.py --all` и
   `openspec validate --all`.

## Как сделать репозиторий шаблоном

На GitHub: **Settings → General → Template repository**. История коммитов
шаблона в новый репозиторий не переносится.

## Проверка шаблона

```sh
openspec schema validate <name>   # если схема добавлена
openspec validate --all
openspec doctor
python3 scripts/verify-feedback.py --path examples/feedback --final
```
