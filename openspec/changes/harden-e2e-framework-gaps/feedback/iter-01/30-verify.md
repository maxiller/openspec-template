---
step: verify
iteration: 1
change: harden-e2e-framework-gaps
role: tester
verifier: Tester-Agent
independent: true
status: complete
updated: 2026-11-29T20:50Z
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
- Автор Build: Developer-Agent.
- Как обеспечена независимость: отдельный агент с чистым контекстом получил только артефакты (proposal, дельты спек, design, tasks, 00-frame, 10-plan, 20-build, ledger) и заново проверил каждый AC собственным прогоном команд в этом рабочем дереве и во временных клонах; утверждения 20-build принимались только как гипотезы для перепроверки, а любой AC, где прогон расходился с текстом 20-build, зафиксирован как дефект (AC-9, AC-12).

## Стадии проверки

`x-verify-stages` в `.openspec.yaml` изменения не объявлен, поэтому стадии не
проверялись.

| Стадия | Роль | Вердикт | Доказательство |
| --- | --- | --- | --- |
| — | Нет | — | — |

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-001 … T-015 | задачи Build (F1–F15) | каждая перепроверена прогоном: AC-1, AC-3, AC-4, AC-5, AC-6, AC-8, AC-10, AC-11, AC-13, AC-14, AC-15 подтверждены; AC-9 и AC-12 — дефекты T-018 и T-019 |
| T-017 | независимая проверка AC-1…AC-15 | выполнена этой работой, результат — этот артефакт |
| D-001 | артефакты шаблона удаляет init | проверено на свежем клоне: после init под `openspec/` только `.gitkeep`; опасность D-001 воспроизведена на живом проекте (T-021) |
| D-003 | гейты требуют `design.md` и `tasks.md` | проверено тремя негативами F5 в sandbox-клоне |
| D-005 | инъекция guidance проверяется скриптом | проверены оба пути: статический скан и сверка `operationGuidance` |
| D-006 | падение без CLI, opt-out переменной | проверено в `PATH` без CLI: exit 2, `ALLOW_MISSING_OPENSPEC=1` — exit 0 |
| D-008 | узкие правила распознавания F2/F9 | F2 подтверждён; F9 не сходится со своим же сценарием — T-018 |
| R-002 | очистка в повторном init живого проекта | воспроизведён на живом проекте (T-021); остаётся открытым |
| R-003 | хрупкость проверки инъекции | подтверждена частично: легальный переотступ конфига ломает подсчёт (T-023) |

## Трассировка критериев

Все команды выполнялись в этом рабочем дереве и во временных клонах вне
репозитория (`/tmp/verify-harden/*`), репозиторий не изменялся.

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | проверка инъекции guidance | `sh scripts/check-config-injection.sh`; `openspec instructions apply` и `archive --json`; `openspec new change` в живом репозитории | pass | stderr `openspec instructions` пуст, `openspec new change` не печатает «ignoring this operation's guidance»; `operationGuidance`: apply 7, archive 5; скрипт печатает «guidance reaches the CLI for apply and archive». В спеке и AC-1 записано «4 для archive», конфиг объявляет 5 — устаревшее число, все 5 записей доходят (T-020) |
| AC-2 | описание, начинающееся с «Нет» | прямой вызов `is_placeholder`/`is_substantive`; `--gate frame` с `T-001` = «Нет теста на пустое имя»; отдельно «нет» с ID и без ID | pass | «Нет теста на пустое имя» и «No retry on timeout» — не маркеры, гейт `OK`; «Нет задач и решений», «нет cover для ветки» — тоже текст; «нет»/«нет задач»/«нет рисков»/«нет входов»/«—»/«–»/«n/a» — маркеры; «нет» с ID даёт «ID без описания» (error при `status: complete`, warning при draft) |
| AC-3 | падение validate | клон с невалидным изменением `bad-change`: `make openspec` и `make check` | pass | `openspec validate --all --strict` → «Totals: 6 passed, 1 failed»; `make openspec` → exit 2, `make: *** [openspec] Error 1`; `make check` → exit 2 (падает на той же цели) |
| AC-4 | архивация изменения без пройденного цикла | `sh scripts/archive-change.sh` на изменении без `feedback/` и на изменении с одним `00-frame.md`; grep инструкций | pass | оба прогона exit 1 («каталог feedback не найден…», «обязательный артефакт шага отсутствует»), каталоги остались в `changes/`, в `changes/archive/` не попали; AGENTS/SKILL/README/config/чартеры ссылаются на хелпер, прямой `openspec archive` упомянут только как обход гейта. Проверка архивов в make/CI сделана через `--archived-only`, а не через буквально названный в AC `--all --include-archive --final` (T-020) |
| AC-5 | гейт plan без design.md | sandbox-клон: `--gate plan` без `design.md`; `--gate apply` без `tasks.md` и с `tasks.md` без пунктов; `--final` и `--gate archive` с незакрытым пунктом | pass | «гейт plan требует design.md»; «apply требует tasks.md хотя бы с одним пунктом `- [ ] T-001`» (и при отсутствии, и при нуле пунктов); «в финальной проверке tasks.md содержит незакрытые задачи: 1» на `--final` и `--gate archive`; позитив с `design.md` и закрытыми пунктами — `OK` |
| AC-6 | чистый `openspec/` после инициализации | свежий клон → `./scripts/init-project.sh --tools none --no-animation`; повторный запуск; `--keep-template-artifacts`; `openspec validate --all` | pass | до init 44 файла под `openspec/`; после — только `specs/.gitkeep`, `changes/archive/.gitkeep`, `config.yaml`, `schemas/.gitkeep`, каталоги сохранены; повтор: «No template artifacts to remove»; флаг сохранил все 44 и напечатал «Kept template artifacts»; `openspec validate --all` → «No items found to validate», exit 0. Отчёт печатает 40 удалённых путей |
| AC-7 | блокирующие версии | чтение `.github/workflows/validate.yml` и README | pass | матрица `openspec-version: ["2.1.1", "2.2.0"]` без `continue-on-error`; джоб `validate-latest` с `continue-on-error: true` и комментарием «It never blocks a PR»; README: «2.1.x, 2.2.x (CI: 2.1.1 и 2.2.0)». Джобы в GitHub Actions локально не исполнялись — проверена только структура workflow |
| AC-8 | CLI установлен как devDependency | клон с `node_modules/.bin/openspec` при `PATH` без глобального CLI; `PATH` без любого CLI; `ALLOW_MISSING_OPENSPEC=1` | pass | проектный CLI найден: `make openspec` exit 0, `init-project.sh` exit 0; без CLI `make openspec` exit 2 с тремя вариантами установки, `make check` exit 2; `ALLOW_MISSING_OPENSPEC=1 make openspec` → «skipping (ALLOW_MISSING_OPENSPEC=1)», exit 0 |
| AC-9 | сравнение в тексте | прямой вызов `is_substantive`; `--gate build` с доказательством «retry < 3 s, timeout > 5 s»; `--gate apply` с такой фразой в `proposal.md` | fail | `is_substantive("retry < 3 s, timeout > 5 s", min_length=8)` → `False`; `--gate build` → «задача done без содержательного доказательства»; `--gate apply` → «apply требует содержательный proposal.md». Причина — `TEMPLATE_PLACEHOLDER_RE = <[^<>\n]{1,80}>` склеивает пару сравнений в один «плейсхолдер»; одиночное «timeout < 3 s» и «время ответа > 200 мс» проходят. Дефект T-018 |
| AC-10 | пустой проект и новая задача | чтение `.agents/skills/feedback-loop/SKILL.md` и `AGENTS.md` | pass | `## Intake` в SKILL.md с четырьмя шагами: `openspec new change <name>` → proposal (product-owner) → дельта `specs/<capability>/spec.md` → `--gate frame`; в AGENTS.md строка `Intake` в таблице шагов и отдельная секция `### Intake` |
| AC-11 | правило в конфигурации проекта | чтение `rules.proposal` в `openspec/config.yaml` и зоны ответственности/DoD в `.agents/agents/product-owner.md` | pass | `rules.proposal` — 4 правила, включая «Сохраняй заголовки коробочного шаблона `## Why` и `## What Changes`»; чартер PO называет оба заголовка в таблице зон и в DoD для proposal |
| AC-12 | файл шага ещё не создан | sandbox: `10-plan.md` с `consumes: design.md` при отсутствующем `design.md`; архивный цикл с битым `consumes`; `--archived-only` | fail | для `design.md` сообщение «consumes указывает на путь, который не разрешается в этом изменении» — не «ещё не создан»; «ещё не создан» появляется только для путей `feedback/iter-NN/NN-*.md`; для архивных циклов `validate_consumes` не вызывается вовсе, поэтому сообщения «путь не разрешается в архивном цикле» не существует. Сценарий «архивный цикл» не реализован. Дефект T-019 |
| AC-13 | store в конфигурации проекта | клон с `store: my-store` в `openspec/config.yaml`: `--all`, `--final`, `--gate frame`, `--path examples/feedback --final` | pass | `--all`, `--final`, `--gate` → exit 1 с текстом «проект объявляет store «my-store»: валидатор ищет цикл в `<root>/openspec/changes` и не умеет резолвить store; используйте --path»; `--path examples/feedback --final` → `OK (0 warning(s))` |
| AC-14 | hex-подстрока в тексте | прямой вызов `is_commit_ref`; waiver-клон с шаблонными строками ledger, `--gate apply`; чтение `.githooks/pre-commit` | pass | «fixed in cafe1234 build» и «нет коммита 1234567» → не ссылка; `7cece4d`, `a1b2c3d`, «`7cece4d`», `#42`, `/pull/42`, 40-hex → ссылка; hook пишет «the escape hatch is not recorded anywhere», в рантайме только «skipping feedback-loop check»; waiver-гейт `OK: apply gate passed` без warning'ов о placeholder-строках. Мелкое расхождение: ячейка, начинающаяся с «—», считается маркером (T-022) |
| AC-15 | advisory проба latest | `VERSION`, раздел 0.5.0 в `CHANGELOG.md`, `make check` | pass | `VERSION` = `0.5.0`; раздел «[0.5.0] - 2026-11-29» с Fixed/Added/Changed/Migration и тремя миграционными пунктами; `make check` exit 0. Отдельного сценария спеки у AC-15 нет (релизная гигиена) — трассировка формальна, это T-020 |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-001 | ужесточение гейтов на текущем дереве: `--all`, `--archived-only`, `--path examples/feedback --final`, `make check` | не подтвердился на этом изменении: `--all` — `OK (2 warning(s))` (только ещё не созданные 30-verify и 40-learn), `--archived-only` — `OK (0 warning(s))`, эталон — `OK (0 warning(s))`, `make check` exit 0 |
| R-002 | живой проект: init → своё изменение + своя спекта → повторный `init-project.sh` без флага | подтвердился: удалены `openspec/changes/my-user-feature/{.openspec.yaml,NOTES.md}` и `openspec/specs/my-capability/spec.md`, в отчёте они названы «template artifact(s)», предупреждения нет. Единственная защита — README, CHANGELOG и флаг. T-021 |
| R-003 | проверка инъекции: позитив на текущем конфиге, негатив на раскавыченном элементе, негатив со сломанным типом элемента, легальный переотступ | частично: статический скан ловит незакавыченный «: » (exit 1 с номером строки), сверка `operationGuidance` ловит отброшенную guidance (exit 1, операция названа); но легальный переотступ списка ломает подсчёт («declares 0 guidance entries», exit 1). T-023 |
| R-004 | локально доступен только CLI 2.1.1; матрица 2.2.0 есть в workflow | не проверен в этом прогоне: 2.2.0 не устанавливался, джобы CI не исполнялись. Остаётся открытым до прогона в CI |
| R-005 | `PATH` без openspec: `make openspec`, `make check`; затем `ALLOW_MISSING_OPENSPEC=1` | смягчение работает: exit 2 с текстом «install it globally / add it as a devDependency / or set ALLOW_MISSING_OPENSPEC=1», с переменной exit 0 и явное сообщение о пропуске |
| R-006 | после init проверено, что каталоги и `.gitkeep` сохранены; CI-шаг «Test bootstrap script» проверяет `find openspec/specs openspec/changes -type f ! -name .gitkeep` | не подтвердился: каталоги на месте, `.gitkeep` сохранены, `openspec validate --all` после очистки exit 0, CI-проверка присутствует |

## Задачи

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| T-018 | `is_substantive` отвергает содержательный текст с парой знаков сравнения: `TEMPLATE_PLACEHOLDER_RE = <[^<>\n]{1,80}>` склеивает `< … >` через запятую в «плейсхолдер». Ломает AC-9, сценарий «сравнение в тексте», обещание CHANGELOG про F9 | high (блокирующий) | developer | open | `python3 -c` с `is_substantive("retry < 3 s, timeout > 5 s", min_length=8)` → `False`; в клоне заменить доказательство в `20-build.md` на эту фразу → `--gate build` exit 1 «задача done без содержательного доказательства»; добавить «Задержка ответа < 3 s, размер ответа > 5 MB.» в `proposal.md` → `--gate apply` exit 1 «apply требует содержательный proposal.md». Чинится сужением регекса (не начинать плейсхолдер с пробела/цифры или требовать отсутствия «, » внутри) либо снятием проверки с текста proposal целиком |
| T-019 | Сообщения `consumes` не реализуют сценарии спеки: для `design.md` (и любого не-`feedback/iter-NN`) печатается «не разрешается в этом изменении», а не «ещё не создан»; для архивных циклов `validate_consumes` не вызывается, поэтому сообщения «путь не разрешается в архивном цикле» не существует. AC-12 fail | medium | developer | open | клон, удалить `design.md` при `consumes: design.md` в `10-plan.md` → `--gate plan` печатает «…не разрешается в этом изменении: «design.md»»; добавить `consumes: ../nowhere/proposal.md` в артефакт архивного цикла → `--archived-only` → `OK (0 warning(s))`, предупреждения нет. Решение: либо расширить «ещё не создан» на артефакты шага Plan/Build, либо переписать сценарии спеки под фактическое поведение |
| T-020 | Текст спек и AC расходится с реализацией: (1) AC-1 и сценарий «проверка инъекции guidance» требуют 4 записи archive, конфиг объявляет 5 и CLI применяет 5; (2) AC-4 и сценарий «архив в общем прогоне» называют `--all --include-archive --final`, фактически make и CI используют `--archived-only`; (3) у AC-15 нет сценария спеки, строгий гейт требует непустой сценарий | medium | product-owner | open | `python3`-подсчёт записей `guidance` по конфигу → `{'apply': 7, 'archive': 5}`; `grep archive-check Makefile` → `--archived-only`; `grep -n "AC-15" 00-frame.md` и перечень `Scenario:` в трёх дельтах — совпадения нет |
| T-021 | Повторный `init-project.sh` в живом проекте молча удаляет пользовательские спеки и изменения и называет их «template artifact(s)». Реализует R-002; поведение задокументировано (README, CHANGELOG, design D-001), но машинной защиты нет | high (последующая работа) | developer | open | клон → init → `openspec new change my-user-feature` + `openspec/specs/my-capability/spec.md` → повторный `./scripts/init-project.sh --tools none --no-animation` → оба удалены, отчёт «Removed 3 template artifact(s)». Предложение: отличать артефакты шаблона от пользовательских (по списку известных спек/циклов) и отказываться без флага или `--force` |
| T-022 | `is_placeholder` считает маркером любую ячейку, начинающуюся с «—»/«–» (`text.startswith`), тогда как спека требует, чтобы маркером была целая ячейка | low | developer | open | `is_placeholder("— см. T-002")` → `True`; в `00-frame.md` заменить описание `T-001` на «— см. T-002» → `--gate frame` при `status: complete` даёт «ID без описания». Ожидаемо: строка содержательная |
| T-023 | `check-config-injection.sh` привязан к точному 6-пробельному отступу: подсчёт «объявленных» записей читает только `^    guidance:$` и `^      - `. Легальный YAML-переотступ даёт ложное падение | low | developer | open | в копии проекта переотступить элементы `guidance` на 8 пробелов (валидный YAML) → `sh scripts/check-config-injection.sh` → «‘apply’ declares 0 guidance entries but the CLI applied 7», exit 1. Предложение: считать по YAML-парсеру, а не по префиксам |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-013 | no-release: 0.5.0 не выпускать до исправления T-018 (блокирующий) и выравнивания T-019/T-020; T-021…T-023 можно отложить во вход следующего цикла | AC-9 не выполнен на сценарии из собственной спеки изменения: содержательное доказательство и proposal с парой сравнений отвергаются — это ровно тот класс дефекта, который F9 закрывает, а CHANGELOG обещает обратное. AC-12 и текст AC-1/AC-4 расходятся с реализацией, поэтому приёмка по этим критериям формально не подтверждена | release с принятым долгом (T-018/T-019 как вход следующего цикла, аналог D-015 в архивном цикле 2026-11-27); release после правки одной регулярки без выравнивания спек | proposed |

## Риски

Остаточные риски после проверки.

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-002 | повторный init в живом проекте удаляет пользовательские спеки и изменения; защита только документацией и флагом | medium | high | T-021: машинное отличие артефактов шаблона от пользовательских; до этого — предупреждение в README и CHANGELOG | developer | open |
| R-004 | совместимость с CLI 2.2.0 в этом прогоне не проверена (локально 2.1.1, джобы CI не исполнялись) | medium | medium | блокирующая матрица CI; при первом PR прогнать `validate` на 2.2.0 | developer | open |
| R-007 | если выпустить 0.5.0 с T-018/T-019, фреймворк продолжит ложно отвергать содержательный текст и обещать сообщения `consumes`, которых нет | high | medium | не выпускать до исправления T-018 и выравнивания T-020 | developer | open |
| R-008 | `check-config-injection.sh` ложно падает на легальном переотступе конфига, что учит обходить проверку | low | low | T-023: считать записи YAML-парсером | developer | open |

## Доказательства

Окружение: macOS, Python 3.9.6, OpenSpec CLI 2.1.1 (`/Users/maxiller/.local/bin/openspec`).
Все негативы выполнялись на временных клонах в `/tmp/verify-harden/` и на копиях
`openspec/config.yaml`; негативы следов не оставили — в рабочем дереве изменены только
этот артефакт и `feedback/ledger.md`.

- Автотесты: `python3 -m unittest discover -s scripts/tests -v` → `Ran 94 tests`, `OK`.
- Валидатор по дереву: `python3 scripts/verify-feedback.py --all` → `OK (2 warning(s))`
  (только «артефакт шага ещё не создан» для 30-verify и 40-learn до создания этого файла).
- Архивы: `python3 scripts/verify-feedback.py --archived-only` → `OK (0 warning(s))`.
- Эталон: `python3 scripts/verify-feedback.py --path examples/feedback --final` →
  `OK (0 warning(s))`.
- OpenSpec: `openspec validate --all --strict` → `Totals: 6 passed, 0 failed (6 items)`.
- Регрессия: `make check` → exit 0 (94 теста, эталон, отчёт, `validate --all --strict`,
  `check-config-injection`, smoke гейтов `OK: fresh-change gate smoke passed`,
  `--archived-only` `OK (0 warning(s))`); прогон не оставил изменений в дереве.
- Инъекция guidance: `sh scripts/check-config-injection.sh` → «guidance reaches the CLI
  for apply and archive», exit 0. Негатив (раскавыченный элемент с «: » в копии) → exit 1,
  «line 51: an unquoted value contains ": "…». Негатив на динамический путь (элемент
  `- 42` вместо строки) → exit 1, «CLI dropped operation guidance for 'apply'».
- F5: sandbox-клон, изменение с полным циклом; удалён `design.md` → «гейт plan требует
  design.md»; удалён `tasks.md` → «apply требует tasks.md хотя бы с одним пунктом»;
  `tasks.md` без пунктов → та же ошибка; `- [ ]` в закрытом цикле → `--final` и
  `--gate archive`: «в финальной проверке tasks.md содержит незакрытые задачи: 1».
- F6: свежий клон (44 файла под `openspec/`) → init → только `.gitkeep` (+ `config.yaml`,
  `schemas/.gitkeep`); повтор idempotent («No template artifacts to remove»); флаг
  `--keep-template-artifacts` сохранил 44 файла; `openspec validate --all` после очистки
  exit 0. Негатив живого проекта — воспроизведение T-021 (см. R-002).
- F4: `sh scripts/archive-change.sh incomplete-cycle` → exit 1, «каталог feedback не найден»;
  `sh scripts/archive-change.sh partial-cycle` (только `00-frame.md`) → exit 1, 11 ошибок
  («обязательный артефакт шага отсутствует», «шаг … не complete»); оба каталога остались
  активными.
- F3/F8: клон с `bad-change` → `make openspec` exit 2, `make check` exit 2; `PATH` без CLI →
  `make openspec` exit 2 и `make check` exit 2, текст с тремя вариантами установки;
  `ALLOW_MISSING_OPENSPEC=1` → exit 0; только `node_modules/.bin/openspec` → `make openspec`
  exit 0 и init exit 0.
- F13: клон с `store: my-store` → `--all`, `--final`, `--gate frame` exit 1 с объяснением;
  `--path examples/feedback --final` → `OK (0 warning(s))`.
- F2/F9/F14 на границах: `is_placeholder` («Нет теста на пустое имя», «No retry on timeout»
  → не маркер; «нет», «нет задач», «нет рисков», «нет входов», «—», «–», «n/a» → маркер);
  `is_substantive` («время ответа > 200 мс», «timeout < 3 s» при `min_length=8` → текст;
  `<change>`, `<NN>`, `<имя изменения>` → шаблон; «retry < 3 s, timeout > 5 s» → ложно
  шаблон); `is_commit_ref` («fixed in cafe1234 build», «нет коммита 1234567» → не ссылка;
  `7cece4d`, `a1b2c3d`, `#42`, `/pull/42` → ссылка).
- AC-10/AC-11/AC-15: чтение `SKILL.md` (`## Intake`, 4 шага), `AGENTS.md` (строка и секция
  Intake), `rules.proposal` (4 правила с `## Why`/`## What Changes`), чартера PO, `VERSION`
  (0.5.0), раздела 0.5.0 в `CHANGELOG.md`.
- AC-7: чтение `.github/workflows/validate.yml` (матрица 2.1.1/2.2.0, `validate-latest` с
  `continue-on-error: true`, `--archived-only`, `check-config-injection`, проверка чистого
  `openspec/` после init) и README (диапазон 2.1.x–2.2.x). Джобы CI не исполнялись.

Не выполнялось: прогон CI в GitHub Actions, установка и проверка CLI 2.2.0, Windows.

## Передача в Learn

- Достигнуты ли критерии приёмки: 13 из 15 (AC-1…AC-8, AC-10, AC-11, AC-13, AC-14, AC-15),
  из них AC-1 и AC-4 — с расхождением текста спеки и реализации (T-020). AC-9 и AC-12 —
  fail, дефекты T-018 и T-019.
- Что осталось непокрытым и почему: AC-7 подтверждён только чтением workflow (нет доступа к
  GitHub Actions); совместимость 2.2.0 локально не проверялась (R-004); Windows не
  прогонялся.
- Рекомендация по релизу: no-release до исправления T-018 и выравнивания T-020; T-019
  можно закрыть текстом спеки, если поведение признано достаточным.
- Главные риски: R-007 (0.5.0 унаследует ложный отказ правила F9), R-002/T-021 (повторный
  init удаляет пользовательские данные), R-003/T-023 (хрупкость проверки инъекции).
- Операционное: этот файл попадает под template-only игнор (`.gitignore`: `openspec/changes/`),
  как и остальные артефакты цикла; при коммите его нужно добавлять через `git add -f`,
  иначе verify останется только в рабочем дереве.

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [ ] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] Если объявлен `x-verify-stages`, все стадии имеют вердикт; `skip` обоснован, `fail` отсутствует.
- [x] `ledger.md` обновлён.
