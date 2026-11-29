# Локальный запуск объединённого бэкенда

Архив содержит бэкенд Арины, модуль справочников, обслуживания и демонстрационных
данных Вики, а также подключённую аналитику Егора. AI-модель пока не требуется:
API аналитики выдаёт детерминированные расчёты и рекомендации; агент сможет
обращаться к тем же маршрутам после подключения модели.

Код приложения расположен в корне репозитория (`app/`, `data/`, `migrations/`).
Существующее окружение `backend\.venv` используется для его запуска.
Из PowerShell в `C:\Users\user\Desktop\post-hack`:

```powershell
if (-not (Test-Path .\backend\.venv\Scripts\python.exe)) { python -m venv .\backend\.venv }
.\backend\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
Copy-Item .\.env.example .\.env
```

Для локальной SQLite поменяйте в `.env` строку `DATABASE_URL` на
`DATABASE_URL=sqlite:///./post_hack.db`, а `SECRET_KEY` на собственную
случайную строку. На *новой пустой* SQLite-базе создайте схему и загрузите
демонстрационные данные:

```powershell
.\backend\.venv\Scripts\python.exe -c "from app.main import app; from app.database.base import Base; from app.database.session import engine; Base.metadata.create_all(engine)"
.\backend\.venv\Scripts\python.exe -m data.generate_data --load
.\backend\.venv\Scripts\python.exe -m pytest -q
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Проверка: `http://127.0.0.1:8000/health` и `/docs`. После входа используйте
токен для `/api/analytics/overview`, `/consumption`, `/compare`,
`/anomalies`, `/recommendations`. Для каждого маршрута задайте
`date_from=2026-10-01&date_to=2026-11-30` и при необходимости фильтры.
Демонстрационные пользователи и пароль описаны в `data/generate_data.py`.

Для существующей PostgreSQL базы используйте Alembic после резервной копии.
SQLite-миграции из исходного бэкенда содержат PostgreSQL-специфичные операции,
поэтому для локальной SQLite приведён путь создания **новой** базы через ORM.

Полные API-тесты требуют пакетов из `requirements.txt`. В среде сборки
проверены расчёты аналитики, загрузка SQLAlchemy-моделей и генератор данных;
запуск всех API-тестов нужно повторить после установки пакетов.
