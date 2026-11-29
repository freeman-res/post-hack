import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.session import get_db
from app.main import app
from scripts import seed as seed_script


@pytest.fixture()
def client(monkeypatch):
    """Клиент с откатом всех изменений после каждого теста.

    Сессия приложения привязана к одному соединению с открытой транзакцией;
    db.commit() внутри эндпоинтов становится SAVEPOINT (join_transaction_mode=
    "create_savepoint"), а в финале внешняя транзакция откатывается целиком —
    тесты не оставляют следов в БД.
    """
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    seed_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(seed_script, "engine", engine)
    monkeypatch.setattr(seed_script, "SessionLocal", seed_factory)
    seed_script.seed_db()
    connection = engine.connect()
    transaction = connection.begin()
    TestingSession = sessionmaker(
        bind=connection,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    session = TestingSession()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        session.close()
        transaction.rollback()
        connection.close()
        engine.dispose()
