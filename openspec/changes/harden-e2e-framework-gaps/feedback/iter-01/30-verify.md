---
step: verify
iteration: 1
change: harden-e2e-framework-gaps
role: tester
verifier: Tester-Agent
independent: true
status: complete
updated: 2026-11-29T21:04Z
consumes:
  - feedback/iter-01/20-build.md
  - feedback/iter-01/00-frame.md
  - feedback/ledger.md
  - specs/
produces: iter-01/30-verify.md
next: 40-learn.md
---

# Verify: harden-e2e-framework-gaps

## Независимость проверки

- [x] Верификатор не участвовал в Build этого изменения.
- Верификатор: Tester-Agent (роль `tester`), отдельный агент с чистым контекстом.
- Автор Build: Developer-Agent (три прохода: e67610d, ec56023, e436e49).
- Как обеспечена независимость: отдельный агент с чистым контекстом получил только артефакты (proposal, дельты спек, design, tasks, 00-frame, 10-plan, 20-build, ledger) и проверяет каждый AC собственным прогоном в этом рабочем дереве и во временных клонах. Все три прохода выполнены одним верификатором по прямой установке D-013; каждый Build-коммит проверялся с нуля, и расхождения фиксировались задачами (первый проход — T-018…T-023, второй — T-024…T-026).

## Стадии проверки

`x-verify-stages` в `.openspec.yaml` изменения не объявлен, поэтому стадии не
проверялись.

| Стадия | Роль | Вердикт | Доказательство |
| --- | --- | --- | --- |
| — | Нет | — | — |

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 … T-016 | задачи первого прохода Build | перепроверены прогоном; все AC-1…AC-15 подтверждены |
| T-017 | независимая проверка AC-1…AC-15 | выполняется этой работой; третий проход — по D-013 |
| T-018 … T-023 | дефекты первого прохода | закрыты в ec56023 и перепроверены во втором проходе |
| T-024 … T-026 | неблокирующие замечания второго прохода | закрыты в e436e49 и перепроверены здесь (см. трассировку и «Проверенные риски») |
| D-001 | артефакты шаблона удаляет init | очистка только в свежем клоне; остаточная цена — R-009 |
| D-003 | гейты требуют `design.md` и `tasks.md` | проверено тремя негативами F5 |
| D-005 | инъекция guidance проверяется скриптом | статический скан и сверка `operationGuidance`; переотступ не валит |
| D-006 | падение без CLI, opt-out переменной | проверено в `PATH` без CLI и с `ALLOW_MISSING_OPENSPEC=1` |
| D-008 | узкие правила распознавания F2/F9 | F2 и F9 подтверждены на границах, включая 120/121 |
| D-013 | отложить релиз и перепроверить тем же верификатором | исполнено дважды; итог — D-014 |

## Трассировка критериев

Все команды выполнялись в этом рабочем дереве и во временных клонах вне
репозитория (`/tmp/v3/*`); код фреймворка не изменялся.

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | проверка инъекции guidance | `sh scripts/check-config-injection.sh`; подсчёт объявленных записей против `openspec instructions apply/archive --json`; stderr `openspec new change` | pass | объявлено apply 7 / archive 5, применено 7 / 5, stderr пуст; «ignoring this operation's guidance» не печатается. Требование формулирует «столько, сколько объявлено» — расхождения больше нет |
| AC-2 | описание, начинающееся с «Нет» | `is_placeholder` на границах; `--gate frame` с `T-001` = «Нет теста на пустое имя», затем «нет», затем «— см. T-002» | pass | «Нет теста на пустое имя», «No retry on timeout», «Нет задач и решений» — текст, гейт `OK`; «нет» с ID → «ID без описания»; «— см. T-002» — текст; «—», «–», «нет задач», «нет рисков», «нет входов», «n/a» — маркеры |
| AC-3 | падение validate | клон с невалидным `bad-change`: `make openspec`, `make check` | pass | `make openspec` exit 2 и `make check` exit 2, «Totals: 6 passed, 1 failed (7 items)», `make: *** [openspec] Error 1` |
| AC-4 | архивация изменения без пройденного цикла | `sh scripts/archive-change.sh incomplete-cycle`; grep инструкций; проверка архивов в make и CI | pass | exit 1 «каталог feedback не найден»; каталог остался в `changes/` и не попал в `archive/`; инструкции ссылаются на хелпер; AC-4 и сценарий называют `--archived-only`, который есть в `make check` и CI |
| AC-5 | гейт plan без design.md | sandbox: `--gate plan` без `design.md`; `--gate apply` без `tasks.md` и с нулём пунктов; `--final` и `--gate archive` с незакрытым пунктом | pass | «гейт plan требует design.md»; «apply требует tasks.md хотя бы с одним пунктом» (при отсутствии и при нуле пунктов); «в финальной проверке tasks.md содержит незакрытые задачи: 1» на обоих гейтах; позитив — `OK: apply gate passed` |
| AC-6 | чистый `openspec/` после инициализации | свежий клон → `init-project.sh`; затем свои файлы и повторный запуск; `--keep-template-artifacts`; `openspec validate --all` | pass | 45 файлов → только `specs/.gitkeep` и `changes/archive/.gitkeep` (+ `config.yaml`, `schemas/.gitkeep`), «Removed 41 template artifact(s)»; повторный init сохранил `my-user-feature/{.openspec.yaml,NOTES.md}` и `specs/my-capability/spec.md` с сообщением «Kept template artifacts: this is not a fresh clone…»; `--keep-template-artifacts` сохранил 45 файлов; `openspec validate --all` на чистом проекте — «No items found to validate», exit 0 |
| AC-7 | блокирующие версии | чтение `.github/workflows/validate.yml` и README | pass | `openspec-version: ["2.1.1", "2.2.0"]` без `continue-on-error`; `validate-latest` с `continue-on-error: true`; README «2.1.x, 2.2.x (CI: 2.1.1 и 2.2.0)»; в workflow есть `--archived-only`, `check-config-injection` и проверка чистого `openspec/`. Джобы CI локально не исполнялись |
| AC-8 | CLI установлен как devDependency | `PATH` без CLI; `ALLOW_MISSING_OPENSPEC=1`; только `node_modules/.bin/openspec` | pass | без CLI `make check` exit 2 с текстом «install it globally / add it as a devDependency / or set ALLOW_MISSING_OPENSPEC=1»; с переменной `make openspec` exit 0; с проектным CLI `make openspec` exit 0, «Totals: 6 passed, 0 failed» |
| AC-9 | сравнение в тексте | `is_substantive` на границах; `--gate build` с доказательством «retry < 3 s, timeout > 5 s»; `--gate apply` с «Задержка ответа < 3 s, размер ответа > 5 MB.» в `proposal.md` | pass | обе пары сравнений (и больше) — текст: «retry < 3 s, timeout > 5 s», «a < b and c > d», «докстринг <b>test</b> фрагмент»; целиком `<change>`, `<NN>`, `<имя изменения>` — шаблон; границы токена: 120 символов → шаблон, 121 → текст; «Заменить <имя изменения> на реальное» → текст (осознанный компромисс, зафиксирован в требовании и в `test_placeholder_token_boundaries`); оба гейта с текстом сравнений — `OK` |
| AC-10 | пустой проект и новая задача | чтение `.agents/skills/feedback-loop/SKILL.md` и `AGENTS.md` | pass | `## Intake` в SKILL.md с четырьмя шагами; в `AGENTS.md` строка `Intake` в таблице шагов |
| AC-11 | правило в конфигурации проекта | `rules.proposal` в `openspec/config.yaml` и чартер product-owner | pass | правило «Сохраняй заголовки коробочного шаблона `## Why` и `## What Changes`» на месте; чартер называет оба заголовка |
| AC-12 | файл шага ещё не создан | `consumes: design.md` при отсутствующем `design.md`; произвольный отсутствующий путь; путь с плейсхолдером `feedback/iter-<NN>/00-frame.md`; архивный цикл с устаревшим `consumes` | pass | для `design.md` — «ещё не созданный артефакт шага «design.md»»; для `nonexistent-doc.md` — «не разрешается в этом изменении»; путь с `<NN>` не порождает предупреждения (`PLACEHOLDER_TOKEN_RE`); `--archived-only` по архиву с битым `consumes` — `OK (0 warning(s))` |
| AC-13 | store в конфигурации проекта | клон с `store: my-store`: `--all`, `--final`, `--gate frame`, `--path examples/feedback --final` | pass | три команды exit 1 с текстом «проект объявляет store «my-store»… используйте --path»; `--path` → `OK (0 warning(s))` |
| AC-14 | hex-подстрока в тексте | `is_commit_ref` на границах; waiver-клон, `--gate apply`; чтение `.githooks/pre-commit` | pass | «fixed in cafe1234 build», «нет коммита 1234567», «abc» — не ссылка; `7cece4d`, `#42`, `/pull/42`, URL PR — ссылка; hook пишет «the escape hatch is not recorded anywhere»; waiver-гейт `OK: apply gate passed` без placeholder-warning'ов |
| AC-15 | согласованность версии и журнала | `VERSION`, раздел 0.5.0 в `CHANGELOG.md`, раздел Migration, новый сценарий в дельте `framework-integration` | pass | `VERSION` = `0.5.0`; раздел «[0.5.0] - 2026-11-29» с Fixed/Added/Changed/Migration; Migration описывает однократную очистку при первом init и безопасный повторный запуск, README — «Внимание при первом запуске»; утверждение про F9 («timeout < 3 s» больше не шаблон) соответствует поведению; сценарий «согласованность версии и журнала» присутствует |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-001 | ужесточение гейтов на этом дереве: `--archived-only`, `--path examples/feedback --final`, `make check` | не подтвердился: `--archived-only` — `OK (0 warning(s))`, эталон — `OK (0 warning(s))`, `make check` exit 0 |
| R-002 | повторный init после появления своих спек и изменений | закрыт: файлы сохранены, сообщение «Kept template artifacts: this is not a fresh clone…» |
| R-003 | проверка инъекции: позитив, незакавыченный «: », элемент-число, легальный переотступ | не подтвердился: позитив OK; незакавыченный элемент — exit 1 с номером строки; отброшенная guidance — exit 1 с именем операции; переотступ на 8 пробелов — «guidance reaches the CLI» |
| R-004 | локально доступен только CLI 2.1.1; матрица 2.2.0 есть в workflow | не проверен: 2.2.0 не устанавливался, джобы CI не исполнялись. Остаётся открытым до первого прогона в CI |
| R-005 | `PATH` без openspec: `make check`; затем `ALLOW_MISSING_OPENSPEC=1` | смягчение работает: exit 2 с текстом установки, с переменной exit 0 и явное сообщение о пропуске |
| R-006 | после init проверены каталоги и `.gitkeep`; CI-шаг ищет файлы кроме `.gitkeep` | не подтвердился: каталоги на месте, `.gitkeep` сохранены, `openspec validate --all` exit 0 |
| R-007 | AC-9 после правок: доказательство и proposal с парой сравнений | закрыт: оба гейта принимают такой текст, настоящие плейсхолдеры по-прежнему отвергаются |
| R-008 | `check-config-injection.sh` на легально переотступленном конфиге | закрыт: подсчёт по структуре YAML, проверка проходит |
| R-009 | клон, где init ещё не запускали, но уже есть свои спеки: первый `init-project.sh` | подтвердился: `openspec/specs/my-work/spec.md` удалён («Removed 42» вместо 41). Проявляется только до первого init; README теперь предупреждает именно об этом случае. Цена D-001, принимается осознанно |

## Задачи

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| T-018 | Плейсхолдер склеивал пару знаков сравнения, гейты отвергали честный текст (AC-9) | high | developer | done | закрыт в ec56023: `is_substantive("retry < 3 s, timeout > 5 s")` → True, гейты принимают такой текст |
| T-019 | Для `design.md` печаталось «не разрешается» вместо «ещё не создан» (AC-12) | medium | developer | done | закрыт в ec56023: `consumes: design.md` без файла → «ещё не созданный артефакт шага «design.md»» |
| T-020 | Текст спек и AC расходился с реализацией | medium | product-owner | done | закрыт в bc93baa: AC-1 «столько, сколько объявлено», AC-4 `--archived-only`, сценарий AC-15 добавлен |
| T-021 | Повторный init удалял пользовательские спеки (R-002) | high | developer | done | закрыт в ec56023: повторный init сохраняет `my-user-feature` и `specs/my-capability/spec.md` |
| T-022 | Ячейка, начинающаяся с «—», считалась маркером | low | developer | done | закрыт в ec56023: `is_placeholder` с «— см. T-002» → False |
| T-023 | `check-config-injection.sh` падал на легальном переотступе (R-003) | low | developer | done | закрыт в ec56023: переотступ на 8 пробелов → «guidance reaches the CLI» |
| T-024 | Текст требования о плейсхолдере расходился с кодом: «contains», 1–80, без переносов | low | product-owner | done | закрыт в e436e49 и перепроверен: требование говорит «значение целиком — один токен в угловых скобках», сценарий «сравнение в тексте» допускает несколько пар скобок; границы 120/121 закреплены `test_placeholder_token_boundaries` |
| T-025 | README и CHANGELOG говорили о «повторной» инициализации, хотя опасен только первый запуск (R-009) | medium | product-owner | done | закрыт в e436e49 и перепроверен: README «Внимание при первом запуске…», CHANGELOG Migration «очистка выполняется один раз… повторный запуск ничего не удаляет» |
| T-026 | Пути с плейсхолдером перестали пропускаться молча: 27 warning'ов в smoke вместо 3 | low | developer | done | закрыт в e436e49 и перепроверен: `sh scripts/smoke-gates.sh` → `OK (5 warning(s))`, 3 упоминания `consumes` — как до изменения; `feedback/iter-<NN>/00-frame.md` предупреждения не даёт |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-013 | Отложить релиз до исправления дефектов и перепроверить тем же верификатором | первая проверка нашла блокирующий дефект AC-9 и расхождения AC-1/AC-4/AC-12 | release с принятым долгом; release после правки одной регулярки | accepted |
| D-014 | release: подтверждён третьим проходом. Все AC-1…AC-15 подтверждены, блокирующих и неблокирующих замечаний не осталось; T-018…T-026 закрыты, R-004 и R-009 перечислены для 40-learn | все три прохода независимой проверки сходятся: поведение валидатора, init, архивов и CI соответствует дельтам спек; документация и тексты требований приведены к фактическому поведению | no-release до прогона на CLI 2.2.0; release с R-009 как входом следующего цикла | accepted |

## Риски

Остаточные риски после проверки.

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | повторный init в живом проекте удаляет пользовательские спеки (первый проход) | medium | high | закрыт в ec56023: очистка только в свежем клоне, повторный запуск сохраняет файлы | developer | mitigated |
| R-004 | совместимость с CLI 2.2.0 в этом прогоне не проверена (локально 2.1.1, джобы CI не исполнялись) | medium | medium | блокирующая матрица CI; проверить на первом PR | developer | open |
| R-007 | 0.5.0 унаследует ложный отказ правила F9 (первый проход) | high | medium | закрыт: AC-9 подтверждён, пара сравнений принимается обоими гейтами | developer | mitigated |
| R-008 | `check-config-injection` ложно падает на легальном переотступе конфига (первый проход) | low | low | закрыт: подсчёт по структуре YAML | developer | mitigated |
| R-009 | Первый `init-project.sh` в клоне, где ещё не запускали скрипт, но уже появились свои спеки и изменения, удаляет их (цена D-001) | low | high | README предупреждает именно об этом случае; очистка ограничена свежим клоном; предложение — отказываться без `--force`, если в `openspec/specs` есть каталоги вне известных спек шаблона | developer | open |

## Доказательства

Окружение: macOS, Python 3.9.6, OpenSpec CLI 2.1.1 (`/Users/maxiller/.local/bin/openspec`).
Негативы выполнялись на временных клонах в `/tmp/v3/`; в рабочем дереве изменены
только этот артефакт и `feedback/ledger.md`.

- Автотесты: `python3 -m unittest discover -s scripts/tests` → `Ran 97 tests`, `OK`
  (включая `test_placeholder_token_boundaries` и
  `test_consumes_skips_template_placeholder_paths`).
- OpenSpec: `openspec validate --all --strict` → `Totals: 6 passed, 0 failed (6 items)`.
- Smoke (T-026): `sh scripts/smoke-gates.sh` → `OK: fresh-change gate smoke passed`,
  `OK (5 warning(s))`, 3 упоминания `consumes` — как до ужесточения правила
  (после второго прохода было 27).
- Инъекция: `sh scripts/check-config-injection.sh` → «guidance reaches the CLI for
  apply and archive»; объявлено и применено 7 / 5, stderr пуст.
- Архивы и эталон: `--archived-only` → `OK (0 warning(s))`; `--path
  examples/feedback --final` → `OK (0 warning(s))`.
- AC-9: границы `is_substantive` — пары сравнений и «докстринг <b>test</b>» → текст;
  `<change>`/`<NN>`/`<имя изменения>` целиком → шаблон; 120 → шаблон, 121 → текст;
  «Заменить <имя изменения> на реальное» → текст. В клоне доказательство `T-002`
  заменено на «retry < 3 s, timeout > 5 s» → `--gate build` `OK`; в `proposal.md`
  добавлено «Задержка ответа < 3 s, размер ответа > 5 MB.» → `--gate apply` `OK`.
- AC-12: `design.md` удалён → «ещё не созданный артефакт шага «design.md»»;
  `nonexistent-doc.md` → «не разрешается в этом изменении»;
  `feedback/iter-<NN>/00-frame.md` → предупреждения нет; архив с битым `consumes` →
  `--archived-only` `OK (0 warning(s))`.
- AC-2: `--gate frame` с «Нет теста на пустое имя» → `OK`; с «нет» при ID → «ID без
  описания»; с «— см. T-002» → `OK`.
- AC-6: свежий клон 45 файлов → init → только `.gitkeep`, «Removed 41»; свои
  `my-user-feature` и `specs/my-capability/spec.md` пережили повторный init;
  `--keep-template-artifacts` сохранил 45; `openspec validate --all` на чистом
  проекте exit 0.
- AC-5: `--gate plan` без `design.md`, `--gate apply` без `tasks.md` и с нулём
  пунктов, `--final` и `--gate archive` с незакрытым пунктом — все дают ожидаемое
  сообщение; позитив `OK`.
- AC-3 / AC-8: `bad-change` → `make openspec` и `make check` exit 2; `PATH` без CLI →
  `make check` exit 2, `ALLOW_MISSING_OPENSPEC=1` → `make openspec` exit 0, проектный
  CLI → `make openspec` exit 0.
- AC-4: `sh scripts/archive-change.sh incomplete-cycle` → exit 1, каталог активен.
- AC-13: `store: my-store` → `--all`, `--final`, `--gate` exit 1; `--path` exit 0.
- AC-7 / AC-10 / AC-11 / AC-14 / AC-15: чтение `validate.yml`, `SKILL.md`,
  `AGENTS.md`, `config.yaml`, чартера PO, `VERSION`, `CHANGELOG.md`; `is_commit_ref`
  на границах (см. трассировку).

Не выполнялось: прогон CI в GitHub Actions, установка и проверка CLI 2.2.0, Windows.

## Передача в Learn

- Достигнуты ли критерии приёмки: все 15 из 15 (AC-1…AC-15) подтверждены в третьем
  проходе; T-018…T-026 закрыты.
- Что осталось непокрытым и почему: AC-7 подтверждён только чтением workflow (нет
  доступа к GitHub Actions); совместимость 2.2.0 локально не проверялась (R-004);
  Windows не прогонялся.
- Рекомендация по релизу: release (D-014 подтверждён). Блокирующих и неблокирующих
  замечаний не осталось.
- Главные риски: R-009 (первый init в неинициализированном клоне удаляет локальные
  спеки — принятая цена D-001, README предупреждает) и R-004 (CLI 2.2.0 не проверен
  в этом прогоне) — оба переносятся в `40-learn.md`.

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [x] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] Если объявлен `x-verify-stages`, все стадии имеют вердикт; `skip` обоснован, `fail` отсутствует.
- [x] `ledger.md` обновлён.
