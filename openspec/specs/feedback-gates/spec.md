# feedback-gates Specification

## Purpose

Define the machine-checkable gates of the feedback-loop validator: step gates, the pre-apply gate with waiver routing, frontmatter consistency (change name, iteration), ledger structure, and independence of verification.

## Requirements

### Requirement: Apply-гейт принимает валидный waiver

The validator SHALL accept a valid trivial waiver at the `apply` gate without
requiring full-cycle step artifacts. Гейт `apply` не должен требовать
артефакты полного цикла, когда изменение оформлено как trivial с валидным
`feedback/waiver.md` и `skip_specs: true`.

В waiver-режиме шаги цикла не проверяются, поэтому незаполненные (placeholder)
строки `ledger.md` не порождают warning'ов: для trivial-изменения они
допустимы, и шум мешает читать реальные ошибки.

#### Scenario: apply с валидным waiver

- **WHEN** изменение содержит `feedback/waiver.md` со всеми обязательными
  полями, `behavior_change: false`, `skip_specs: true` в `.openspec.yaml` и
  не содержит артефактов шагов;
- **THEN** `verify-feedback.py --change <c> --gate apply` завершается без
  ошибок.

#### Scenario: apply с некорректным waiver

- **WHEN** waiver отсутствует или заполнен не полностью (нет owner, date,
  reason, decision, status: accepted, behavior_change: false);
- **THEN** гейт apply завершается с ошибкой и указанием недостающего поля.

#### Scenario: waiver с placeholder-строками ledger

- **WHEN** waiver валиден, а `ledger.md` содержит только шаблонные строки с
  пустыми описательными колонками;
- **THEN** проверка waiver-режима не выдаёт warning'ов о placeholder-строках.

### Requirement: Идентичность изменения проверяется

The validator SHALL check that every step artifact declares a `change:`
frontmatter value matching the change directory name. Каждый артефакт шага
обязан объявлять в frontmatter `change:`, совпадающий с именем каталога
изменения; несовпадение — ошибка валидации.

#### Scenario: скопированный цикл из другого изменения

- **WHEN** артефакт шага лежит в `openspec/changes/foo/feedback/iter-01/`,
  а его frontmatter содержит `change: bar`;
- **THEN** валидатор сообщает об ошибке несовпадения `change` и имени каталога.

#### Scenario: корректный change

- **WHEN** frontmatter `change:` совпадает с именем каталога изменения во всех
  артефактах шагов;
- **THEN** валидация не выдаёт ошибок по этому критерию.

### Requirement: Строка таблицы без описания — ошибка

The validator SHALL treat a row with an ID and an empty descriptive column as an
unfilled row: an error in strict mode (`--final`, archive check), a warning in
step-gate mode. Явной записью «нет» считается только целая описательная ячейка
(`нет`/`no`/`none`, опционально с названием категории, либо `—`/`–`), но не
фраза, начинающаяся с «Нет».

#### Scenario: строка с ID и пустой задачей

- **WHEN** в таблице «Задачи» присутствует строка с корректным `T-###`, но
  пустой колонкой «Задача»;
- **THEN** при строгой проверке (`--final`) валидатор сообщает об ошибке пустого
  поля, а при гейте шага (draft) — о предупреждении; строка не пропускается
  молча.

#### Scenario: явная запись «нет»

- **WHEN** строка не содержит ID и в описательной колонке указано «нет»;
- **THEN** строка распознаётся как явное отсутствие пунктов и ошибкой не
  считается.

#### Scenario: описание, начинающееся с «Нет»

- **WHEN** в колонке «Задача» указано «Нет теста на пустое имя», а в колонке
  «Риск» — «No retry on timeout», в обоих случаях со своими ID;
- **THEN** обе строки считаются содержательными: валидатор не выдаёт ни ошибки,
  ни предупреждения о пустом описании.

#### Scenario: маркер с названием категории

- **WHEN** в колонке «Риск» указано «нет рисков», а в колонке «Что» —
  «нет входов»;
- **THEN** строки распознаются как явное отсутствие пунктов и ошибкой не
  считаются.

### Requirement: Apply-гейт проверяет структуру реестра

The `apply` gate SHALL validate the structural correctness of `ledger.md`,
not only its existence. Гейт `apply` обязан проверять обязательные секции,
корректные ID и допустимые статусы реестра.

#### Scenario: ledger без обязательных секций

- **WHEN** при гейте apply `ledger.md` существует, но не содержит одной из
  секций «Задачи», «Решения», «Риски» или формат таблицы нарушен;
- **THEN** гейт apply завершается с ошибкой, указывающей секцию.

### Requirement: Независимость проверки не обходится самопредставлением

The validator SHALL require explicit evidence of a separate verification
context when author and verifier are represented by the same string.
Совпадение строк `author` (Build) и `verifier` (Verify) — только нижняя граница
независимости; без описания отдельного контекста шаг verify не завершён.

#### Scenario: тот же агент верифицирует свою сборку

- **WHEN** `author` и `verifier` совпадают и в `30-verify.md` не описано, как
  обеспечена независимость (отдельная сессия/агент/человек);
- **THEN** валидатор требует описать отдельный контекст проверки и без него
  шаг verify не считается завершённым.

### Requirement: Плейсхолдер шаблона не отбраковывает содержательный текст

Text SHALL be an unfilled template placeholder only when the whole value is a
single angle-bracket token; angle brackets inside a sentence SHALL NOT make the
text non-substantive. Текст считается незаполненным шаблоном, только если
значение целиком состоит из одного токена в угловых скобках; угловые скобки
внутри фразы не отбраковывают содержание.

#### Scenario: сравнение в тексте

- **WHEN** в ячейке доказательства указано «retry < 3 s, timeout > 5 s»;
- **THEN** текст признаётся содержательным, даже если в нём несколько пар
  угловых скобок.

#### Scenario: настоящий плейсхолдер

- **WHEN** в тексте остался плейсхолдер `<имя изменения>`;
- **THEN** текст признаётся незаполненным и валидатор требует его заменить.

### Requirement: Гейты не зеленее коробочного контракта изменения

The validator's `plan`, `apply` and `final` checks SHALL NOT be weaker than
the stock CLI contract for a change: a finished plan needs `design.md`, and
implementation needs a non-empty `tasks.md` whose items are all closed before
archiving. Гейты не должны быть мягче коробочного контракта изменения: гейт
`plan` требует существующий `design.md`; гейт `apply` (для не-waiver) —
существующий `tasks.md` хотя бы с одним пунктом; `--final` — `tasks.md` без
незакрытых пунктов.

#### Scenario: гейт plan без design.md

- **WHEN** выполняется `--gate plan`, `10-plan.md` завершён, а `design.md` в
  каталоге изменения отсутствует;
- **THEN** гейт завершается с ошибкой, называющей отсутствующий `design.md`.

#### Scenario: гейт apply без tasks.md

- **WHEN** выполняется `--gate apply` для изменения без waiver, а `tasks.md`
  отсутствует или не содержит ни одного пункта;
- **THEN** гейт завершается с ошибкой, требующей `tasks.md` с задачами.

#### Scenario: финальная проверка с незакрытым tasks.md

- **WHEN** все шаги цикла завершены, но в `tasks.md` остался пункт `- [ ]`;
- **THEN** `--final` и `--gate archive` завершаются с ошибкой о незакрытой
  задаче.

#### Scenario: изменение с выполненными требованиями

- **WHEN** `design.md` есть, `tasks.md` содержит пункты и все они отмечены;
- **THEN** перечисленные проверки не дают ошибок.

### Requirement: Ссылка на коммит проверяется строго

A commit reference SHALL be an abbreviated or full SHA of 7–40 hex digits or a
link to a commit/pull request; arbitrary text that merely contains a hex
substring SHALL NOT be accepted. Ссылка на коммит в завершённой задаче — это
SHA (7–40 hex-символов) или ссылка на commit/PR; произвольный текст с
hex-подстрокой ссылкой на коммит не считается.

#### Scenario: hex-подстрока в тексте

- **WHEN** в колонке «Commit» указано «fixed in cafe1234 build»;
- **THEN** валидатор сообщает, что ссылка должна быть SHA или ссылкой на
  commit/PR.

#### Scenario: корректные формы ссылки

- **WHEN** в колонке «Commit» указано `a1b2c3d` или
  `https://github.com/org/repo/pull/42`;
- **THEN** ссылка принимается без ошибок.

### Requirement: Сообщение consumes различает причину

A stale `consumes:` path SHALL be reported with a reason matching its actual
cause. Предупреждение о неразрешимом пути `consumes:` называет настоящую причину:
ожидаемый артефакт изменения ещё не создан, либо путь в этом изменении не
разрешается вовсе. Архивные циклы не проверяются: их пути — исторические данные.

#### Scenario: файл шага ещё не создан

- **WHEN** артефакт шага ссылается в `consumes:` на `design.md`, которого в
  каталоге изменения ещё нет;
- **THEN** сообщение говорит, что файл ещё не создан, и не утверждает, что путь
  устарел после архива.

#### Scenario: архивный цикл

- **WHEN** проверяются артефакты архивного изменения (`--archived-only`), в
  которых `consumes:` ссылается на пути, устаревшие после архива;
- **THEN** предупреждений о `consumes:` нет: архивный цикл — исторические
  данные, и его пути не перепроверяются.

### Requirement: Store-режим явно не поддерживается

When the project configuration declares a `store:` key, the validator SHALL
fail `--all`, `--final` and `--gate` with an explanation instead of silently
checking repo-local paths; `--path` SHALL keep working. Если
`openspec/config.yaml` (или `config.yml`) объявляет ключ `store:`, команды
`--all`, `--final` и `--gate` завершаются ошибкой с объяснением, что
валидатор ищет только repo-local `openspec/changes`, вместо молчаливой
проверки не тех путей; проверка по `--path` продолжает работать.

#### Scenario: store в конфигурации проекта

- **WHEN** `openspec/config.yaml` содержит `store: my-store`, а запускается
  `verify-feedback.py --all`;
- **THEN** команда завершается ошибкой с объяснением ограничения и не проверяет
  repo-local изменения.

#### Scenario: явный путь в store-проекте

- **WHEN** в том же проекте запускается `verify-feedback.py --path <dir>`;
- **THEN** проверка выполняется по указанному пути без ошибки о store-режиме.
