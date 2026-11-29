# backend/scripts/seed.py
import sys
import os
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database.session import SessionLocal, engine
from app.database.base import Base
from app.branches.models import Region, BranchType, Branch
from app.resources.models import Meter, ResourceType
from app.users.models import User
from app.core.security import get_password_hash


def seed_db():
    # Создаем таблицы, если их вдруг нет
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 1. Справочники
        if not db.query(Region).first():
            db.add_all([
                Region(id=1, name="Москва"),
                Region(id=2, name="Санкт-Петербург"),
            ])

        if not db.query(BranchType).first():
            db.add_all([
                BranchType(id=1, name="Головное отделение"),
                BranchType(id=2, name="Городское отделение"),
            ])

        if not db.query(ResourceType).first():
            db.add_all([
                ResourceType(id=1, name="Электроэнергия", unit="кВт·ч"),
                ResourceType(id=2, name="Тепло", unit="Гкал"),
                ResourceType(id=3, name="Холодная вода", unit="м³"),
                ResourceType(id=4, name="Горячая вода", unit="м³"),
                ResourceType(id=5, name="Газ", unit="м³"),
            ])

        # Сбрасываем в БД, чтобы справочники существовали до FK-ссылок
        db.flush()

        # 2. Тестовое отделение (нужно ДО пользователей и счётчиков)
        if not db.query(Branch).filter(Branch.id == 1).first():
            db.add(Branch(
                id=1, index="101000", name="Почтовое отделение №1",
                region_id=1, city="Москва", address="ул. Примерная, д. 1",
                area=150.0, floors=2, branch_type_id=2, is_archived=False,
            ))
            db.flush()

        # 3. Тестовые пользователи (пароль для всех: "password123")
        users_data = [
            {"email": "admin@post.ru",       "role": "admin",            "region_id": None, "branch_id": None},
            {"email": "manager@post.ru",     "role": "regional_manager", "region_id": 1,    "branch_id": None},
            {"email": "head@post.ru",        "role": "branch_head",      "region_id": 1,    "branch_id": 1},
            {"email": "employee@post.ru",    "role": "employee",         "region_id": 1,    "branch_id": 1},
            {"email": "maintenance@post.ru", "role": "maintenance",      "region_id": 1,    "branch_id": 1},
        ]

        for u in users_data:
            if not db.query(User).filter(User.email == u["email"]).first():
                db.add(User(
                    email=u["email"],
                    hashed_password=get_password_hash("password123"),
                    role=u["role"],  # строка, а не Enum
                    region_id=u["region_id"],
                    branch_id=u["branch_id"],
                    is_active=True,
                ))

        # 4. Тестовые счётчики для импорта
        if not db.query(Meter).filter(Meter.serial_number == "SN-001-2026").first():
            db.add_all([
                Meter(
                    serial_number="SN-001-2026",
                    branch_id=1,
                    resource_type_id=1,  # Электроэнергия
                    install_date=datetime(2026, 1, 1),
                    initial_reading=1000,
                    status="active",
                ),
                Meter(
                    serial_number="SN-002-2026",
                    branch_id=1,
                    resource_type_id=2,  # Тепло
                    install_date=datetime(2026, 1, 1),
                    initial_reading=500,
                    status="active",
                ),
                Meter(
                    serial_number="SN-003-2026",
                    branch_id=1,
                    resource_type_id=3,  # Холодная вода
                    install_date=datetime(2026, 1, 1),
                    initial_reading=100,
                    status="active",
                ),
            ])

        db.commit()

        # Синхронизация sequence-счётчиков: seed вставляет часть строк с фиксированными id,
        # из-за чего первые же новые записи (например, POST /branches) давали PK conflict.
        # (только для PostgreSQL; на SQLite — не требуется)
        if str(engine.url).startswith("postgresql"):
            from sqlalchemy import text
            for t in ("regions", "branches", "branch_types", "resource_types",
                      "users", "meters", "meter_readings", "tariffs", "attendance", "works"):
                db.execute(text(
                    f"SELECT setval(pg_get_serial_sequence('{t}','id'), "
                    f"COALESCE((SELECT MAX(id) FROM {t}), 1), true)"))
            db.commit()

        print("✅ База данных успешно заполнена демонстрационными данными!")
        print("🔑 Тестовые аккаунты (пароль для всех: password123):")
        for u in users_data:
            print(f"   - {u['role']}: {u['email']}")

    except Exception as e:
        db.rollback()
        print(f"❌ Ошибка при сидинге: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_db()