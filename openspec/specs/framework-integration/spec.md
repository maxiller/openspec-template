# framework-integration Specification

## Purpose

Define how the feedback-loop layer integrates with the stock OpenSpec CLI without overriding it: staged artifact ownership, real commands of the target CLI version, and the contract for passing work between steps so an agent working on any tool gets a predictable, stable cycle.

## Requirements

### Requirement: Поэтапное владение артефактами

The framework SHALL layer staged artifact ownership on top of stock
OpenSpec mechanics without forbidding them: `proposal.md` and `specs/` are
owned by the Frame step (product-owner), `design.md` and `tasks.md` — by the
Plan step (developer); stock-generated artifacts count as draft, and a step
gate checks completeness only of its own artifacts.

#### Scenario: изменение начато через /openspec-propose

- **WHEN** агент создал изменение коробочным скиллом (например,
  `/openspec-propose`) и все артефакты — proposal, specs, design, tasks —
  сгенерированы одновременно;
- **THEN** процесс feedback-loop продолжает работать без запрета коробочной
  механики: Frame дорабатывает proposal/specs, Plan дорабатывает
  design/tasks.

#### Scenario: гейт шага не требует чужих артефактов

- **WHEN** выполняется гейт frame при существующих draft-артефактах Plan;
- **THEN** гейт оценивает только полноту frame-артефакта и не отклоняет
  изменение из-за статуса draft у design/tasks.

### Requirement: Документация соответствует реальным командам CLI

The template documentation SHALL reference only commands that exist in the
supported stock OpenSpec versions (2.1.x–2.2.x), and SHALL describe archiving
as a gated procedure. Документация шаблона (README, AGENTS.md, SKILL, docs/)
обязана описывать только реальные команды поддерживаемых версий CLI
(2.1.x–2.2.x); архивация описывается как `scripts/archive-change.sh <change>`,
который сам вызывает `openspec archive <change> -y` после гейта.

#### Scenario: в документации нет несуществующих команд

- **WHEN** текст документации шаблона проверяется на упоминания команд CLI;
- **THEN** не находится команд, отсутствующих в справке поддерживаемых версий
  openspec, а архивная инструкция ссылается на `scripts/archive-change.sh`.

#### Scenario: ручная архивация не предписана

- **WHEN** инструкции любого шага (AGENTS.md, SKILL.md, README.md,
  `openspec/config.yaml`, чартеры ролей) описывают завершение изменения;
- **THEN** в них нет предписания выполнить `openspec archive` напрямую, минуя
  гейт archive.

### Requirement: Совместимость версии CLI проверяется

Project bootstrap SHALL verify the installed OpenSpec CLI version against the
supported range, and SHALL find a project-local installation. При инициализации
проекта из шаблона выполняется проверка установленной версии openspec CLI;
несовместимая или отсутствующая версия сообщает пользователю явную ошибку с
требуемой версией. CLI ищется не только в `PATH`, но и в проектной установке
(`node_modules/.bin/openspec`, `npx --no-install openspec`).

#### Scenario: CLI старше минимума

- **WHEN** установленный `openspec --version` не ниже минимальной
  поддерживаемой версии шаблона;
- **THEN** инициализация продолжается без предупреждений о версии.

#### Scenario: CLI отсутствует или устарел

- **WHEN** openspec CLI не установлен или его версия ниже минимальной;
- **THEN** пользователь получает явное сообщение с фактической и требуемой
  версией, а не молчаливое продолжение.

#### Scenario: CLI установлен как devDependency

- **WHEN** глобального openspec в `PATH` нет, а CLI установлен в проект и
  доступен как `node_modules/.bin/openspec`;
- **THEN** инициализация и проверки шаблона находят его и выполняются, а не
  сообщают «CLI not found».

### Requirement: Слой фреймворка защищён от обновлений коробки

CI SHALL verify that `openspec update` does not modify or delete the custom
feedback-loop skill or other custom framework files. CI проверяет, что
`openspec update` не изменяет и не удаляет кастомный скилл feedback-loop и
остальные кастомные файлы фреймворка.

#### Scenario: openspec update в CI

- **WHEN** в CI выполняется `openspec update` на проекте, инициализированном
  из шаблона;
- **THEN** job завершается успешно, только если файлы
  `.agents/skills/feedback-loop/` остались без изменений.

### Requirement: E2E-сценарий жизненного цикла покрыт CI

CI SHALL include a human-free end-to-end lifecycle scenario: template
bootstrap, change creation, full feedback-loop, and archive. CI содержит
end-to-end сценарий: инициализация проекта из шаблона, создание изменения,
полный цикл feedback-loop и архивация; сценарий проходит без участия
человека.

#### Scenario: полный цикл в CI

- **WHEN** запускается E2E-джоба;
- **THEN** она создаёт проект из шаблона, проводит изменение по шагам
  frame → plan → build → verify → learn, архивирует его и завершается
  успешно.

### Requirement: Guidance конфигурации действительно инжектится

The project configuration SHALL be written so the stock CLI consumes it, and a
repository check SHALL prove it. Guidance операций `apply` и `archive` в
`openspec/config.yaml` записывается так, чтобы CLI действительно включал её в
вывод `openspec instructions`, и отдельная проверка репозитория это
доказывает: stderr CLI пуст, а `operationGuidance` содержит все записи.

#### Scenario: проверка инъекции guidance

- **WHEN** запускается `scripts/check-config-injection.sh` на текущем
  `openspec/config.yaml`;
- **THEN** stderr `openspec instructions` пуст, а число записей
  `operationGuidance` совпадает с числом объявленных в конфигурации для каждой
  операции (`apply` и `archive`), и ни одна не потеряна.

#### Scenario: guidance отброшена парсером

- **WHEN** элемент `guidance` записан незакавыченным скаляром с `": "` внутри и
  CLI печатает `must be an array of strings, ignoring this operation's
  guidance`;
- **THEN** проверка завершается с ошибкой, называющей операцию.

#### Scenario: проверка входит в общий прогон

- **WHEN** выполняются `make check` и CI-джоба валидации;
- **THEN** проверка инъекции guidance запускается и её падение валит прогон.

### Requirement: Падение проверок CLI не скрывается

Repository checks SHALL fail when the OpenSpec CLI reports an error, and SHALL
fail loudly when the CLI is missing, unless the maintainer explicitly opts
out. Общий прогон `make check` обязан падать, если `openspec validate` или
`openspec doctor` вернули ненулевой статус, и обязан падать с внятным
сообщением, если CLI не найден; молчаливый пропуск проверок недопустим
(opt-out только через явную переменную `ALLOW_MISSING_OPENSPEC=1`).

#### Scenario: падение validate

- **WHEN** `openspec validate --all --strict` возвращает ненулевой статус, а
  `openspec doctor` — нулевой;
- **THEN** цель `openspec` (и `make check`) завершается с ненулевым статусом.

#### Scenario: CLI отсутствует

- **WHEN** `make check` запускается в окружении без openspec CLI;
- **THEN** прогон падает с сообщением, как установить CLI или разрешить пропуск
  через `ALLOW_MISSING_OPENSPEC=1`, и не сообщает об успехе.

### Requirement: Архивация проходит через гейт

Archiving SHALL be performed by a single gated helper, so an archived change
always passed the archive gate and a post-archive check. Архивация выполняется
единым хелпером, который сначала проходит гейт archive, затем вызывает
`openspec archive -y`, а после архивации проверяет все изменения вместе с
архивом в финальном режиме.

#### Scenario: успешная архивация через хелпер

- **WHEN** `scripts/archive-change.sh <change>` запускается для изменения,
  которое прошло все шаги цикла;
- **THEN** скрипт по очереди выполняет `--gate archive`, `openspec archive
  <change> -y` и `--all --include-archive --final`, и завершается успешно.

#### Scenario: архивация изменения без пройденного цикла

- **WHEN** `scripts/archive-change.sh <change>` запускается для незавершённого
  изменения;
- **THEN** скрипт останавливается на гейте archive и не вызывает
  `openspec archive`: незакрытое изменение в архив не попадает.

#### Scenario: архив в общем прогоне

- **WHEN** выполняются `make check` и CI-джоба валидации;
- **THEN** в них есть проверка `--all --include-archive --final`, так что
  архивные циклы тоже валидируются.

### Requirement: Проверенный диапазон версий CLI покрыт CI

The CI SHALL declare the range of supported OpenSpec CLI versions and verify
it, separate from an advisory latest-version probe. CI объявляет диапазон
поддерживаемых версий openspec и проверяет его: блокирующие job'ы на
проверенных версиях и отдельный advisory job на `@latest`, падение которого
не блокирует merge, но видно в отчёте; README называет тот же диапазон.

#### Scenario: блокирующие версии

- **WHEN** CI запускается на Pull Request;
- **THEN** валидация выполняется на openspec `2.1.1` и `2.2.0`, и падение любой
  из этих job'ов блокирует merge.

#### Scenario: advisory проба latest

- **WHEN** вышла новая версия openspec `@latest` и CI её устанавливает;
- **THEN** job помечен как неблокирующий (`continue-on-error: true`) с
  комментарием о причине, а README называет проверенный диапазон 2.1.x–2.2.x.

### Requirement: Процедура intake зафиксирована

Starting a new change SHALL be a documented, ordered procedure owned by the
product owner. Начало нового изменения — документированная последовательность
шагов, за которую отвечает product-owner: создание изменения, proposal, дельта
спек, гейт frame.

#### Scenario: пустой проект и новая задача

- **WHEN** агент начинает новое изменение по документации шаблона;
- **THEN** он находит секцию `Intake` в `.agents/skills/feedback-loop/SKILL.md`
  с шагами `openspec new change <name>` → proposal (product-owner) → дельта
  `specs/<capability>/spec.md` (product-owner) →
  `verify-feedback.py --change <name> --gate frame`, а таблица шагов
  `AGENTS.md` содержит строку Intake с теми же шагами и ролью.

### Requirement: Заголовки proposal зафиксированы

A proposal SHALL follow the stock artifact headings for the problem and the
change, and this SHALL be recorded in project rules and the product-owner
charter. Proposal обязан содержать заголовки коробочного шаблона «Why» и «What
Changes»; требование зафиксировано в правилах проекта, чтобы proposal
произвольной формы не проходил гейт по невнимательности.

#### Scenario: правило в конфигурации проекта

- **WHEN** читается `openspec/config.yaml`;
- **THEN** блок `rules.proposal` требует разделы «Why» и «What Changes», а
  `.agents/agents/product-owner.md` называет их в зоне ответственности и DoD
  для proposal.

#### Scenario: proposal без обязательного раздела

- **WHEN** в proposal отсутствует раздел «What Changes»;
- **THEN** ревью шага frame возвращает артефакт на доработку, ссылаясь на
  правило `rules.proposal`.

### Requirement: Релиз отражает изменение поведения

A release SHALL record a behavior change in the version and the changelog.
Каждое изменение поведения валидатора, инициализации или CI сопровождается
новой версией по SemVer (минимум minor) и записью в `CHANGELOG.md` с
миграционными заметками для тех, кому это ломает привычный цикл.

#### Scenario: согласованность версии и журнала

- **WHEN** изменение меняет поведение валидатора или инициализации;
- **THEN** `VERSION` содержит новую версию по SemVer, а `CHANGELOG.md` описывает
  изменение и его миграцию.
