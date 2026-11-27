# backend/scripts/seed.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.orm import Session
from app.database.session import SessionLocal, engine
from app.database.base import Base
from app.users.models import User, UserRole
from app.branches.models import Region, BranchType, Branch
from app.resources.models import ResourceType, ResourceUnit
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
                ResourceType(id=1, name="Электроэнергия", unit=ResourceUnit.KWH),
                ResourceType(id=2, name="Тепло", unit=ResourceUnit.GCAL),
            ])

        # 2. Тестовые пользователи (пароль для всех: "password123")
        hashed_pw = get_password_hash("password123")
        users_data = [
            {"email": "admin@post.ru", "role": UserRole.ADMIN, "region_id": None, "branch_id": None},
            {"email": "manager@post.ru", "role": UserRole.REGIONAL_MANAGER, "region_id": 1, "branch_id": None},
            {"email": "head@post.ru", "role": UserRole.BRANCH_HEAD, "region_id": 1, "branch_id": 1},
            {"email": "employee@post.ru", "role": UserRole.EMPLOYEE, "region_id": 1, "branch_id": 1},
            {"email": "maintenance@post.ru", "role": UserRole.MAINTENANCE, "region_id": 1, "branch_id": 1},
        ]
        
        for i, u in enumerate(users_data, start=1):
            if not db.query(User).filter(User.email == u["email"]).first():
                db.add(User(
                    id=i, email=u["email"], hashed_password=hashed_pw,
                    role=u["role"], region_id=u["region_id"], branch_id=u["branch_id"], is_active=True
                ))
        
        # 3. Тестовое отделение
        if not db.query(Branch).filter(Branch.id == 1).first():
            db.add(Branch(
                id=1, index="101000", name="Почтовое отделение №1",
                region_id=1, city="Москва", address="ул. Примерная, д. 1",
                area=150.0, floors=2, branch_type_id=2, is_archived=False
            ))

        db.commit()
        print("✅ База данных успешно заполнена демонстрационными данными!")
        print("🔑 Тестовые аккаунты (пароль для всех: password123):")
        for u in users_data:
            print(f"   - {u['role'].value}: {u['email']}")
            
    except Exception as e:
        db.rollback()
        print(f"❌ Ошибка при сидинге: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_db()