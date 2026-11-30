# Запуск демо без Docker

Рабочий FastAPI-код находится в корневой папке `app/`. Выполняйте команды из корня репозитория, на новой пустой базе PostgreSQL. Полная инструкция и команды — в [README.md](README.md).

1. Установите зависимости из `requirements.txt` в виртуальное окружение.
2. Создайте `.env` из `.env.example`, укажите собственный `SECRET_KEY` и `DATABASE_URL` новой БД. Для локального PostgreSQL проверьте порт (обычно 5432).
3. Выполните `python -m alembic upgrade head`, затем `python -m alembic check`.
4. Загрузите синтетические данные командой `python -m data.generate_data --load`.
5. Выполните `python -m pytest -q` и запустите `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

Документация API: `http://127.0.0.1:8000/docs`. Демо-вход: `demo1000@post.ru` / `password123`. Модель Llama/Ollama нужна только для `/api/agent/ask`; общие функции API работают без неё.
