# feedback-gates Specification

## Purpose

Define the machine-checkable gates of the feedback-loop validator: step gates, the pre-apply gate with waiver routing, frontmatter consistency (change name, iteration), ledger structure, and independence of verification.

## Requirements

### Requirement: Apply-гейт принимает валидный waiver

The validator SHALL accept a valid trivial waiver at the `apply` gate without
requiring full-cycle step artifacts. Гейт `apply` не должен требовать
артефакты полного цикла, когда изменение оформлено как trivial с валидным
`feedback/waiver.md` и `skip_specs: true`.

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

The validator SHALL treat a table row with an ID but an empty descriptive
column as a strict-mode error (and a draft-mode warning), not as an explicit
"none" row. Строка таблицы реестра или артефакта, содержащая ID, но с пустой
описательной колонкой, трактуется как незаполненная строка: в строгом режиме
(`--final` / архивная проверка) — ошибка, в режиме гейта шага (draft, цикл ещё
идёт) — предупреждение; явная запись «нет» без ID ошибкой не считается
в любом режиме.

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
