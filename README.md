# Почта.Энерго - MVP контроля энергопотребления отделений

**Полный запуск React, FastAPI, PostgreSQL и SSH-туннеля к Ollama:** [инструкция для Windows](docs/RUN_DEMO_WINDOWS.md).

Сервис ведёт карточки отделений, счётчики и показания, плановые работы,
рассчитывает расход и стоимость ресурсов, сравнивает отделения, отмечает
возможный перерасход и формирует рекомендации. Данные для демонстрации
синтетические. Backend — FastAPI, SQLAlchemy, PostgreSQL, Alembic; помощник
использует существующую модель `llama3.1:8b` через совместимый с OpenAI API
Ollama. Помощник работает в режиме чтения.

## Состав репозитория

- `app/` — HTTP API и бизнес-логика;
- `frontend/` — React-клиент (Vite), обращающийся к FastAPI через `/api`;
- `migrations/` — миграции PostgreSQL;
- `data/generate_data.py`, `data/demo/` — воспроизводимый набор демо-данных;
- `tests/` — автоматические тесты;
- `docs/` — архитектура, контракты и пояснения;
- `requirements.txt`, `.env.example` — зависимости и пример конфигурации.

Локальные `.env`, `.venv`, `.local_pg` и файлы БД исключены из Git. Для
проверки используйте собственную пустую PostgreSQL-базу; пароль в репозиторий
не добавляйте. Локальный запуск проверялся с Python 3.13 и PostgreSQL 18.

## Запуск backend без Docker (PowerShell, из корня проекта)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

В `.env` задайте `DATABASE_URL` для **своей пустой** PostgreSQL-базы,
случайный `SECRET_KEY` и при необходимости `ALLOWED_ORIGINS`. В примере порт
`5438` относится к `docker-compose.yml`; у установленной PostgreSQL обычно
используется `5432`. После создания базы:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m data.generate_data --load
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Откройте `http://127.0.0.1:8000/health` и `http://127.0.0.1:8000/docs`.
Демо-аккаунт генератора: `demo1000@post.ru`, пароль `password123` (только
для локальной демонстрации). Повторная загрузка демо-данных идемпотентна;
используйте её только на отдельной демо-базе, так как ID начинаются с 1000.

В другом терминале запустите клиент:

```powershell
cd frontend
Copy-Item .env.example .env
npm.cmd ci
npm.cmd run dev
```

Сайт откроется по адресу `http://127.0.0.1:5173`. В `frontend/.env` оставьте
`VITE_MOCK_*=false` и `VITE_PROXY_TARGET=http://127.0.0.1:8000` для работы
с реальным API. Если `.env` уже существует, проверьте его вместо перезаписи.

Помощник необязателен для запуска API. Для него нужны `AI_BASE_URL` и
`AI_MODEL` в `.env`; пример подключения имеющейся модели на отдельном
Linux-сервере — в [инструкции](docs/QWEN_LOCAL_SETUP.md). Не передавайте
клиенту адрес Ollama: клиент обращается к `/api/agent/ask` с JWT.

## Проверка и материалы

Основные методы: `/api/branches`, `/api/meters`, `/api/readings`,
`/api/maintenance`, `/api/analytics/overview`, `/api/analytics/anomalies`,
`/api/analytics/recommendations`, `/api/agent/ask`. Полный список — `/docs`.

- [Техническая документация для жюри](docs/SUBMISSION_TECHNICAL.md)
- [Проверка расчёта аномалий](docs/ANOMALY_VALIDATION.md)
- [Проверка миграций на PostgreSQL](docs/POSTGRESQL_VERIFICATION.md)
- [Инструкция для локального запуска на текущем компьютере](docs/LOCAL_POSTGRES_RUNNING.md)

Для сдачи используется **выданный команде GitLab-репозиторий Codenrock**:
после push в рабочую ветку создаётся Merge Request в защищённую `main`.
GitHub-копия проекта не является местом сдачи.
