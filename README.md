# Почта.Энерго

Сервис для учёта ресурсов и работ в сети почтовых отделений. Backend предоставляет карточки отделений, счётчики, ввод показаний, расчёт стоимости, журнал работ, поиск перерасхода и рекомендации. В демонстрации используются **синтетические данные**. Текстовый помощник подключается к Ollama через совместимый с OpenAI API и работает только при доступной модели.

## Состав проекта

Рабочее приложение: `app/` (FastAPI, SQLAlchemy), `frontend/` (React + TypeScript + Vite), `migrations/` (Alembic), `data/` (генератор и JSON), `tests/` (pytest). Каталог `backend/` в некоторых старых локальных копиях является отдельным каркасом; backend запускается как `app.main` **из корня** проекта.

## Локальный запуск на Windows

Нужны Python 3.13, PostgreSQL (проверялась версия 18) и доступ к пакетам из `requirements.txt`. Создайте новую пустую базу, например `post_hack_demo`, затем из корня:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

В `.env` задайте `DATABASE_URL` новой базы, пароль и новый `SECRET_KEY` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). Не сохраняйте реальные секреты в Git. Порт `5438` из шаблона относится к Docker Compose; для установленной локально PostgreSQL обычно используется `5432`. Затем:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m data.generate_data --load
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Проверка: `http://127.0.0.1:8000/health` и `http://127.0.0.1:8000/docs`. Локальный демо-аккаунт: `demo1000@post.ru`, пароль `password123` (только синтетическая база). Генератор имеет фиксированные ID от 1000, поэтому запускайте его только на отдельной демо-БД.

Во втором терминале запустите React-клиент (Node.js 20.19+ или 22.12+):

```powershell
cd frontend
npm ci
npm run build
npm run dev
```

Откройте `http://127.0.0.1:5173`. Vite перенаправляет `/api` и `/uploads` на backend по `127.0.0.1:8000`. Вход, реестр, показания, работы, аналитика, рекомендации и помощник используют реальные API. Приложение не требует облачных ресурсов для обычных сценариев.

AI не требуется для остальных эндпоинтов. Если нужен помощник, укажите `AI_BASE_URL=http://127.0.0.1:11434/v1` и `AI_MODEL=llama3.1:8b` в `.env`, поднимите Ollama или SSH-туннель и перезапустите backend. См. [настройку модели](docs/QWEN_LOCAL_SETUP.md).

## Проверка и материалы

- [Техническая документация для жюри](docs/SUBMISSION_TECHNICAL.md): архитектура, роли, данные, правила расчётов, API, ограничения.
- [Сценарий видеопрезентации](docs/SUBMISSION_VIDEO_SCRIPT.md).
- [Проверка аномалий](docs/ANOMALY_VALIDATION.md) и [миграций PostgreSQL](docs/POSTGRESQL_VERIFICATION.md).
- Основные маршруты и схема запроса: `/docs`; для аналитики `/api/analytics/overview`, `/compare`, `/anomalies`, `/recommendations`, для агента `/api/agent/ask`.

Для сдачи код должен оказаться в выданном GitLab-репозитории. В нём `main` защищён: отправляйте рабочую ветку и создавайте Merge Request в `main`. CI/CD на площадке не используется; запуск и проверки проводятся локально.
