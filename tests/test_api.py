import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# Тестовые данные
TEST_USER = {"username": "admin@post.ru", "password": "password123"}
TEST_BRANCH = {
    "index": "999999",
    "name": "Тестовое отделение",
    "region_id": 1,
    "city": "Тестовый город",
    "address": "Тестовая улица, 1"
}

def get_auth_token():
    """Получить токен админа для авторизованных запросов"""
    response = client.post("/api/auth/login", data=TEST_USER)
    assert response.status_code == 200
    return response.json()["access_token"]

def test_root():
    """Тест корневого эндпоинта"""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Почта.Энерго API работает"}

def test_login_success():
    """Тест успешного логина"""
    response = client.post("/api/auth/login", data=TEST_USER)
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"

def test_login_wrong_password():
    """Тест логина с неправильным паролем"""
    response = client.post("/api/auth/login", data={
        "username": "admin@post.ru",
        "password": "wrong_password"
    })
    assert response.status_code == 401

def test_get_users_unauthorized():
    """Тест получения списка пользователей без авторизации"""
    response = client.get("/api/users")
    assert response.status_code == 401

def test_get_users_authorized():
    """Тест получения списка пользователей с авторизацией"""
    token = get_auth_token()
    response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert len(response.json()) == 5

def test_create_branch():
    """Тест создания отделения"""
    token = get_auth_token()
    response = client.post(
        "/api/branches",
        json=TEST_BRANCH,
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Тестовое отделение"
    assert response.json()["id"] is not None

def test_get_branches():
    """Тест получения списка отделений"""
    token = get_auth_token()
    response = client.get("/api/branches", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "items" in response.json()
    assert "total" in response.json()
    assert response.json()["total"] >= 2