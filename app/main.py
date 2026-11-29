from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from app.core.config import settings
app = FastAPI(title="Почта.Энерго API", version="1.0.0")

# Настройка CORS: разрешённые origin задаются переменной окружения ALLOWED_ORIGINS
# (JSON-массив или список через запятую). По умолчанию — фронтенд на localhost:3000.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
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
from app.maintenance.router import router as maintenance_router
from app.dictionaries.router import router as dictionaries_router
from app.analytics.api import router as analytics_router
from app.agent.api import router as agent_router
from app.resources.attendance_router import router as attendance_router
from app.core_endpoints import router as core_router
from app.resources.export_router import router as export_router

# ТЗ п. 11 (границы ответственности): бизнес-логика эксплуатации — зона
# ответственности другого разработчика, backend её не разрабатывает и не
# подключает. Модуль app/maintenance/ оставлен в репозитории нетронутым;
# роутер отключён до согласования с владельцем модуля.
# from app.maintenance.router import router as works_router

# Регистрация роутеров
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(branches_router)
app.include_router(photos_router, prefix="/api/branches")
app.include_router(meters_router)
app.include_router(readings_router)
app.include_router(tariffs_router)
app.include_router(maintenance_router)
app.include_router(dictionaries_router)
app.include_router(analytics_router)
app.include_router(agent_router)
# app.include_router(works_router)  # ТЗ п. 11 — модуль эксплуатации (см. комментарий выше)
app.include_router(attendance_router)
app.include_router(import_router)
app.include_router(core_router)
app.include_router(export_router)

# Статика загруженных фотографий отделений: URL вида /uploads/photos/<file>
# отдаётся с постоянного тома (в docker-compose каталог ./uploads монтируется томом).
_uploads_root = os.path.dirname(os.path.abspath(settings.UPLOAD_DIR))
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=_uploads_root), name="uploads")
@app.get("/")
def root():
    return {"message": "Почта.Энерго API работает"}


@app.get("/health")
def health():
    return {"status": "ok"}
