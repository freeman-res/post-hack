from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# Импортируем ВСЕ модели, чтобы SQLAlchemy их зарегистрировала
from app.users.models import User
from app.branches.models import Region, Branch, BranchType
from app.resources.models import ResourceType, Meter, MeterReading, Tariff, Attendance

from app.auth.router import router as auth_router
from app.branches.router import router as branches_router
from app.branches.photos import router as photos_router
from app.users.router import router as users_router

# Сначала создаём приложение
app = FastAPI(title="Почта.Энерго API", version="0.1.0")

# Подключаем статические файлы (для раздачи загруженных фото)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Регистрируем роутеры
app.include_router(auth_router)
app.include_router(branches_router)
app.include_router(photos_router, prefix="/api/branches")
app.include_router(users_router)

@app.get("/")
def root():
    return {"message": "Почта.Энерго API работает"}