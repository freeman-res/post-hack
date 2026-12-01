# Запуск полного MVP на Windows

Запускайте команды из корня проекта (`post-hack` или `post-hack-submit`). Требуются PostgreSQL 18, Python с зависимостями из `requirements.txt`, Node.js с npm и доступ к модели Ollama для экрана «Помощник». Остальные экраны работают без Ollama. Фронтенд в `frontend/` написан на React и использует реальные маршруты FastAPI.

## 1. PostgreSQL и `.env`

На машине команды уже создан отдельный кластер `C:\Users\user\Desktop\post-hack\.local_pg`. Он слушает `127.0.0.1:55443`, а база `post_hack_demo` уже содержит синтетические данные. Каталог кластера и `.env` не хранятся в Git. Из любого PowerShell проверьте порт:

```powershell
Test-NetConnection 127.0.0.1 -Port 55443 -InformationLevel Quiet
```

Если ответ `False`, запустите **существующий** кластер (не создавайте новый):

```powershell
$pg = "$env:USERPROFILE\Desktop\post-hack\.local_pg"
Test-Path "$pg\PG_VERSION"
& "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" -D $pg -o "-h 127.0.0.1 -p 55443" -l "$pg\server.log" start
Test-NetConnection 127.0.0.1 -Port 55443 -InformationLevel Quiet
```

Проверка в конце должна вернуть `True`. Если `pg_ctl` говорит, что сервер, возможно, уже запущен, дождитесь результата и снова проверьте порт. При ошибке смотрите `& "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" -D $pg status` и `Get-Content "$pg\server.log" -Tail 30`. Не удаляйте `postmaster.pid` вслепую.

В корне **того проекта, который запускаете**, должен быть `.env` с действующим `DATABASE_URL` для этой базы и `SECRET_KEY`. На этой машине можно скопировать существующий конфиг из старой папки в `post-hack-submit`:

```powershell
Copy-Item -LiteralPath "$env:USERPROFILE\Desktop\post-hack\.env" -Destination "$env:USERPROFILE\Desktop\post-hack-submit\.env" -Force
```

Секреты из `.env` не добавляйте в коммиты и не показывайте на видео. Для новой машины создайте **свою пустую** PostgreSQL-базу и `.env` по `.env.example`, укажите реальный порт, пароль и случайный `SECRET_KEY`. В `.env.example` порт `5438` относится к Docker Compose; обычная локальная установка часто использует `5432`.

## 2. Backend и миграции (терминал № 1)

Остановите ранее запущенный FastAPI, если он занимает порт 8000. Откройте PowerShell в корне нужного проекта. Выберите его Python: в старой папке окружение находится в `backend\.venv`, а в новом клоне — в `.venv`.

```powershell
cd "$env:USERPROFILE\Desktop\post-hack"
$python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { '.\backend\.venv\Scripts\python.exe' }
& $python -m alembic upgrade head
& $python -m alembic check
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Если запускаете клон для сдачи, замените в команде `cd` на `...\post-hack-submit`. Если виртуального окружения ещё нет: `python -m venv .venv`, затем `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

`No new upgrade operations detected` означает, что Alembic не видит изменений схемы. Проверка API: `http://127.0.0.1:8000/health` и `http://127.0.0.1:8000/docs`. Оставьте терминал FastAPI открытым. **Не запускайте** `data.generate_data --load` повторно на заполненной базе; для новой пустой демо-БД его выполняют один раз после миграций.

## 3. React-клиент (терминал № 2)

Остановите прежний Vite на порту 5173, чтобы открыть именно новый фронтенд. В новом PowerShell (на машине команды Node.js установлен через `fnm`):

```powershell
fnm env --shell powershell | Out-String | Invoke-Expression
node --version
cd "$env:USERPROFILE\Desktop\post-hack\frontend"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd ci
npm.cmd run dev
```

Если у вас уже есть `frontend\.env`, не перезаписывайте его. Для клона используйте путь `...\post-hack-submit\frontend`. Откройте адрес Vite, обычно `http://127.0.0.1:5173`. В `frontend\.env` должны быть `VITE_API_URL=/api`, `VITE_PROXY_TARGET=http://127.0.0.1:8000` и все `VITE_MOCK_*=false`. Vite отправляет запросы `/api` и `/uploads` на FastAPI. Вход для загруженного генератором администратора: `demo1000@post.ru` / `password123`. Эти данные предназначены только для синтетической демо-БД.

## 4. SSH-туннель к Ollama (терминал № 3)

На сервере Ollama уже установлена `llama3.1:8b`. В корневом `.env` backend должны быть `AI_BASE_URL=http://127.0.0.1:11434/v1`, `AI_MODEL=llama3.1:8b` и разумный `AI_TIMEOUT_SECONDS` (на демо-машине — 180). Если значения `.env` менялись, перезапустите FastAPI; если включили только туннель, перезапуск не нужен.

Откройте ещё один PowerShell и оставьте следующую команду работать. Для текущего сервера команды:

```powershell
ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:11434:127.0.0.1:11434 sergey@192.168.1.101
```

Пустое окно после подключения нормально: туннель активен, пока эта команда работает. Проверка из другого терминала:

```powershell
curl.exe -fsS http://127.0.0.1:11434/api/tags
```

В ответе должна быть `llama3.1:8b`. Для проверки всей цепочки Ollama → FastAPI → ответ помощника:

```powershell
cd "$env:USERPROFILE\Desktop\post-hack"
$python = if (Test-Path '.\.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { '.\backend\.venv\Scripts\python.exe' }
& $python .\scripts\verify_qwen.py --model llama3.1:8b --timeout 180 --backend-url http://127.0.0.1:8000 --email demo1000@post.ru --date-from 2026-10-01 --date-to 2026-10-31
```

Пароль демо-пользователя вводится по запросу и не отображается. Итоговые строки `Ollama chat: OK` и `Agent answer: OK` подтверждают реальный ответ модели. Надпись «модель настроена» в интерфейсе сама по себе проверяет только конфигурацию. При отключённом туннеле помощник выдаёт ошибку, а учёт и аналитика остаются доступны. На новой машине замените адрес сервера и SSH-имя на свои.

## 5. Проверка перед записью видео

Откройте отделения и карточку объекта, покажите показания и стоимость, журнал работ с напоминаниями, аналитику, перерасход и рекомендацию. В помощнике задайте вопрос за период и дождитесь ответа с названием модели. Презентацию и скринкаст загружайте на площадку после просмотра итоговых файлов; подробный маршрут записи — `docs/SUBMISSION_VIDEO_SCRIPT.md`. На странице `/docs` есть точные форматы API. Тесты backend: `& $python -m pytest -q`; сборка клиента: в `frontend` выполнить `npm.cmd run build`.
