# gate-freshness Specification

## Purpose

Гарантировать, что завершённая проверка (verify) относится к актуальному
состоянию изменения: гейт verify и архивная проверка отклоняют verify, который
старше отмеченных временем артефактов frame/plan/build.

## Requirements

### Requirement: Verify не старше проверенных артефактов

The validator SHALL reject a completed verification whose `updated` timestamp is
older than the `updated` timestamp of any completed step artifact it verifies
(frame, plan, build). Гейт verify и архивная проверка обязаны отклонять
завершённую проверку, если артефакт предыдущего шага был обновлён позже неё.

#### Scenario: build обновлён после verify

- **WHEN** `20-build.md` имеет `status: complete` и `updated: 2026-11-29T12:00Z`,
  а `30-verify.md` имеет `status: complete` и `updated: 2026-11-29T10:00Z`
- **THEN** `verify-feedback.py --change <c> --gate verify` и `--gate archive`
  завершаются с ошибкой, указывающей, какой артефакт новее проверки

#### Scenario: verify после последней правки

- **WHEN** `updated` в `30-verify.md` не старше `updated` всех завершённых
  артефактов предыдущих шагов
- **THEN** проверка свежести не даёт ошибок

### Requirement: Некорректная метка времени отклоняется

The validator SHALL reject an `updated` value that is not an ISO 8601 date or
date-time. Значение `updated`, не являющееся датой или датой-временем ISO 8601,
считается ошибкой артефакта.

#### Scenario: мусор в updated

- **WHEN** во frontmatter артефакта шага указано `updated: вчера`
- **THEN** валидатор сообщает об ошибке формата `updated`

### Requirement: Отсутствие метки не ломает старые циклы

The validator SHALL treat a missing `updated` as a warning for an active change
and as valid historical data for an archived change. Артефакты без `updated`
не должны давать ошибок: для активного изменения это предупреждение о
невозможности проверить свежесть, для архивного — допустимые исторические
данные.

#### Scenario: активный цикл без updated

- **WHEN** завершённый `30-verify.md` не содержит `updated`
- **THEN** валидатор выдаёт предупреждение и не завершается с ошибкой из-за
  отсутствия метки

#### Scenario: архивный цикл без updated

- **WHEN** `--all --include-archive` проверяет архивное изменение, артефакты
  которого не содержат `updated`
- **THEN** проверка не выдаёт ошибок и предупреждений о свежести
