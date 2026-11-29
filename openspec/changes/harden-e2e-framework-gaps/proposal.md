# Proposal

## Why

E2E-анализ шаблона (инициализация нового проекта из репозитория, полный цикл
пройденный агентом без подсказок, архивация) показал 14 разрывов: гейты
формально проходят, а фреймворк при этом молча не делает того, что обещает
документация. Каждый разрыв воспроизводится одной командой, поэтому «на глаз»
он не виден — зелёные `make check` и валидатор создают ложное чувство
безопасности.

Доказательства (получены при прогоне E2E-сценария на openspec 2.1.1):

- **F1. Guidance из `openspec/config.yaml` не доходит до CLI.** `openspec new
  change` печатает в stderr `Guidance for operation 'apply' must be an array of
  strings, ignoring this operation's guidance` (и то же для `archive`), а
  `openspec instructions apply --json` не содержит `operationGuidance`: все 7
  записей apply и 4 записи archive молча отброшены. Причина — plain scalar с
  `": "` внутри (в т.ч. от переноса длинных строк), который YAML-парсер CLI
  читает как mapping.
- **F2. `is_placeholder` ложно срабатывает на «Нет …»/«No …».**
  `re.match(r"^(нет|no|none)\b", text)`
  (`scripts/verify-feedback.py:313`) считает none-строкой любую фразу,
  начинающуюся с «Нет», поэтому содержательная задача «Нет теста на пустое
  имя» превращается в пустую строку таблицы: в строгом режиме — ошибка, в
  гейте — warning, и валидатор теряет задачу.
- **F3. `make check` зелёный при падении `openspec validate`.** В `Makefile`
  цель `openspec` склеена через `;`, статус выхода берётся от последней
  команды (`openspec doctor`), поэтому падение валидации не роняет проверку.
- **F4. Гейт archive обходится.** Инструкции предписывают `openspec archive -y`,
  то есть любой агент может заархивировать изменение без `--gate archive` и без
  `--final`: машинный замок цикла не является обязательным шагом.
- **F5. Гейты зеленее коробочного CLI.** `design.md` и `tasks.md` нигде не
  обязательны: изменение без плана и без списка задач проходит `--gate apply`,
  а `--final` не замечает незакрытый `tasks.md`.
- **F6. Шаблон поставляет свои спеки и архив в новые проекты.** Под `openspec/`
  в шаблоне 33 отслеживаемых файла; `scripts/init-project.sh` удаляет
  template-only ignore-блок, и спеки фреймворка (`feedback-gates`,
  `framework-integration`, …) вместе с архивом изменений становятся частью
  нового проекта, хотя к нему не относятся.
- **F7. Диапазон версий CLI не проверен.** `README` ставит `@latest` (сейчас
  2.2.0), CI пинит 2.1.1 — заявленная совместимость не покрыта ни одной
  проверкой.
- **F8. Проектная установка CLI не обнаруживается.** `find_openspec()` =
  `shutil.which`, поэтому проект с CLI в `devDependencies` получает «CLI not
  found», а `make check` вообще пропускает проверки молча.
- **F9. `is_substantive` отвергает любой текст с угловыми скобками.** Сравнение
  вида «retry меньше 3 s» или HTML-фрагмент в докстринге считаются
  незаполненным шаблоном.
- **F10. Нет процедуры intake.** Путь «пустой проект → заведённое изменение»
  описан фрагментами (AGENTS, SKILL, чартеры), и агент может начать с `design`
  или пропустить дельту спек.
- **F11. Заголовки proposal не зафиксированы.** `openspec instructions
  proposal` требует `## Why` и `## What Changes`, но ни `config.yaml`, ни чартер
  product-owner этого не требуют — proposal произвольной формы проходит гейт
  apply.
- **F12. Сообщение `consumes` вводит в заблуждение.** Валидатор пишет
  «пути устаревают после архива» и для файла, который ещё не создан.
- **F13. Store-режим не поддерживается.** `openspec` умеет `--store`, валидатор
  ищет только repo-local `openspec/changes`: в store-проекте `--all`/`--final`
  молча проверяют не то (или ничего).
- **F14. Мелочи, которые обесценивают проверки.** `is_commit_ref` принимает
  произвольный текст с hex-подстрокой; `SKIP_FEEDBACK_HOOK=1` обещает «audited
  in the ledger», хотя записи нет; в waiver-режиме ledger шумит warning'ами о
  placeholder-строках, которые для trivial-изменения нормальны.

Почему сейчас: шаблон позиционируется как рабочий каркас для агентов, а не как
демо. Пока эти разрывы открыты, первый же E2E-прогон в новом проекте повторяет
их все — дешевле закрыть их в шаблоне один раз.

## What Changes

1. **F1. Guidance действительно инжектится.** Все элементы `guidance` операций
   `apply`/`archive` в `openspec/config.yaml` закавычены; новый
   `scripts/check-config-injection.sh` проверяет, что stderr CLI пуст и
   `openspec instructions apply --json` содержит все записи `operationGuidance`
   (7 для `apply`, 4 для `archive`); скрипт входит в `make check` и CI.
2. **F2. Маркер отсутствия — ячейка целиком.** «Нет пунктов» = ячейка ровно
   `нет|no|none` (опционально с названием категории: задач/решений/рисков/
   входов/пунктов/items/entries) или `—`/`–`; начинающиеся с «Нет» описания —
   содержательный текст. Покрывается unit-тестами, в т.ч. на «Нет теста на
   пустое имя» и «No retry on timeout».
3. **F3. `make check` не скрывает падение CLI.** Цель `openspec` в `Makefile`
   останавливается на первой ошибке (`set -e`/`&&`) и вызывает
   `openspec validate --all --strict`.
4. **F4. Архивация только через гейт.** Новый `scripts/archive-change.sh` с
   аргументом — именем изменения: `--gate archive` → `openspec archive` → `--all
   --include-archive --final`. Команда архивации во всех инструкциях
   (`AGENTS.md`, `SKILL.md`, `README.md`, `openspec/config.yaml`, чартеры)
   заменяется на этот скрипт; `--all --include-archive --final` добавляется в
   `make check` и CI.
5. **F5. Гейты не зеленее коробочного CLI.** `--gate plan` требует
   `design.md`; `--gate apply` (для не-waiver) — существующий `tasks.md` хотя бы
   с одним пунктом; `--final` — `tasks.md` без незакрытых пунктов.
6. **F6. Новый проект получает чистый `openspec/`.** Артефакты фреймворка
   остаются версионируемыми в шаблоне (dogfooding и CI), но
   `scripts/init_project.py` при инициализации удаляет всё содержимое
   `openspec/specs/` кроме `.gitkeep` и `openspec/changes/` кроме
   `archive/.gitkeep`, сохраняя каталоги; флаг `--keep-template-artifacts`
   отключает очистку, печатается отчёт, очистка идемпотентна. Template-only
   блок и `.gitignore` не меняются; README формулировка заменяется на «удаляются
   при `init-project.sh` в новом проекте»; CI проверяет, что после init под
   `openspec/` остались только `.gitkeep`.
7. **F7. Проверенный диапазон версий.** Блокирующая матрица CI `2.1.1` +
   `2.2.0`, отдельный advisory job на `@latest` с `continue-on-error: true` и
   комментарием; README заявляет проверенный диапазон 2.1.x–2.2.x.
8. **F8. Проектная установка CLI находится.** Резолв `node_modules/.bin/openspec`
   и `npx --no-install openspec` в `scripts/init_project.py` и в `Makefile`;
   при полном отсутствии CLI `make check` падает с внятным сообщением, а не
   пропускает проверки; исключение — явная переменная
   `ALLOW_MISSING_OPENSPEC=1`.
9. **F9. Плейсхолдер распознаётся по шаблону.** `is_substantive` проверяет
   только шаблонный плейсхолдер (угловые скобки с коротким содержимым), поэтому
   угловые скобки вне плейсхолдера — обычный текст; добавлены тесты на знаки
   сравнения в содержательной фразе.
10. **F10. Intake-процедура.** Секция `## Intake` в `.agents/skills/feedback-loop/
    SKILL.md` (4 шага: `openspec new change` → proposal (PO) → дельта specs (PO)
    → `--gate frame`) и строка Intake в таблице шагов `AGENTS.md`.
11. **F11. Заголовки proposal зафиксированы.** Правило в `config.yaml`
    `rules.proposal` об обязательных `## Why` и `## What Changes` и упоминание в
    чартере `.agents/agents/product-owner.md`.
12. **F12. Понятные сообщения `consumes`.** Два разных текста: «файл ещё не
    создан» и «путь не разрешается в архивном цикле».
13. **F13. Store-режим ограничен явно.** Если `openspec/config.yaml` (или
    `config.yml`) содержит ключ `store:`, команды `--all`, `--final`, `--gate`
    завершаются ошибкой с объяснением (валидатор ищет только repo-local
    `openspec/changes`); `--path` работает; ограничение описано в `README`.
14. **F14. Мелочи.** `is_commit_ref` принимает только SHA/ссылку на commit/PR, а
    не произвольный текст с hex-подстрокой; сообщение `SKIP_FEEDBACK_HOOK=1` не
    обещает запись в ledger; в waiver-режиме placeholder-строки ledger не
    порождают warning'ов.
15. **Версионирование.** `VERSION` 0.4.0 → 0.5.0 и запись в `CHANGELOG.md`:
    изменение поведения валидатора — минимум minor.

## Capabilities

### New Capabilities

Нет: изменение закрывает разрывы существующего поведения фреймворка, новых
capability не вводится.

### Modified Capabilities

- `feedback-gates`: определения маркера отсутствия и плейсхолдера шаблона,
  строгость ссылки на коммит, требования гейтов `plan`/`apply`/`final` к
  `design.md`/`tasks.md`, тексты `consumes`, явный отказ от store-режима и
  waiver-режим без placeholder-шума.
- `framework-integration`: инъекция `guidance` в CLI и её машинная проверка,
  непрозрачность падения CLI в `make check`, резолв проектной установки CLI,
  обязательная архивация через гейт, проверенный диапазон версий CLI, процедура
  intake и обязательные заголовки proposal.
- `bootstrap-idempotency`: очистка артефактов шаблона при инициализации нового
  проекта, флаг `--keep-template-artifacts`, идемпотентность очистки и её
  проверка в CI.

## Impact

- Код и скрипты: `scripts/verify-feedback.py`, `scripts/init_project.py`,
  `scripts/tests/`, новый `scripts/check-config-injection.sh`, новый
  `scripts/archive-change.sh`, `Makefile`.
- Документация и конфигурация: `AGENTS.md`, `README.md`, `CONTRIBUTING.md`,
  `.agents/skills/feedback-loop/SKILL.md` (+ шаблоны, если требуется),
  `.agents/agents/`, `openspec/config.yaml`, `docs/`, `CHANGELOG.md`, `VERSION`.
- CI: `.github/workflows/validate.yml` — матрица версий CLI, advisory job,
  проверка инъекции guidance, архивная проверка в общем прогоне, проверка
  чистого `openspec/` после init.
- Поведение, видимое пользователю: гейты становятся строже (можно получить
  новую ошибку на неполном изменении), `make check` падает без CLI, `init` нового
  проекта больше не приносит спеки шаблона. Все три изменения — намеренные и
  документируются в CHANGELOG.
- Миграция для текущих пользователей шаблона: незавершённые изменения без
  `design.md`/`tasks.md` придётся дополнить; повторная инициализация живого
  проекта требует `--keep-template-artifacts`.
