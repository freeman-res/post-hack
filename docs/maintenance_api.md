# Модуль эксплуатации и справочников

## Запуск (порядок важен)
```
alembic upgrade head
python scripts/seed.py                    # демо-данные Арины
python data/generate_data.py --load       # синтетические данные, ID с 1000
pytest
```
Сейчас `seed.py` на чистой БД падает из-за типа `users.role`. До исправления у Арины
примените `fixes_for_arina.patch` и ещё раз выполните `alembic upgrade head`.

Демо-пользователи генератора: `demo1000@post.ru` (admin), `demo1001`–`demo1005` (региональные менеджеры),
`demo1006`–`demo1010` (руководители), `demo1011`–`demo1015` (сотрудники), `demo1016`–`demo1019` (техники).
Пароль `password123`.

## Для фронтенда (префикс /api, подробности в /docs)
| Маршрут | Что делает |
|---|---|
| GET, POST `/equipment`; GET, PATCH `/equipment/{id}`; GET `/equipment/{id}/history` | оборудование; архив: `{"is_archived": true}` |
| GET, POST `/maintenance`; GET, PATCH `/maintenance/{id}` | работы; список: `{items, total}` |
| POST `/maintenance/{id}/start`, `/complete`; GET `/{id}/history` | статусы и история; тело complete может быть `{}` |
| GET `/maintenance/calendar?date_from&date_to` | `{date_from, date_to, items}` |
| GET `/maintenance/overdue?days=7` | `{today, overdue, upcoming, overdue_count, upcoming_count}` |
| GET, POST `/contractors`; PATCH `/contractors/{id}` | подрядчики |
| GET, POST `/dictionaries/{kind}`; PATCH `/dictionaries/{kind}/{id}` | kind: `branch_types`, `resource_types`, `equipment_types`, `work_types` |
| GET, POST `/custom-fields`; PATCH `/custom-fields/{id}` | конструктор: `name, key, field_type, branch_type_id, is_required, is_active` |
| GET, PUT `/branches/{id}/custom-values` | значения в карточке отделения |

Статусы работ: `planned`, `in_progress`, `done`, `cancelled`. Просрочка приходит полем `is_overdue`: работа считается просроченной со следующего календарного дня после `planned_date`, если статус `planned` или `in_progress`. В день планового срока она не просрочена; `done` и `cancelled` никогда не просрочены.

Для аналитики в стандартном `GET /maintenance` доступны: `id`, `branch_id`, `planned_date`, `status`, `kind` (стабильный строковый код вида работы), `work_type_name` (название для UI), `equipment_name` (может быть `null`). Также сохраняются `work_type_id`, `equipment_id` и остальные поля для UI. `kind` генерируется при создании вида работы и не меняется при переименовании.
Периодичность: `once`, `daily`, `weekly`, `monthly`; следующий повтор создаётся при выполнении.
Оборудование: `active`, `repair`, `reserve`, `written_off`. Типы полей: `text`, `number`, `date`, `boolean`.
Даты: `ГГГГ-ММ-ДД`.

### Пользовательские поля в карточке отделения
GET возвращает все применимые поля, даже незаполненные, поэтому форму можно строить по ответу:
```json
[{"field_id": 1, "key": "seats", "name": "Мест", "field_type": "number", "is_required": false, "value": null}]
```
Сохранение: `PUT {"values": {"seats": 3}}`; `null` очищает. Ошибки: 422, `detail.fields.{ключ}`.

## Права (ожидают подтверждения)
| Роль | Чтение | Работы и оборудование | Значения полей |
|---|---|---|---|
| admin | всё | всё | всё |
| regional_manager | свой регион | только создание | только заполнение пустых |
| branch_head | своё отделение | создание, изменение, архив | изменение |
| maintenance | назначенные работы и их оборудование | статус и комментарий работы, статус оборудования | нет |
| employee | своё отделение | нет | нет |

Показания счётчиков сотрудник вводит через `/api/readings` (модуль Арины).
Справочники, пользовательские поля и подрядчиков изменяет только admin.
Список подрядчиков доступен всем, кроме employee.

## Для тимлида: аномалии
`data/demo/anomalies.json`, всего 36 меток:
- `consumption` (20): `water_leak` 7, `electricity_growth` 7, `summer_heating` 6;
- `data_gap` (6): пропущенное показание, это не перерасход;
- `overdue` (10): просроченные работы на дату 28.11.2026; со временем просрочек станет больше.

Расход за месяц = разность показаний на 1-е числа соседних месяцев. `months` в метке — месяц расхода.
После пропуска следующая разность покрывает два месяца.
Метки ссылаются на `meter_id`, `branch_id`, `task_id` с ID от 1000.
