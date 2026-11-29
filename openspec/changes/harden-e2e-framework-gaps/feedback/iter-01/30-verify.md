---
step: verify
iteration: 1
change: harden-e2e-framework-gaps
role: tester
verifier: Tester-Agent
independent: true
status: complete
updated: 2026-11-29T20:56Z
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
- Автор Build: Developer-Agent (первый проход), Developer-Agent (второй проход, коммит ec56023).
- Как обеспечена независимость: отдельный агент с чистым контекстом получил только артефакты (proposal, дельты спек, design, tasks, 00-frame, 10-plan, 20-build, ledger) и перепроверил каждый AC собственным прогоном в этом рабочем дереве и во временных клонах. Второй проход выполнен тем же верификатором, что и первый: это прямая установка D-013 («перепроверить тем же верификатором»), а не самооценка автора — Build-коммиты ec56023 проверялись с нуля, и найденные расхождения зафиксированы (T-024, T-025).

## Стадии проверки

`x-verify-stages` в `.openspec.yaml` изменения не объявлен, поэтому стадии не
проверялись.

| Стадия | Роль | Вердикт | Доказательство |
| --- | --- | --- | --- |
| — | Нет | — | — |

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 … T-016 | задачи первого и второго прохода Build | каждая перепроверена прогоном; все AC-1…AC-15 подтверждены |
| T-017 | независимая проверка AC-1…AC-15 | выполняется этой работой; второй проход — по D-013 |
| T-018 … T-023 | дефекты, найденные в первом проходе | все шесть закрыты в ec56023; проверены повторно (см. «Проверенные риски» и трассировку) |
| D-001 | артефакты шаблона удаляет init | очистка теперь только в свежем клоне; опасность сузилась до первого init — R-009 |
| D-003 | гейты требуют `design.md` и `tasks.md` | проверено тремя негативами F5 |
| D-005 | инъекция guidance проверяется скриптом | статический скан и сверка `operationGuidance` работают; легальный переотступ больше не валит проверку |
| D-006 | падение без CLI, opt-out переменной | проверено в `PATH` без CLI и с `ALLOW_MISSING_OPENSPEC=1` |
| D-008 | узкие правила распознавания F2/F9 | F2 и F9 подтверждены на границах |
| D-013 | отложить релиз и перепроверить тем же верификатором | выполнено: этот артефакт — результат перепроверки, итог зафиксирован в D-014 |

## Трассировка критериев

Все команды выполнялись в этом рабочем дереве и во временных клонах вне
репозитория (`/tmp/v2/*`); код фреймворка не изменялся.

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | проверка инъекции guidance | `sh scripts/check-config-injection.sh`; подсчёт объявленных записей против `openspec instructions apply/archive --json`; stderr `openspec new change` | pass | объявлено apply 7 / archive 5, применено 7 / 5, stderr пуст; `openspec new change` не печатает «ignoring this operation's guidance». Требование и AC-1 переформулированы как «столько, сколько объявлено», поэтому расхождения 4 против 5 больше нет |
| AC-2 | описание, начинающееся с «Нет» | прямой вызов `is_placeholder`; `--gate frame` с `T-001` = «Нет теста на пустое имя», затем «нет», затем «— см. T-002» | pass | «Нет теста на пустое имя» и «No retry on timeout» — текст, гейт `OK`; «нет» с ID даёт «ID без описания»; «— см. T-002» теперь тоже текст (T-022); «—», «–», «n/a», «нет задач» остались маркерами |
| AC-3 | падение validate | клон с невалидным изменением `bad-change`: `make openspec` и `make check` | pass | `make openspec` exit 2, «Totals: 6 passed, 1 failed», `make: *** [openspec] Error 1`; `make check` exit 2 |
| AC-4 | архивация изменения без пройденного цикла | `sh scripts/archive-change.sh incomplete-cycle`; grep инструкций; проверка архивов в make и CI | pass | exit 1 «каталог feedback не найден»; каталог остался активным, в `changes/archive/` не попал; инструкции ссылаются на хелпер. AC-4 и сценарий «архив в общем прогоне» теперь называют `--archived-only`, который реально есть в `make check` и CI |
| AC-5 | гейт plan без design.md | sandbox: `--gate plan` без `design.md`; `--gate apply` без `tasks.md` и с нулём пунктов; `--final` и `--gate archive` с незакрытым пунктом | pass | «гейт plan требует design.md»; «apply требует tasks.md хотя бы с одним пунктом» (и при отсутствии, и при нуле пунктов); «в финальной проверке tasks.md содержит незакрытые задачи: 1» на обоих гейтах; позитив с `design.md` и закрытыми пунктами — `OK` |
| AC-6 | чистый `openspec/` после инициализации | свежий клон → `init-project.sh`; затем свои файлы и повторный запуск; `--keep-template-artifacts`; `openspec validate --all` | pass | 45 файлов до init → только `specs/.gitkeep` и `changes/archive/.gitkeep` (+ `config.yaml`, `schemas/.gitkeep`), каталоги на месте; повторный init после `my-user-feature` и `specs/my-capability/spec.md` сохранил оба файла и напечатал «Kept template artifacts: this is not a fresh clone…»; `--keep-template-artifacts` сохранил 45 файлов; `openspec validate --all` на чистом проекте — «No items found to validate», exit 0 |
| AC-7 | блокирующие версии | чтение `.github/workflows/validate.yml` и README | pass | matrix `openspec-version: ["2.1.1", "2.2.0"]` без `continue-on-error`; джоб `validate-latest` с `continue-on-error: true`; README «2.1.x, 2.2.x (CI: 2.1.1 и 2.2.0)»; в workflow есть `--archived-only`, `check-config-injection` и проверка чистого `openspec/`. Джобы CI локально не исполнялись — проверена только структура |
| AC-8 | CLI установлен как devDependency | `PATH` без CLI; `ALLOW_MISSING_OPENSPEC=1`; только `node_modules/.bin/openspec` | pass | без CLI `make check` exit 2 с тремя вариантами установки; с `ALLOW_MISSING_OPENSPEC=1` `make openspec` exit 0 «skipping (ALLOW_MISSING_OPENSPEC=1)»; с проектным CLI `make openspec` exit 0 |
| AC-9 | сравнение в тексте | `is_substantive` на границах; `--gate build` с доказательством «retry < 3 s, timeout > 5 s»; `--gate apply` с «Задержка ответа < 3 s, размер ответа > 5 MB.» в `proposal.md` | pass | оба гейта теперь `OK`; «timeout < 3 s», «a < b and c > d», «докстринг <b>test</b> фрагмент» — текст; «<change>», «<NN>», «<имя изменения>» как целая ячейка — шаблон; `is_unfilled_template` по-прежнему ловит плейсхолдеры frontmatter. Мелкое расхождение с текстом спеки (1–80 и «без переносов») — T-024 |
| AC-10 | пустой проект и новая задача | чтение `.agents/skills/feedback-loop/SKILL.md` и `AGENTS.md` | pass | `## Intake` в SKILL.md с четырьмя шагами; в `AGENTS.md` строка `Intake` в таблице шагов и секция `### Intake` |
| AC-11 | правило в конфигурации проекта | `rules.proposal` в `openspec/config.yaml` и чартер product-owner | pass | правило «Сохраняй заголовки коробочного шаблона `## Why` и `## What Changes`» на месте; чартер называет оба заголовка в таблице зон и в DoD |
| AC-12 | файл шага ещё не создан | `consumes: design.md` при отсутствующем `design.md`; произвольный отсутствующий путь; архивный цикл с устаревшим `consumes` | pass | для `design.md` — «consumes указывает на ещё не созданный артефакт шага «design.md»»; для `nonexistent-doc.md` — «не разрешается в этом изменении»; `--archived-only` по архиву с битым `consumes` — `OK (0 warning(s))`, что и описывает переформулированный сценарий «архивный цикл» |
| AC-13 | store в конфигурации проекта | клон с `store: my-store`: `--all`, `--final`, `--gate frame`, `--path examples/feedback --final` | pass | `--all`, `--final`, `--gate` → exit 1 с текстом «проект объявляет store «my-store»… используйте --path»; `--path` → `OK (0 warning(s))` |
| AC-14 | hex-подстрока в тексте | `is_commit_ref` на границах; waiver-клон с шаблонным ledger, `--gate apply`; чтение `.githooks/pre-commit` | pass | «fixed in cafe1234 build», «нет коммита 1234567», «abc» — не ссылка; `7cece4d`, `a1b2c3d`, `#42`, `/pull/42`, URL PR — ссылка; hook пишет «the escape hatch is not recorded anywhere»; waiver-гейт `OK: apply gate passed` без placeholder-warning'ов |
| AC-15 | согласованность версии и журнала | `VERSION`, раздел 0.5.0 в `CHANGELOG.md`, новый сценарий в дельте `framework-integration` | pass | `VERSION` = `0.5.0`; раздел «[0.5.0] - 2026-11-29» с Fixed/Added/Changed/Migration; утверждение про F9 («timeout < 3 s» больше не шаблон) соответствует поведению. Миграционная заметка про повторный init устарела — T-025 |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-001 | ужесточение гейтов на этом дереве: `--all`, `--archived-only`, `--path examples/feedback --final`, `make check` | не подтвердился: `--archived-only` — `OK (0 warning(s))`, эталон — `OK (0 warning(s))`, `make check` exit 0 |
| R-002 | повторный init после появления своих спек и изменений | закрыт для повторного запуска: файлы сохранены, сообщение «Kept template artifacts: this is not a fresh clone…». Остаточный случай — R-009 |
| R-003 | проверка инъекции: позитив, незакавыченный «: », элемент-число, легальный переотступ | не подтвердился: позитив OK; незакавыченный элемент — exit 1 с номером строки; отброшенная guidance — exit 1 с именем операции; переотступ на 8 пробелов — `guidance reaches the CLI` |
| R-004 | локально доступен только CLI 2.1.1; матрица 2.2.0 есть в workflow | не проверен в этом прогоне: 2.2.0 не устанавливался, джобы CI не исполнялись. Остаётся открытым до первого прогона в CI |
| R-005 | `PATH` без openspec: `make check`; затем `ALLOW_MISSING_OPENSPEC=1` | смягчение работает: exit 2 с текстом установки, с переменной exit 0 и явное сообщение о пропуске |
| R-006 | после init проверены каталоги и `.gitkeep`; CI-шаг «Test bootstrap script» ищет файлы кроме `.gitkeep` | не подтвердился: каталоги на месте, `.gitkeep` сохранены, `openspec validate --all` exit 0, CI-проверка присутствует |
| R-007 | AC-9 после правки: доказательство и proposal с парой сравнений | закрыт: оба гейта принимают такой текст, при этом настоящие плейсхолдеры по-прежнему отвергаются |
| R-008 | `check-config-injection.sh` на легально переотступленном конфиге | закрыт: подсчёт по структуре YAML, проверка проходит |

## Задачи

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| T-018 | Плейсхолдер склеивал пару знаков сравнения, и гейты отвергали честный текст (AC-9) | high (был блокирующим) | developer | done | закрыт в ec56023 и перепроверен: `is_substantive("retry < 3 s, timeout > 5 s")` → True; `--gate build` и `--gate apply` с таким текстом — `OK` |
| T-019 | Для `design.md` печаталось «не разрешается в этом изменении» вместо «ещё не создан» (AC-12) | medium | developer | done | закрыт в ec56023 и перепроверен: `consumes: design.md` без файла → «ещё не созданный артефакт шага «design.md»» |
| T-020 | Текст спек и AC расходился с реализацией: число записей guidance, команда проверки архивов, отсутствующий сценарий AC-15 | medium | product-owner | done | закрыт в bc93baa и перепроверен: AC-1 «столько, сколько объявлено»; AC-4 и сценарий называют `--archived-only`; добавлен сценарий «согласованность версии и журнала» |
| T-021 | Повторный init в живом проекте удалял пользовательские спеки и изменения (R-002) | high | developer | done | закрыт в ec56023 и перепроверен: повторный init сохраняет `my-user-feature` и `specs/my-capability/spec.md` |
| T-022 | Ячейка, начинающаяся с «—», считалась маркером отсутствия | low | developer | done | закрыт в ec56023 и перепроверен: `is_placeholder` с «— см. T-002» → False, гейт принимает строку |
| T-023 | `check-config-injection.sh` падал на легальном переотступе конфига (R-003) | low | developer | done | закрыт в ec56023 и перепроверен: переотступ на 8 пробелов → «guidance reaches the CLI» |
| T-024 | Текст требования «Плейсхолдер шаблона не отбраковывает содержательный текст» расходится с кодом: спека говорит «contains … 1–80 characters without angle brackets or newlines», код — `^<[^<>]{1,120}>$` и только для целой ячейки. Следствие: «Заменить <имя изменения> на реальное» считается содержательным, а токен длиной 81–120 символов и токен с переносом строки — плейсхолдером | low (не блокирующий) | product-owner | open | `is_substantive("Заменить <имя изменения> на реальное", min_length=5)` → True; `is_substantive("<"+"a"*120+">", min_length=5)` → False, при 121 → True; `is_substantive("\n<change>\n")` → False. Сценарий «настоящий плейсхолдер» выполняется, пока ячейка целиком равна токену |
| T-025 | Формулировки README и CHANGELOG неточны: «повторный» init, «при повторной инициализации» — удаляет только **первый** запуск в клоне, где ещё не было init (R-009). Повторный запуск после ec56023 безопасен | medium (не блокирующий) | product-owner | open | клон → init → создать `openspec/changes/my-user-feature` и `openspec/specs/my-capability/spec.md` → повторный init: оба файла на месте, «Kept template artifacts: this is not a fresh clone…»; README.md:113 и CHANGELOG.md:57 говорят о «повторной» инициализации
| T-026 | Плейсхолдер `<NN>` в `consumes:` больше не пропускается молча: `feedback/iter-<NN>/00-frame.md` даёт warning «путь не разрешается». Утверждение верное (незаполненный путь действительно не разрешается), но для скопированного шаблона это 8 warning'ов на прогон: `smoke-gates.sh` — 3 warning'а до ec56023 против 27 после (за три прогона) | low (не блокирующий) | developer | open | `sh scripts/smoke-gates.sh` на e67610d → `OK (5 warning(s))`, 3 упоминания consumes; на bc93baa → `OK (13 warning(s))`, 27 упоминаний, все про `iter-<NN>`. Предложение: пропускать пути, содержащие токен в угловых скобках, как это было до правки T-018 |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-013 | Отложить релиз до исправления дефектов и перепроверить тем же верификатором | первая проверка нашла блокирующий дефект AC-9 и расхождения AC-1/AC-4/AC-12 | release с принятым долгом; release после правки одной регулярки | accepted |
| D-014 | release: все AC-1…AC-15 подтверждены, блокирующих дефектов нет. T-024 (текст спеки) и T-025 (README/CHANGELOG) — правки текста, их следует закрыть до тега 0.5.0, но они не возвращают изменение на Build | шесть дефектов первого прохода закрыты и перепроверены; поведение валидатора, init и CI соответствует дельтам спек. Остаются неточности в текстах, которые не влияют на работу гейтов и не грозят потерей данных | no-release до правки T-025; release с T-024/T-025 как входом следующего цикла | accepted |

## Риски

Остаточные риски после проверки.

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | повторный init в живом проекте удаляет пользовательские спеки (первый проход) | medium | high | закрыт: очистка только в свежем клоне шаблона, повторный запуск сохраняет файлы | developer | mitigated |
| R-004 | совместимость с CLI 2.2.0 в этом прогоне не проверена (локально 2.1.1, джобы CI не исполнялись) | medium | medium | блокирующая матрица CI; проверить на первом PR | developer | open |
| R-007 | 0.5.0 унаследует ложный отказ правила F9 (первый проход) | high | medium | закрыт: AC-9 подтверждён, пара сравнений принимается обоими гейтами | developer | mitigated |
| R-008 | `check-config-injection` ложно падает на легальном переотступе конфига (первый проход) | low | low | закрыт: подсчёт по структуре YAML | developer | mitigated |
| R-009 | Первый `init-project.sh` в клоне, где ещё не запускали скрипт, но уже появились свои спеки и изменения, удаляет их (цена D-001). Проявляется, если работать в клоне до инициализации | low | high | README предупреждает о таком запуске; очистка ограничена свежим клоном; предложение — отказываться без `--force`, если в `openspec/specs` есть каталоги вне известных спек шаблона | developer | open |

## Доказательства

Окружение: macOS, Python 3.9.6, OpenSpec CLI 2.1.1 (`/Users/maxiller/.local/bin/openspec`).
Все негативы выполнялись на временных клонах в `/tmp/v2/`; в рабочем дереве
изменены только этот артефакт и `feedback/ledger.md`.

- Автотесты: `python3 -m unittest discover -s scripts/tests` → `Ran 95 tests`, `OK`.
- OpenSpec: `openspec validate --all --strict` → `Totals: 6 passed, 0 failed`.
- Архивы: `--archived-only` → `OK (0 warning(s))`; эталон `--path examples/feedback
  --final` → `OK (0 warning(s))`.
- Инъекция: `sh scripts/check-config-injection.sh` → «guidance reaches the CLI for
  apply and archive»; объявлено и применено 7 / 5, stderr пуст. Негатив
  (незакавыченный элемент с «: ») → exit 1 «line 51: an unquoted value contains
  ": "». Негатив через динамический путь (элемент `- 42`) → exit 1 «CLI dropped
  operation guidance for 'apply'». Легальный переотступ на 8 пробелов → exit 0.
- AC-9: `is_substantive("retry < 3 s, timeout > 5 s")` → True; `<change>` → False.
  В клоне доказательство `T-002` заменено на «retry < 3 s, timeout > 5 s» →
  `--gate build` `OK`; в `proposal.md` добавлено «Задержка ответа < 3 s, размер
  ответа > 5 MB.» → `--gate apply` `OK`.
- AC-12: `design.md` удалён при `consumes: design.md` → «ещё не созданный артефакт
  шага «design.md»»; `nonexistent-doc.md` → «не разрешается в этом изменении»;
  архивный цикл с битым `consumes` → `--archived-only` `OK (0 warning(s))`.
- AC-6 / T-021: свежий клон (45 файлов) → init → только `.gitkeep` (+ `config.yaml`,
  `schemas/.gitkeep`), «Removed 41 template artifact(s)»; далее созданы
  `my-user-feature` и `specs/my-capability/spec.md` → повторный init: файлы на
  месте, «Kept template artifacts: this is not a fresh clone…»; отдельный клон с
  `--keep-template-artifacts` сохранил 45 файлов; `openspec validate --all` на
  чистом проекте — exit 0.
- R-009 (остаточная опасность): клон, где init ещё не запускали, но уже добавлен
  `openspec/specs/my-work/spec.md` → первый init удалил его (42 удалённых артефакта
  вместо 41). Это цена D-001, суженная до первого запуска.
- F5: sandbox-клон; без `design.md` — «гейт plan требует design.md»; без
  `tasks.md` и с нулём пунктов — «apply требует tasks.md хотя бы с одним пунктом»;
  `- [ ]` в полном цикле — «незакрытые задачи: 1» на `--final` и `--gate archive`;
  позитив — `OK (0 warning(s))`.
- F4: `sh scripts/archive-change.sh incomplete-cycle` → exit 1 «каталог feedback не
  найден»; каталог остался активным.
- F3/F8: клон с `bad-change` → `make openspec` exit 2 и `make check` exit 2; `PATH`
  без CLI → `make check` exit 2 с текстом установки; `ALLOW_MISSING_OPENSPEC=1` →
  `make openspec` exit 0; только `node_modules/.bin/openspec` → exit 0.
- F13: клон с `store: my-store` → `--all`, `--final`, `--gate` exit 1 с
  объяснением; `--path` exit 0.
- AC-2 / T-022: `is_placeholder` («— см. T-002» → False; «—», «–», «n/a», «нет
  задач» → True); `--gate frame` с «Нет теста на пустое имя» → `OK`; с «нет» при
  ID → «ID без описания»; с «— см. T-002» → `OK`.
- AC-14: `is_commit_ref` (см. трассировку) и waiver-гейт `OK: apply gate passed`.
- Регрессия сообщений (T-026): `sh scripts/smoke-gates.sh` на e67610d — `OK (5 warning(s))`,
  3 упоминания consumes; на bc93baa — `OK (13 warning(s))`, 27 упоминаний, все про
  `feedback/iter-<NN>/…`. Гейты проходят в обоих случаях; вырос объём верных
  предупреждений о незаполненном `<NN>`, а не число ошибок.
- AC-7 / AC-10 / AC-11 / AC-15: чтение `validate.yml`, `SKILL.md`, `AGENTS.md`,
  `config.yaml`, чартера PO, `VERSION`, `CHANGELOG.md`; новый сценарий
  «согласованность версии и журнала» присутствует в дельте `framework-integration`.

Не выполнялось: прогон CI в GitHub Actions, установка и проверка CLI 2.2.0, Windows.

## Передача в Learn

- Достигнуты ли критерии приёмки: все 15 из 15 (AC-1…AC-15) подтверждены после
  второго прохода.
- Что осталось непокрытым и почему: AC-7 подтверждён только чтением workflow (нет
  доступа к GitHub Actions); совместимость 2.2.0 локально не проверялась (R-004);
  Windows не прогонялся.
- Рекомендация по релизу: release по D-014. T-024 (текст требования о плейсхолдере)
  и T-025 (README/CHANGELOG про повторный init) — правки текста, желательно закрыть
  до тега 0.5.0; на поведение и на гейты они не влияют.
- Открытые неблокирующие пункты: T-024 (текст требования о плейсхолдере), T-025
  (README/CHANGELOG про «повторный» init), T-026 (объём warning'ов о `<NN>` в consumes).
- Главные риски: R-009 (первый init в неинициализированном клоне удаляет локальные
  спеки — суженная цена D-001), R-004 (CLI 2.2.0 не проверен в этом прогоне).

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [x] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] Если объявлен `x-verify-stages`, все стадии имеют вердикт; `skip` обоснован, `fail` отсутствует.
- [x] `ledger.md` обновлён.
