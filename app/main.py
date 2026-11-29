from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
app = FastAPI(title="Почта.Энерго API", version="1.0.0")

# Настройка CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Импорт роутеров
from app.resources.import_router import router as import_router
from app.auth.router import router as auth_router
from app.users.router import router as users_router
from app.branches.router import router as branches_router
from app.branches.photos import router as photos_router
from app.resources.meters_router import router as meters_router
from app.resources.readings_router import router as readings_router
from app.resources.tariffs_router import router as tariffs_router
from app.maintenance.router import router as works_router
from app.resources.attendance_router import router as attendance_router
from app.core_endpoints import router as core_router
from app.resources.export_router import router as export_router

# Регистрация роутеров
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(branches_router)
app.include_router(photos_router, prefix="/api/branches")
app.include_router(meters_router)
app.include_router(readings_router)
app.include_router(tariffs_router)
app.include_router(works_router)
app.include_router(attendance_router)
app.include_router(import_router)
app.include_router(core_router)
app.include_router(export_router)
@app.get("/")
def root():
    return {"message": "Почта.Энерго API работает"}