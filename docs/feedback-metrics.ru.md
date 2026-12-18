> [Read in English: docs/feedback-metrics.md](feedback-metrics.md)

# Метрики feedback-loop

Пилот: 3–5 эквивалентных изменений до и после внедрения P0/P1. Замеряются на
архивных изменениях, чтобы не влиять на текущую работу.

## Метрики

| Метрика | Определение | Источник | Цель |
| --- | --- | --- | --- |
| Полнота ledger | Доля изменений, где все шаги, ID и обязательные поля заполнены; знаменатель: все изменения | отчёт (`validator_pass_rate`) | ≥ 90% |
| Трассировка критериев | Доля критериев приёмки, отслеженных в verify; знаменатель: все критерии frame | отчёт (`traceability_rate`: `criteria_traced` / `criteria_total`) | 100% |
| Воспроизводимость доказательств | Доля задач `done` с содержательным доказательством и ссылкой на коммит; знаменатель: задачи `done` | отчёт (`evidence_rate`: `evidence_reproducible` / `evidence_done`) | 100% |
| Обход процесса | Доля изменений `bypassed` (закрытые задачи без `feedback/`) и waiver без основания `trivial`; знаменатель: все изменения | отчёт (`not_started`, `waiver_rate`) | 0% |
| Самоподтверждение | Доля verify, где верификатор совпал с автором Build/Plan; знаменатель: все изменения | отчёт (`self_verifications`) | 0% |
| Готовность к архиву | Доля изменений, проходящих `--final`; знаменатель: все изменения | отчёт (`ready_to_archive`) | Растёт |
| Время до verify | Время от Build complete до Verify complete; знаменатель: изменения с обеими отметками | отчёт (`time_to_verify_avg`) | Не растёт |
| Свежесть проверки | Доля завершённых verify, которые не старше проверенных frame/plan/build; знаменатель: изменения с пригодным завершённым verify (`n/a` вне него) | отчёт (`verify_freshness_rate`: `verify_freshness_fresh` / `verify_freshness_checked`) | 100% |
| Полнота стадий | Доля изменений с `x-verify-stages`, где все объявленные стадии имеют вердикт; знаменатель: изменения, объявившие стадии (`n/a` вне него) | отчёт (`stage_completeness_rate`: `stage_completeness_complete` / `stage_completeness_declared`) | 100% |
| Дефекты после релиза | Дефекты, найденные вне цикла, на изменение | вручную — измеряются вне инструмента по определению | Снижается |

## Как собирать

- Автоматически: `python3 scripts/feedback-report.py --all --include-archive`
  (или `--json` для машинной обработки). Отчёт считает полноту ledger,
  трассировку критериев, воспроизводимость доказательств, самоподтверждение,
  долю waiver, долю `not-started`/`bypassed`, готовность к архиву
  (`ready_to_archive`), время до verify, свежесть проверки и полноту стадий.
  Валидность считается без `--final`, поэтому незавершённое изменение не
  выглядит «сломанным».
- Строгая проверка формы и гейтов: `python3 scripts/verify-feedback.py --all --include-archive`.
- Свежесть и стадии также проверяются гейтом: `--gate verify` падает, если
  `updated` verify старше build/plan/frame, и если объявленная стадия
  отсутствует или имеет `fail`/необоснованный `skip`. Отчёт читает те же
  правила и применяет их и к архивным циклам, поэтому у обеих метрик есть
  знаменатель.
- Гейт шага: `python3 scripts/verify-feedback.py --change <change> --gate <step>`
  (`frame|plan|build|verify|learn`).
- Гейт перед `apply`: `python3 scripts/verify-feedback.py --change <change> --gate apply`.
- Гейт перед архивом: `--gate archive` (равен `--final`).
- Вручную: выборочная проверка 2–3 изменений на воспроизводимость доказательств.
- Результаты пилота записывать в таблицу с колонками «до», «после», «вывод».

### Поля в `--json`

Конверт содержит `changes` (один объект на изменение) и `summary`. На изменение:
`name`, `path`, `mode`, `validator_passed`, `ready_to_archive`, `errors`,
`warnings`, `iterations`, `steps_total`, `steps_complete`, `self_verifications`,
`criteria_total`, `criteria_traced`, `evidence_done`, `evidence_reproducible`,
`tasks_open`, `risks_open`, `time_to_verify_days`, `verify_fresh`,
`stages_complete`. Метрика без знаменателя равна `null` в обоих выводах и
печатается как `n/a`.

В summary каждая доля — это `*_rate` (0–1 или `null`, если знаменатель пуст):
`waiver_rate`, `validator_pass_rate`, `traceability_rate`, `evidence_rate`,
`verify_freshness_rate`, `stage_completeness_rate`. Рядом лежат счётчики:
`changes`, `waivers`, `not_started`, `ready_to_archive`, `self_verifications`,
`tasks_open`, `risks_open`, `verify_freshness_fresh`, `verify_freshness_checked`,
`stage_completeness_complete`, `stage_completeness_declared`,
`time_to_verify_avg`.

## Базовая линия (baseline)

Зафиксируйте первый автоматический отчёт до внедрения изменений и храните его
рядом с результатами пилота — это «до». Пример запуска по всем циклам, включая архив:

```sh
python3 scripts/feedback-report.py --all --include-archive
```

## Критерий успеха пилота

Процесс считается внедрённым, если полнота ledger ≥ 90%, трассировка 100%,
самоподтверждение 0% и обход процесса объяснён waiver'ами.
