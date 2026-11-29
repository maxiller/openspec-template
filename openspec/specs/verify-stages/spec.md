# verify-stages Specification

## Purpose

Дать изменению возможность объявить многостадийную проверку
(`spec`/`code`/`security`/`qa`) и машинно проверять полноту стадий, их
вердикты и обоснованность skip.

## Requirements

### Requirement: Объявленные стадии проверки обязательны

When a change declares `verify_stages` in `.openspec.yaml`, the completed
`30-verify.md` SHALL contain a `## Стадии проверки` table with exactly one row
per declared stage. Если изменение объявило `verify_stages`, завершённый
`30-verify.md` обязан содержать секцию «Стадии проверки» с ровно одной строкой
на каждую объявленную стадию.

#### Scenario: пропущена объявленная стадия

- **WHEN** `.openspec.yaml` объявляет стадии `spec`, `code`, `security`, `qa`,
  а таблица содержит только `spec` и `qa`
- **THEN** гейт verify сообщает об отсутствующих стадиях `code` и `security`

#### Scenario: дубликат стадии

- **WHEN** стадия `qa` указана в таблице дважды
- **THEN** гейт verify сообщает о дубликате стадии

### Requirement: Вердикт стадии проверяется

The validator SHALL accept only `pass`, `skip` or `fail` as a stage verdict and
SHALL require substantive evidence for `pass` and a substantive reason for
`skip`. Допустимы только вердикты `pass`, `skip`, `fail`; `fail` — ошибка,
`skip` без содержательного обоснования — ошибка, `pass` без доказательства —
ошибка.

#### Scenario: стадия провалена

- **WHEN** стадия `security` имеет вердикт `fail`
- **THEN** гейт verify завершается с ошибкой, называющей стадию

#### Scenario: skip без причины

- **WHEN** стадия `qa` имеет вердикт `skip` и пустое или заглушечное
  доказательство
- **THEN** гейт verify требует обосновать skip

#### Scenario: pass без доказательства

- **WHEN** стадия `spec` имеет вердикт `pass` и пустое доказательство
- **THEN** гейт verify требует указать доказательство

### Requirement: Стадии необязательны для проекта без объявления

When a change does not declare `verify_stages`, the stage section SHALL be
optional; if present, its rows are validated by the same verdict rules. Если
изменение не объявило стадии, секция «Стадии проверки» необязательна; при
наличии её строки проверяются по тем же правилам вердиктов (наличие всех
стадий не требуется).

#### Scenario: проект без стадий

- **WHEN** `.openspec.yaml` не содержит `verify_stages`, а `30-verify.md` не
  содержит секцию «Стадии проверки»
- **THEN** гейт verify не требует стадий

#### Scenario: лишняя стадия

- **WHEN** изменение объявило стадии `spec` и `qa`, а таблица дополнительно
  содержит `code`
- **THEN** валидатор выдаёт предупреждение о стадии вне объявленного списка,
  но не ошибку
