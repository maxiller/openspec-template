# bootstrap-idempotency Specification

## Purpose

Define the idempotent bootstrap of a generated project from this template: versioned OpenSpec CLI compatibility check, repeatable init without false warnings, and predictable state of generated skills and git hooks.

## Requirements

### Requirement: Повторная инициализация без ложных предупреждений

Repeated bootstrap runs SHALL produce no false warnings on a correctly
configured project. Повторный запуск инициализации проекта (включая активацию
`skillsScope: project`) не должен выдавать предупреждений об ошибках в
корректно сконфигурированном проекте; очистка артефактов шаблона при повторном
запуске завершается успешно и не меняет исход, уже достигнутый первым запуском.

#### Scenario: skillsScope уже активен

- **WHEN** инициализация запускается повторно и `openspec/config.yaml` уже
  содержит активную строку `skillsScope: project`;
- **THEN** шаг завершается успешно без warning о невозможности активации.

#### Scenario: повторный запуск инициализации

- **WHEN** `scripts/init-project.sh` выполняется второй раз на уже
  инициализированном проекте;
- **THEN** он завершается успешно, не изменяя конфигурацию хуков и не
  выводя предупреждений об ошибках.

#### Scenario: повторная очистка идемпотентна

- **WHEN** инициализация запускается дважды подряд без флага
  `--keep-template-artifacts`;
- **THEN** второй запуск завершается успешно, а состояние `openspec/specs/` и
  `openspec/changes/` после него такое же, как после первого.

### Requirement: Версионирование сгенерированных скиллов соответствует README

After template-only ignore-block removal, the generated project's openspec-*
skills state SHALL match what README documents, verified by CI. После
удаления template-only ignore-блока в сгенерированном проекте коробочные
openspec-* скиллы управляются версионируемым состоянием проекта согласно
README; поведение после инициализации не расходится с документацией.

#### Scenario: скиллы после инициализации

- **WHEN** проект инициализирован из шаблона и template-only ignore-блок
  удалён;
- **THEN** итоговое состояние git в части openspec-* скиллов соответствует
  заявленному в README шаблона, и CI это проверяет.

### Requirement: Скаффолдинг изменения надёжнее ручного копирования

The template SHALL provide a scaffolding helper for change + feedback/iter-NN
directories with zero-padded numbering. Шаблон предоставляет хелпер создания
структуры change + feedback/iter-NN (номерация с ведущими нулями), чтобы
агенты не создавали `iter-1` вместо `iter-01` и не копировали файлы вручную.

#### Scenario: создание нового изменения хелпером

- **WHEN** агент запускает хелпер создания изменения с именем `<change>`;
- **THEN** создаются `openspec/changes/<change>/feedback/iter-01/` с
  корректно заполненными frontmatter (`change:`, `iteration`) и
  `feedback/ledger.md` из шаблона.

### Requirement: Шаблоны артефактов без абсолютных путей consumes

Step artifact templates SHALL NOT contain change-directory-absolute
`consumes:` paths. Шаблоны артефактов цикла не содержат путей, привязанных к
конкретному каталогу изменения, чтобы гейты не выдавали устаревших
предупреждений.

#### Scenario: гейт на шаблонных consumes

- **WHEN** артефакт шага создаётся из шаблона без правки `consumes:`;
- **THEN** валидатор не выдаёт предупреждений об отсутствующих файлах путей.

### Requirement: Справка скриптов соответствует их флагам

Script docstrings and help output SHALL reference only flags and commands that
actually exist. Строки документации и справка (`--help`, docstring) скриптов
шаблона описывают только реально существующие флаги и команды.

#### Scenario: упомянутый флаг существует

- **WHEN** docstring скрипта ссылается на флаг или команду;
- **THEN** эта опция существует в справке самого скрипта.

### Requirement: Инициализация нового проекта не приносит артефакты шаблона

Project initialization SHALL remove the template's own specs, changes and
archived changes from the new project, keeping the directories. Инициализация
нового проекта удаляет собственные спеки и изменения шаблона: всё содержимое
`openspec/specs/` кроме `.gitkeep` и `openspec/changes/` кроме
`archive/.gitkeep`; сами каталоги сохраняются, чтобы проект сразу имел
предсказуемую структуру. Артефакты фреймворка остаются в репозитории шаблона
(нужны для dogfooding и CI).

#### Scenario: чистый `openspec/` после инициализации

- **WHEN** новый проект инициализирован из шаблона скриптом
  `scripts/init-project.sh` без дополнительных флагов;
- **THEN** под `openspec/` нет ни одного файла, кроме `.gitkeep` в `specs/` и
  `changes/` и `archive/.gitkeep` в `changes/archive/`, и все эти каталоги
  остались на месте.

#### Scenario: явный отказ от очистки

- **WHEN** инициализация запущена с флагом `--keep-template-artifacts`;
- **THEN** спеки и изменения шаблона сохраняются в проекте, а отчёт
  инициализации говорит, что очистка отключена.

#### Scenario: отчёт об очистке

- **WHEN** очистка выполняется;
- **THEN** инициализация печатает, сколько файлов и каталогов удалено, чтобы
  результат был виден без ручной проверки `openspec/`.

#### Scenario: проверка в CI

- **WHEN** CI выполняет сценарий инициализации нового проекта;
- **THEN** job падает, если после инициализации под `openspec/` остались файлы,
  кроме `.gitkeep`.
