import os

# значения нужны только для импорта app; тесты модуля работают на SQLite в памяти
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.branches.models import Branch, BranchType, Region
from app.core.security import create_access_token
from app.database.base import Base
from app.database.session import get_db
from app.dictionaries.models import EquipmentType, WorkType
from app.main import app
from app.users.models import User


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def seeded(session_factory):
    with session_factory() as db:
        db.add_all([Region(id=1, name="Москва"), Region(id=2, name="СПб"),
                    BranchType(id=1, name="Городское"), BranchType(id=2, name="Сельское")])
        db.flush()
        for i, region, kind in [(1, 1, 1), (2, 2, 2), (3, 1, 2)]:
            db.add(Branch(id=i, index=str(i), name=f"Отделение {i}", region_id=region,
                          city="Город", address="Адрес", branch_type_id=kind))
        db.flush()
        for i, role, region, branch in [(1, "admin", None, None), (2, "regional_manager", 1, None),
                                        (3, "branch_head", 1, 1), (4, "employee", 1, 1),
                                        (5, "maintenance", 1, 1), (6, "employee", 2, 2)]:
            db.add(User(id=i, email=f"u{i}@post.ru", hashed_password="x", role=role,
                        region_id=region, branch_id=branch))
        db.add_all([WorkType(id=1, name="Ремонт", code="repair"), EquipmentType(id=1, name="Котёл")])
        db.commit()
    return session_factory


@pytest.fixture
def api(seeded):
    def override():
        with seeded() as db:
            yield db

    app.dependency_overrides[get_db] = override
    client = TestClient(app)
    ids = {"admin": 1, "manager": 2, "head": 3, "employee": 4, "tech": 5,
           "foreign_employee": 6}

    def call(role, method, url, **kwargs):
        headers = {"Authorization": f"Bearer {create_access_token({'sub': str(ids[role])})}"}
        return client.request(method, "/api" + url, headers=headers, **kwargs)

    yield call
    app.dependency_overrides.clear()
