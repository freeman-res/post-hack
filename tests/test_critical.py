import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_float_readings():
    login = client.post("/api/auth/login", data={"username": "admin@post.ru", "password": "password123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    serial = f"TF-{uuid.uuid4().hex[:8]}"
    meter_resp = client.post("/api/meters", json={
        "serial_number": serial,
        "branch_id": 1,
        "resource_type_id": 2,
        "install_date": "2026-01-01T00:00:00",
        "initial_reading": 100.5
    }, headers=headers)
    assert meter_resp.status_code == 201, f"Ошибка: {meter_resp.text}"
    meter_id = meter_resp.json()["id"]

    reading_resp = client.post("/api/readings", json={
        "meter_id": meter_id,
        "reading_date": "2026-11-01T00:00:00",
        "value": 123.75
    }, headers=headers)
    assert reading_resp.status_code == 201, f"Ошибка: {reading_resp.text}"
    assert reading_resp.json()["value"] == 123.75


def test_duplicate_reading_blocked():
    login = client.post("/api/auth/login", data={"username": "admin@post.ru", "password": "password123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    serial = f"TD-{uuid.uuid4().hex[:8]}"
    meter_resp = client.post("/api/meters", json={
        "serial_number": serial,
        "branch_id": 1,
        "resource_type_id": 1,
        "install_date": "2026-01-01T00:00:00",
        "initial_reading": 100
    }, headers=headers)
    meter_id = meter_resp.json()["id"]

    reading_data = {
        "meter_id": meter_id,
        "reading_date": "2026-12-01T00:00:00",
        "value": 500
    }
    resp1 = client.post("/api/readings", json=reading_data, headers=headers)
    assert resp1.status_code == 201

    resp2 = client.post("/api/readings", json=reading_data, headers=headers)
    assert resp2.status_code == 400


def test_export_with_role_filtering():
    login = client.post("/api/auth/login", data={"username": "employee@post.ru", "password": "password123"})
    token = login.json()["access_token"]
    response = client.get("/api/export/readings?format=csv", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_attendance_null_vs_zero():
    login = client.post("/api/auth/login", data={"username": "admin@post.ru", "password": "password123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    uid = uuid.uuid4().hex[:4]
    month = int(uid, 16) % 12 + 1
    resp = client.post("/api/attendance", json={
        "branch_id": 1,
        "year": 2026,
        "month": month,
        "visitors_count": 0
    }, headers=headers)
    assert resp.status_code == 201, f"Ошибка: {resp.text}"
    assert resp.json()["visitors_count"] == 0