# Changelog

Все значимые изменения шаблона. Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/),
версии — [Semantic Versioning](https://semver.org/lang/ru/). Текущая версия в `VERSION`.

## [0.4.0] - 2026-11-29

Ужесточение интеграции с коробочным openspec 2.1.1 и устранение дедлока
«шаблоны × валидатор × pre-commit» (GAP-1…5 по итогам E2E-анализа).

Плюс две практики из реального проекта OpenSpec-example: свежесть проверки и
многостадийный verify.

### Fixed

- Дедлок первого шага цикла (GAP-1): свежескопированный шаблон шага
  (плейсхолдеры `iteration: <NN>`, `change: <change>` во frontmatter,
  `status: draft`) больше не даёт лавину ошибок валидатора и не блокирует
  pre-commit — единственное сообщение гейта: «шаг не complete». Проверка
  «задача done без коммита» и сверка author/verifier применяются только к
  завершённым шагам; сверка ID «шаги ↔ ledger» — только к complete-шагам
  (черновики с примерами строк из шаблона не создают фантомных ID).
- `--gate apply` больше не зеленее `--gate frame` (GAP-2): apply прогоняет
  полный гейт frame (валидация артефактов с draft-толерантностью + требование
  complete) перед собственными проверками proposal/specs.
- Сверка `tasks.md` с ledger не пересматривает архивные циклы (GAP-5): их
  чек-листы легитимно детальнее реестра (несколько подзадач на задачу ledger).
- `--gate apply` принимает валидный trivial-waiver без требования `00-frame.md`
  (маршрутизация waiver XOR полный цикл) и проверяет структуру ledger, а не
  только существование файла.
- Frontmatter `change:` артефактов сверяется с именем каталога активного
  изменения: скопированный из другого change цикл больше не проходит гейты.
- Строка таблицы с ID, но пустой описательной колонкой — ошибка в strict-режиме
  и warning в draft; явное «нет» без ID остаётся легальным.
- `iteration` нормализуется: «01» и «1» эквивалентны; шаблоны подсказывают
  формат во frontmatter.
- Независимость verify условна: совпадение author/verifier без описания
  отдельного контекста — ошибка, с описанием — warning (метрика
  self-verifications в отчёте сохраняется).
- Документация больше не ссылается на несуществующие команды `openspec
  propose` / `openspec apply`: создание — `openspec new change <name>`,
  архивация — `openspec archive <change> -y`.
- Шаблоны артефактов: `consumes:` без абсолютных путей (резолв от корня
  изменения, пути переживают архивацию).
- `.githooks/pre-commit` header не ссылается на несуществующий флаг
  `--install-hooks`.

### Added

- Гейт свежести: необязательное поле `updated` (ISO 8601) в frontmatter шагов.
  Гейт verify и архивная проверка падают, если frame/plan/build обновлён позже
  завершённого verify; старые циклы получают предупреждение, архив не
  перепроверяется.
- Многостадийный verify: `x-verify-stages` в `.openspec.yaml` изменения и
  секция «Стадии проверки» в `30-verify.md` (spec/code/security/qa) с
  вердиктами `pass`/`skip`/`fail`; `fail` — блокер, `skip` требует причины,
  отсутствие объявленной стадии — ошибка. Голый `verify_stages` работает как
  алиас, но вызывает предупреждение коробочного `openspec validate`.
- Шаблоны, SKILL, AGENTS, README, `openspec/config.yaml` и
  `docs/feedback-metrics.md` описывают оба механизма; эталонный цикл
  `examples/feedback` их демонстрирует; юнит-тесты AC-1…AC-7.
- `scripts/init_project.py` проверяет версию openspec CLI до `openspec init`
  (минимум 2.1.0): устаревший CLI — error с фактической и требуемой версией,
  нераспарсенный вывод — warning.
- `activate_skills_scope` три-стэйт (already/activated/None): повторный запуск
  без warning и без перезаписи конфига.
- CI: шаг «openspec update must not touch framework» (хэши до/после), шаг
  состояния openspec-* скиллов после init, grep-шаг «нет несуществующих
  команд».
- Контракт поэтапного владения в AGENTS.md, README, SKILL.md и guidance
  `openspec/config.yaml`: артефакты коробочных скиллов — draft, дорабатываются
  на своём шаге; гейт шага проверяет только свой артефакт.
- SKILL.md (GAP-1): шаблон шага копируется только для текущего шага, а не все
  сразу.
- SKILL.md (GAP-3): шаг Plan создаёт/обновляет `tasks.md` — чек-лист
  коробочного OpenSpec (`- [ ] T-001: …`), синхронный с `ledger.md`; его
  читают `openspec archive` и скилл `/openspec-apply-change`.
- `scripts/smoke-gates.sh` + цель `make smoke` + шаг CI (GAP-4): живой smoke
  «свежее изменение + все шаблоны сразу → gate frame / gate apply / --all».
  Unit-регрессии GAP-1/GAP-2 в `scripts/tests/test_verify_feedback.py`.

## [0.3.0] - 2026-11-26

Доработка по итогам E2E-анализа: закрыты разрывы bootstrap, гейты приведены
в соответствие с документацией, а слой фреймворка стал явной обязательной
точкой входа для агента.

### Added

- `AGENTS.md` начинается с «Начальный индекс (START HERE)»: обязательный
  порядок чтения и правило «слой обязателен поверх коробочного OpenSpec».
- Раздел делегирования: каждый шаг — отдельному субагенту с ролью шага, контракт
  передачи (входы, открытые ID, гейт, кому дальше); Verify — другой агент.
- Гейт на каждый шаг: `--gate frame|plan|build|verify|learn`, `--gate apply`,
  `--gate archive` (== `--final`).
- `.githooks/pre-commit` (в git) запускает `verify-feedback.py --all`;
  `init-project.py` ставит `core.hooksPath=.githooks` идемпотентно, в том числе
  в git worktree/submodule.
- Стабильная трассировка критериев по `AC-1`, `AC-2`, … с обратной
  совместимостью по тексту критерия.
- `skip_specs: true` поддержан для waiver и `--gate apply`, задокументирован.
- Явные строки «нет» в таблицах (по описательной колонке) больше не требуют ID.
- Проверка содержательности доказательств Build и формата коммита (SHA/PR).
- Тесты: `--gate archive == --final`, placeholder-строки, `skip_specs`, гейты
  шагов, установка и идемпотентность git-хуков.

### Changed

- `README.md`, `AGENTS.md`, `SKILL.md`, чартеры ролей, `config.yaml`, `Makefile`
  и CI сведены к единой таблице гейтов.
- `openspec/config.yaml` инжектит обязательное чтение индекса и делегирование
  в каждый артефакт, `apply` и `archive`.
- `init-project.sh` — тонкая обёртка над `init_project.py`, который проверяет
  собственный post-condition, а не печатает ложное «done».

### Fixed

- `--gate archive` не может быть мягче `--final` (общая финальная проверка).
- `--gate apply` требует содержательный `proposal.md` и `specs/` или
  `skip_specs: true`, а не только frame.
- `.gitignore` снова держит шаблон delta-only и игнорирует `simtmp/`.
- CI проверяет `core.hooksPath`, снятие игнора и идемпотентность bootstrap.

## [0.2.0] - 2026-11-26

Первые изменения после оценки шаблона как продукта: закрытие обхода процесса,
измеримость и упаковка жизненного цикла.

### Added

- `scripts/feedback-report.py` — отчёт по метрикам цикла: полнота, трассировка
  критериев, воспроизводимость доказательств, самоподтверждение, доля waiver,
  время до verify. Поддерживает текстовый и `--json` вывод.
- `scripts/tests/test_feedback_report.py` — unit-тесты отчёта.
- `Makefile` с `make check` — единая команда для всех проверок.
- `VERSION` и `CHANGELOG.md` — версионирование и история изменений.
- Раздел совместимости в `README.md`: минимальная и проверенная версии OpenSpec
  CLI и Python.

### Changed

- Waiver ужесточён: обязательна ссылка на решение `D-###` со статусом
  `accepted` в `ledger.md`, содержательное основание (`reason`) без заглушек,
  корректная дата. Waiver нельзя совмещать с шагами полного цикла.
- `validate_ledger` возвращает статусы решений и используется для проверки
  waiver.
- README выровнен с фактическим поведением: требуется Python 3.9+ (проверено на
  3.9.6), добавлены отчёт и `make check`.

### Fixed

- Закрыт обход процесса: один файл `waiver.md` больше не отключает проверки
  формы. Waiver проходит собственную строгую проверку и не может
  сосуществовать с артефактами шагов.

## [0.1.0] - 2026-11-25

Начальный шаблон.

### Added

- Единый процесс `feedback-loop` (frame → plan → build → verify → learn) и
  чартеры ролей `product-owner`, `developer`, `tester`.
- Машинный валидатор `scripts/verify-feedback.py`, unit-тесты и CI.
- Эталонный цикл в `examples/feedback/`, метрики пилота, `init-project.sh`.
- `openspec/config.yaml` с контекстом, правилами и операциями.
