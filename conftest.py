import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.database.session import get_db
from app.main import app
from app.core.config import settings


@pytest.fixture()
def client():
    """Клиент с откатом всех изменений после каждого теста.

    Сессия приложения привязана к одному соединению с открытой транзакцией;
    db.commit() внутри эндпоинтов становится SAVEPOINT (join_transaction_mode=
    "create_savepoint"), а в финале внешняя транзакция откатывается целиком —
    тесты не оставляют следов в БД.
    """
    engine = create_engine(settings.DATABASE_URL, poolclass=NullPool)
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
