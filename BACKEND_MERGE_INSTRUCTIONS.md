# Интеграция backend-модуля (Счётчики и Пользователи)

## Что было добавлено

### 1. Новые роутеры (в папке app/):
- `app/resources/meters_router.py` — CRUD счётчиков
- `app/resources/readings_router.py` — Показания и расчёт стоимости
- `app/resources/tariffs_router.py` — Тарифы
- `app/users/router.py` — Управление пользователями

### 2. Новые модели:
- `app/resources/models.py` — Meter, MeterReading, Tariff, Attendance

### 3. Как интегрировать в существующий `main.py`:

Просто добавь эти импорты и регистрации в ваш текущий `app/main.py`:

```python
# Импорты наших роутеров
from app.resources.meters_router import router as meters_router
from app.resources.readings_router import router as readings_router
from app.resources.tariffs_router import router as tariffs_router
from app.users.router import router as users_router

# Регистрация (добавьте в конец списка include_router)
app.include_router(meters_router)
app.include_router(readings_router)
app.include_router(tariffs_router)
app.include_router(users_router)