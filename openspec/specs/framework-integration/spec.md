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
installed stock OpenSpec version (2.1.1). Документация шаблона (README,
AGENTS.md, SKILL, docs/) обязана описывать только реальные команды: изменения
создаются вручную или схемами, архивация — `openspec archive` с флагом `-y`
для неинтерактивного режима.

#### Scenario: в документации нет несуществующих команд

- **WHEN** текст документации шаблона проверяется на упоминания команд CLI;
- **THEN** не находится команд, отсутствующих в справке установленной версии
  openspec, а архивная инструкция упоминает флаг `-y`.

### Requirement: Совместимость версии CLI проверяется

Project bootstrap SHALL verify the installed OpenSpec CLI version against
the minimum supported one. При инициализации проекта из шаблона выполняется
проверка установленной версии openspec CLI; несовместимая или отсутствующая
версия сообщает пользователю явную ошибку с требуемой версией.

#### Scenario: CLI старше минимума

- **WHEN** установленный `openspec --version` не ниже минимальной
  поддерживаемой версии шаблона;
- **THEN** инициализация продолжается без предупреждений о версии.

#### Scenario: CLI отсутствует или устарел

- **WHEN** openspec CLI не установлен или его версия ниже минимальной;
- **THEN** пользователь получает явное сообщение с фактической и требуемой
  версией, а не молчаливое продолжение.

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
