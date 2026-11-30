# post-hack

Для общей сборки: [проверка PostgreSQL](docs/POSTGRESQL_VERIFICATION.md),
[подключение установленной модели на Linux](docs/QWEN_LOCAL_SETUP.md),
[проверка аномалий](docs/ANOMALY_VALIDATION.md).
Текущий локальный запуск: [PostgreSQL и FastAPI](docs/LOCAL_POSTGRES_RUNNING.md).

Сервис учёта энергоресурсов отделений. Приложение FastAPI лежит в корне
репозитория: `app/`, миграции — в `migrations/`, тесты — в `tests/`.

Интегрированы backend Арины, справочники, обслуживание и демонстрационные
данные Вики, а также расчётная аналитика. Маршруты аналитики:
`/api/analytics/overview`, `/api/analytics/consumption`,
`/api/analytics/compare`, `/api/analytics/anomalies` и
`/api/analytics/recommendations`. Модель ИИ пока не подключена; эти маршруты можно
использовать как инструменты будущего агента.

Локальный запуск на Windows без Docker описан в [LOCAL_RUN.md](LOCAL_RUN.md).
Подключение модели и распределение работы с БД описаны в
[docs/agent_integration.md](docs/agent_integration.md).
Если в папке `backend/` остался старый шаблон, его `.venv` можно использовать
для запуска кода из корня репозитория.
