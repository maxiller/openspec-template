---
step: verify
iteration: 01
change: harden-openspec-integration
role: tester
verifier: GLM 5.3 (zed agent, tester-субагент)
independent: true
status: complete
# consumes: пути относительно корня изменения (openspec/changes/<change>/)
consumes:
  - feedback/iter-01/20-build.md
  - feedback/iter-01/00-frame.md
  - feedback/ledger.md
  - specs/
produces: iter-01/30-verify.md
next: 40-learn.md
---

# Verify: harden-openspec-integration

> Перед началом прочитайте `.agents/agents/tester.md`.

## Независимость проверки

- [x] Верификатор не участвовал в Build этого изменения.
- Верификатор: GLM 5.3 (zed agent, tester-субагент).
- Автор Build: GLM 5.3 (zed agent).
- Как обеспечена независимость: проверка выполнена в отдельном контексте —
  независимом субагенте с чистой историей; Build получен только как артефакт
  (20-build.md, ledger, коммиты), рассуждения автора Build не передавались;
  все доказательства воспроизводились заново, включая негативные сценарии на
  изолированном тест-стенде вне репозитория.

## Учтённые входы

| ID | Что | Как учтено |
| --- | --- | --- |
| T-012 | E2E-джоба полного цикла (deferred, iter-02) | подтверждено отложение: E2E-джобы в workflow нет (AC-13 не подтверждён, перенос по D-015 корректен) |
| T-013 | Хелпер скаффолдинга (deferred, iter-02) | подтверждено отложение: хелпера в scripts/ нет (AC-14 не подтверждён, перенос по D-015 корректен) |
| R-008 | Новые CI-шаги не прогонялись в GitHub Actions | сверены тексты шагов workflow с дизайном; локально воспроизведены init-сценарии; риск оставлен открытым для первого пуша ветки |
| R-001 | Ужесточение проверок вскрыло скрытые дефекты | прогнаны `--all` и `--path examples/feedback --final` — зелёные; единственное ложное срабатывание закрыто D-016; статус риска переведён в closed |
| D-015 | Перенос T-012/T-013 в iter-02 | трассировка AC-13/AC-14 помечена «не подтверждён (осознанно)» |
| D-016 | Сужение проверки «ID без описания» до колонки ID | негативный сценарий AC-10 воспроизведён на стенде: срабатывание точное, ложных срабатываний на валидных текстах нет |

## Трассировка критериев

«Сценарий спеки» — заголовок из `specs/` изменения. Все команды выполнялись
реально на HEAD f3ea677; негативные сценарии — на изолированном тест-стенде
во временном каталоге (вне репозитория).

| Критерий приёмки | Сценарий спеки | Проверка | Результат | Доказательство |
| --- | --- | --- | --- | --- |
| AC-1 | apply с валидным waiver | стенд: изменение fix-typo с валидным waiver.md (reason содержательный, decision D-001 accepted в ledger, skip_specs: true); `verify-feedback.py --root <стенд> --change fix-typo --gate apply` | подтверждён | `OK: apply gate passed`, exit 0 |
| AC-2 | apply с некорректным waiver | стенд: bad-waiver с пустым `reason`; тот же гейт | подтверждён | 2 ошибки, обе называют поле: «waiver: не заполнено поле «reason»», exit 1 |
| AC-3 | скопированный цикл из другого изменения | стенд: каталог `changes/alpha`, frontmatter `change: beta`; `--gate frame`. Позитив: каталог `gamma`, `change: gamma` | подтверждён | негатив: «change «beta» не совпадает с каталогом «alpha» (скопированный артефакт?)», exit 1; позитив: `OK: frame gate passed` |
| AC-4 | в документации нет несуществующих команд | `grep -rEn 'openspec (propose\|apply)\b' README.md AGENTS.md CONTRIBUTING.md docs/ .agents/skills/feedback-loop/SKILL.md openspec/config.yaml | grep -v 2.1.1 ...` + `openspec --help` + поиск `archive -y` | подтверждён | grep пуст; в `openspec --help` (2.1.1) нет команд propose/apply; `archive -y` упомянут в README.md:247, AGENTS.md:51, SKILL.md:33 |
| AC-5 | гейт шага не требует чужих артефактов | unittest `test_gate_frame_does_not_require_design_or_tasks` + grep контракта «Поэтапное владение» и отсутствия запрета /openspec-propose | подтверждён | тест ok; контракт в AGENTS.md/README.md/SKILL.md; «перегенерация не требуется и не запрещается» |
| AC-6 | CLI отсутствует или устарел | стенд: PATH без openspec → явная ошибка с требуемой версией; фейковый CLI 2.0.9 → ошибка с фактической и требуемой версией, exit 1, до побочных эффектов; unit-матрица parse_cli_version/meets_minimum; текущий CLI 2.1.1 без предупреждений | подтверждён | «error: openspec CLI not found (required 2.1.0 +)»; «error: openspec CLI 2.0.9 is older than the required minimum 2.1.0», exit 1; матрица OK |
| AC-7 | skillsScope уже активен | tmp-копия шаблона: двойной `python3 scripts/init_project.py --scope project --tools github-copilot` | подтверждён | второй прогон exit 0: «skillsScope: project already active», «git hooks already configured», hooksPath не изменился (.githooks), ложных warnings нет |
| AC-8 | скиллы после инициализации | tmp-проект после init: `ls .agents/skills/openspec-*` + `git check-ignore`; сверка с README; CI-шаг «Test bootstrap script (project scope with skills)» | подтверждён | 6 openspec-* скиллов существуют, не игнорируются; состояние соответствует README (различие шаблон/проект); CI-шаг в validate.yml:81–95 |
| AC-9 | openspec update в CI | ревью шага «openspec update must not touch framework» в validate.yml:97–115 (хэши framework-файлов до/после update, diff → error); локальный прогон шага заявлен Build | подтверждён частично (код шага) | шаг соответствует дизайну; в GitHub Actions не прогонялся — R-008 open |
| AC-10 | строка с ID и пустой задачей | стенд: ledger со строкой `\| T-200 \| 1 \| (пусто) \| ...`: `--final` (strict) и `--gate frame` (draft); позитив: «нет» без ID; регресс `--path examples/feedback --final` | подтверждён (см. T-019) | strict: ошибка «ID без описания — заполните колонку или уберите строку»; draft-гейт: warning (by design D-006); «нет» без ID ошибкой не является; examples — OK |
| AC-11 | ledger без обязательных секций | стенд: change delta, ledger без секции «Риски»; `--gate apply` | подтверждён | «ledger.md: нет секции «Риски»», exit 1 — секция названа |
| AC-12 | тот же агент верифицирует свою сборку | unittest `test_verify_independence_checkbox_and_evidence`; ревью `has_independence_context` (чекбокс + содержательное «Как обеспечена независимость»); настоящий 30-verify сам проходит проверку | подтверждён | тест ok; author==verifier без контекста — ошибка, с контекстом — warning; настоящий артефакт содержит описание контекста |
| AC-13 | полный цикл в CI | `grep e2e/lifecycle .github/workflows/validate.yml` | не подтверждён (осознанно) | E2E-джобы нет — T-012 deferred в iter-02 по D-015; frame допускал перенос |
| AC-14 | создание нового изменения хелпером | поиск хелпера в scripts/ | не подтверждён (осознанно) | хелпера нет — T-013 deferred в iter-02 по D-015; `openspec new change` создаёт каталог |
| AC-15 | гейт на шаблонных consumes | unittest `test_template_consumes_resolve_from_change_root` + ревью `consumes:` во всех 5 шаблонах | подтверждён | тест ok; consumes — относительные пути от корня изменения; предупреждений нет |
| AC-16 | упомянутый флаг существует | grep `--install-hooks` по scripts/.githooks/README/CONTRIBUTING/AGENTS/Makefile; `--no-hooks` в argparse init_project.py; заголовки pre-commit (core.hooksPath) и init-project.sh | подтверждён | несуществующих флагов нет; заголовки соответствуют реальной справке |

## Проверенные риски

| Риск из ledger | Как проверен | Результат |
| --- | --- | --- |
| R-001 | прогон `verify-feedback.py --all` и `--path examples/feedback --final` на HEAD; негативные сценарии на стенде не дали ложных срабатываний на валидных состояниях | реализовался частично в Build (закрыто D-016); по итогам Verify — закрыт |
| R-005 | настоящий 30-verify заполнен по правилу D-008: контекст описан содержательно, independent: true, чекбокс проставлен | риск под контролем |
| R-008 | сверка текстов шагов validate.yml (update-защита, project-scope скиллы, grep) с дизайном; init-сценарии воспроизведены локально | остаётся открытым до первого зелёного пуша в Actions |
| R-002/R-003/R-004/R-006/R-007 | статусы и смягчения Build приняты; критические смягчения подтверждены (workflow-шаг обновления, контракт владения, D-015) | без изменений, статусы корректны |

## Задачи

Дефекты, найденные при Verify. Ничего в коде не исправлялось — только фиксация.

| ID | Задача | Приоритет | Владелец | Статус | Воспроизведение |
| --- | --- | --- | --- | --- | --- |
| T-017 | Рассинхрон evidence в 20-build.md: заявлено 57 тестов, на HEAD f3ea677 фактически 64 (57 соответствует состоянию на 1e9c396; 9efb21d добавил 6 init-тестов, 4442a60 — ещё 1) | low | developer | open | `python3 -m unittest discover -s scripts/tests` → «Ran 64 tests»; 20-build.md «Доказательства»: «57 tests OK»; `git show 1e9c396:scripts/tests/test_init_project.py \| grep -c 'def test_'` = 6, на HEAD = 12 |
| T-018 | Статус R-001 в ledger оставлен open, хотя 20-build.md («Передача в Verify») заявляет «R-001 closed» — рассинхрон артефакт/реестр; закрыт Verify по факту зелёных прогонов | low | developer | open | ledger.md R-001 status=open на момент входа Verify; 20-build.md L131: «R-001 closed». Ожидание: Build обновляет статусы в ledger в том же шаге |
| T-019 | Текст спеки feedback-gates («Строка таблицы без описания — ошибка») требует ошибку безусловно; валидатор в не-final режиме гейта даёт warning для ledger-строк (по D-006/D-016) — уточнить формулировку спеки или поведение | low | developer | open | стенд: ledger со строкой `T-200` и пустой «Задачей» → `--gate frame` выдаёт warning (не ошибку), `--final` — ошибку; спецификация режима не описана в spec.md |

## Решения

| ID | Решение | Обоснование | Альтернативы | Статус |
| --- | --- | --- | --- | --- |
| D-017 | release: изменение готово к слиянию/архиву после Learn; дефекты T-017–T-019 низкого приоритета и не блокируют | все P0/P1-критерии (AC-1..AC-12) подтверждены воспроизводимыми проверками; AC-15/AC-16 подтверждены; AC-13/AC-14 осознанно отложены (D-015); ни одного блокирующего дефекта | no-release (не обосновано: блокирующих дефектов нет) | proposed |

## Риски

| ID | Риск | Вероятность | Влияние | Смягчение | Владелец | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| R-008 | Новые CI-шаги (update-защита, project-scope скиллы, grep) не прогонялись в GitHub Actions | низкая | среднее | первый пуш ветки — зелёный прогон Actions обязателен до archive; тексты шагов сверены Verify с дизайном | developer | open |
| R-009 | Дефекты T-017–T-019 (доки/формулировки) останутся незамеченными и уйдут в archive | средняя | низкое | закрыть или осознанно перенести в iter-02 на шаге Learn (вход следующего цикла) | product-owner | open |

## Доказательства

- Автотесты: `python3 -m unittest discover -s scripts/tests -v` — Ran 64 tests, OK (расхождение с заявкой 57 — T-017).
- Валидатор: `python3 scripts/verify-feedback.py --all` — OK (3 warnings: незавершённые шаги этого цикла + reconciliation tasks.md); `python3 scripts/verify-feedback.py --path examples/feedback --final` — OK (0 warnings).
- `openspec validate --all` — 1 passed, 0 failed; `make check` — зелёный (тесты, эталонный цикл, отчёт, validate, doctor).
- Отчёт: `python3 scripts/feedback-report.py --all --include-archive` — validator pass rate 100%, self-verifications 0.
- Отрицательные сценарии AC-1/AC-2/AC-3/AC-6/AC-10/AC-11 и позитивные контрсценарии — на изолированном стенде во временном каталоге (fixed-наблюдаемые выводы в трассировке выше); стенд уничтожается вместе с временной директорией.
- AC-7/AC-8 E2E: двойной init в tmp-копии шаблона (exit 0, идемпотентность, состояние скиллов соответствует README).
- Коммиты Build сверены: 1e9c396, 2150f54, 9efb21d, 4442a60, 192e2be, b7d823d, f3ea677 — присутствуют в истории на HEAD.
- Отклонение «feedback-артефакты не коммитятся» зафиксировано корректно: 20-build.md «Отклонения от плана» (строка 3) + CONTRIBUTING.md:83 (specs/ и changes/ игнорируются только в шаблоне; template-only блок .gitignore:14–22).

## Передача в Learn

- Достигнуты ли критерии приёмки: AC-1..AC-12, AC-15, AC-16 подтверждены (AC-9 — код шага подтверждён, прогон в Actions ожидает R-008); AC-13, AC-14 не подтверждены — осознанно отложены в iter-02 по D-015.
- Что осталось непокрытым и почему: полный прогон GitHub Actions (R-008 — нужен пуш ветки); E2E-джоба и хелпер (T-012/T-013, iter-02).
- Рекомендация по релизу: release (D-017) — блокирующих дефектов нет; T-017–T-019 закрыть или перенести в iter-02.
- Главные риски: R-008 (первый CI-прогон новых шагов), R-009 (низкоприоритетные дефекты уйдут в archive без решения).

## Гейт шага

- [x] Каждый критерий приёмки прослеживается до проверки.
- [x] Критичные и блокирующие дефекты закрыты.
- [x] Остаточные риски перечислены с владельцами.
- [x] Рекомендация release / no-release зафиксирована решением.
- [x] Проверка независима от автора Build.
- [x] `ledger.md` обновлён.
