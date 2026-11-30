# Данные модуля эксплуатации для аналитики

## Работы: `GET /api/maintenance`
Ответ `{items, total}`; параметры `skip`, `limit` (до 200), `branch_id`, `status`, `work_type_id`,
`equipment_id`, `date_from`, `date_to` (по `planned_date`). Видимость зависит от роли токена.

| Поле | Тип | Смысл |
|---|---|---|
| `id`, `branch_id` | число | работа и отделение |
| `kind` | строка | стабильный код вида работы, не меняется при переименовании |
| `work_type_name` | строка | название для интерфейса |
| `equipment_name` | строка или null | оборудование, если привязано |
| `planned_date` | ГГГГ-ММ-ДД | плановый срок |
| `status` | `planned`, `in_progress`, `done`, `cancelled` | статус |
| `is_overdue` | true/false | `planned_date` раньше сегодня и статус `planned` или `in_progress` |

Коды демо-видов работ: `cleaning`, `maintenance`, `meter_verification`, `repair`.

## Просрочки: `GET /api/maintenance/overdue?days=7`
`{today, overdue, upcoming, overdue_count, upcoming_count}`.

## Аномалии генератора: `data/demo/anomalies.json`
36 меток: `consumption` 20 (`water_leak` 7, `electricity_growth` 7, `summer_heating` 6),
`data_gap` 6 (`missing_reading`), `overdue` 10 (`overdue_task`, на 28.11.2026).

## Как считать расход по демо-данным
Показания накопительные, дробные, на 1-е число месяца. Расход месяца = разность соседних показаний.
`months` в метке — месяц расхода. После пропуска разность покрывает два месяца.
Расход по счётчикам: `GET /api/consumption?branch_id&year&month`.
`GET /api/readings/analytics/branch/{id}/monthly` считает расход через модуль аналитики и отдаёт пропуски в `data_gaps_by_type`.
