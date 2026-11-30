import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import io
import openpyxl
import pytest

from app.main import app  # noqa: F401  (объект приложения нужен для переопределений в conftest)

TEST_USER = {"username": "admin@post.ru", "password": "password123"}
TEST_BRANCH = {
    "index": "999999",
    "name": "Тестовое отделение",
    "region_id": 1,
    "city": "Тестовый город",
    "address": "Тестовая улица, 1",
}


def get_auth_token(client):
    """Токен админа для авторизованных запросов"""
    response = client.post("/api/auth/login", data=TEST_USER)
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(client, username="admin@post.ru"):
    r = client.post("/api/auth/login", data={"username": username, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_meter(client, admin, branch_id, serial, resource_type_id=1, initial=0, tariff=None):
    """Вспомогательный счётчик (+опционально тариф), возвращает meter id"""
    r = client.post("/api/meters", json={
        "serial_number": serial, "branch_id": branch_id,
        "resource_type_id": resource_type_id,
        "install_date": "2026-01-01T00:00:00",
        "initial_reading": initial, "status": "active",
    }, headers=admin)
    assert r.status_code == 201, r.text
    if tariff is not None:
        client.post("/api/tariffs", json={
            "resource_type_id": resource_type_id, "price": tariff,
            "valid_from": "2020-01-01T00:00:00", "valid_to": None,
        }, headers=admin)
    return r.json()["id"]


# ---------------- базовые ----------------

def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json() == {"message": "Почта.Энерго API работает"}


def test_login_success(client):
    r = client.post("/api/auth/login", data=TEST_USER)
    assert r.status_code == 200
    assert "access_token" in r.json()
    assert r.json()["token_type"] == "bearer"


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", data={"username": "admin@post.ru", "password": "wrong"})
    assert r.status_code == 401


def test_get_users_unauthorized(client):
    assert client.get("/api/users").status_code == 401


def test_get_users_authorized(client):
    token = get_auth_token(client)
    r = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.json()) >= 5


def test_create_and_get_branches(client):
    token = get_auth_token(client)
    admin = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/branches", json=TEST_BRANCH, headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "Тестовое отделение"
    assert r.json()["id"] is not None
    r = client.get("/api/branches", headers=admin)
    assert r.status_code == 200
    assert "items" in r.json() and "total" in r.json()


# ---------------- Кейс 1: 403 на чужие счётчики ----------------

def test_case1_cross_branch_meters_403(client):
    admin = auth(client)
    employee = auth(client, "employee@post.ru")
    # второе отделение, не принадлежащее employee
    b2 = client.post("/api/branches", json={
        "index": "601999", "name": "Чужое ОТД", "region_id": 1,
        "city": "Москва", "address": "Чужая, 1"}, headers=admin).json()
    meter_id = make_meter(client, admin, b2["id"], "SN-X-1")

    r = client.get(f"/api/meters?branch_id={b2['id']}", headers=employee)
    assert r.status_code == 403, r.text
    r = client.patch(f"/api/meters/{meter_id}", json={"status": "inactive"}, headers=employee)
    assert r.status_code == 403, r.text


# ---------------- Кейс 2: 403 на чужие показания ----------------

def test_case2_cross_branch_reading_403(client):
    admin = auth(client)
    employee = auth(client, "employee@post.ru")
    b2 = client.post("/api/branches", json={
        "index": "601998", "name": "Чужое ОТД 2", "region_id": 1,
        "city": "Москва", "address": "Чужая, 2"}, headers=admin).json()
    meter_id = make_meter(client, admin, b2["id"], "SN-X-2")
    r = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-06-01T00:00:00", "value": 10}, headers=employee)
    assert r.status_code == 403, r.text


# ---------------- Кейс 3: 403 на чужой регион ----------------

def test_case3_cross_region_403(client):
    admin = auth(client)
    employee = auth(client, "employee@post.ru")
    rm = auth(client, "manager@post.ru")  # region_id=1 из seed
    b3 = client.post("/api/branches", json={
        "index": "700000", "name": "Отделение чужого региона", "region_id": 2,
        "city": "СПб", "address": "Невский, 100"}, headers=admin)
    assert b3.status_code == 201, b3.text
    other_id = b3.json()["id"]
    assert client.get(f"/api/branches/{other_id}", headers=employee).status_code == 403
    assert client.get(f"/api/branches/{other_id}", headers=rm).status_code == 403
    # в чужой регион нельзя и создать отделение под своим именем
    assert client.post("/api/branches", json={
        "index": "700001", "name": "X", "region_id": 2,
        "city": "СПб", "address": "а"}, headers=rm).status_code == 403


# ---------------- Кейс 4: 403 на чужую посещаемость ----------------

def test_case4_cross_branch_attendance_403(client):
    admin = auth(client)
    employee = auth(client, "employee@post.ru")
    head = auth(client, "head@post.ru")
    b4 = client.post("/api/branches", json={
        "index": "601997", "name": "Чужое ОТД 4", "region_id": 1,
        "city": "Москва", "address": "Чужая, 4"}, headers=admin).json()
    r = client.get(f"/api/attendance?branch_id={b4['id']}", headers=employee)
    assert r.status_code == 403, r.text
    r = client.post("/api/attendance", json={
        "branch_id": b4["id"], "year": 2026, "month": 6, "visitors_count": 10}, headers=head)
    assert r.status_code == 403, r.text


# ---------------- Кейс 5: 400 на дубль показания ----------------

def test_case5_duplicate_reading_400(client):
    admin = auth(client)
    head = auth(client, "head@post.ru")
    meter_id = make_meter(client, admin, 1, "SN-DUP-1")
    body = {"meter_id": meter_id, "reading_date": "2026-08-01T00:00:00", "value": 100}
    assert client.post("/api/readings", json=body, headers=head).status_code == 201
    r = client.post("/api/readings", json=body, headers=head)
    assert r.status_code == 400, r.text


# ---------------- Кейс 6: отсутствие тарифа != 0 ----------------

def test_case6_missing_tariff_not_zero(client):
    admin = auth(client)
    head = auth(client, "head@post.ru")
    meter_id = make_meter(client, admin, 1, "SN-NO-TARIFF", resource_type_id=5, initial=10)
    r = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-07-01T00:00:00", "value": 20}, headers=head)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["cost"] is None and body["tariff_missing"] is True
    assert body["consumption"] == 10.0


# ---------------- Кейс 7: первое показание — база ----------------

def test_case7_first_reading_is_base(client):
    admin = auth(client)
    head = auth(client, "head@post.ru")
    meter_id = make_meter(client, admin, 1, "SN-FIRST-BASE", resource_type_id=5, initial=0)
    r = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-07-05T00:00:00", "value": 150}, headers=head)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["consumption"] is None  # база, а не расход (ТЗ п. 5)
    assert body["cost"] is None
    # второе показание относительно базы — уже расход
    r2 = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-08-05T00:00:00", "value": 173.75}, headers=head)
    assert r2.json()["consumption"] == 23.75


# ---------------- Кейс 8: дробные значения ----------------

def test_case8_fractional_values(client):
    admin = auth(client)
    head = auth(client, "head@post.ru")
    meter_id = make_meter(client, admin, 1, "SN-FRAC", resource_type_id=4, initial=100, tariff=2.0)
    r = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-09-01T00:00:00", "value": 123.75}, headers=head)
    assert r.status_code == 201, r.text
    assert r.json()["value"] == 123.75          # без отбрасывания дроби
    assert r.json()["consumption"] == 23.75
    assert r.json()["cost"] == 47.5


# ---------------- Кейс 9: повторный импорт ----------------

def test_case9_reimport_no_duplicates(client):
    admin = auth(client)
    head = auth(client, "head@post.ru")
    make_meter(client, admin, 1, "SN-CSV-1")
    content = b"serial_number,reading_date,value\nSN-CSV-1,2026-10-01,500.25\nSN-CSV-1,2026-10-01,500.25\n"
    r1 = client.post("/api/import/readings", files={"file": ("i.csv", content, "text/csv")}, headers=head)
    assert r1.status_code == 200, r1.text
    rep1 = r1.json()
    assert rep1["success_count"] == 1
    assert rep1["error_count"] >= 1  # дубль внутри файла тоже ошибка

    # второй импорт того же файла: повторных записей нет, все строки — ошибки/скип
    r2 = client.post("/api/import/readings", files={"file": ("i.csv", content, "text/csv")}, headers=head)
    rep2 = r2.json()
    assert rep2["success_count"] == 0 and rep2["error_count"] >= 1, rep2

    readings = client.get("/api/readings?branch_id=1", headers=head).json()["items"]
    assert len([x for x in readings if str(x["reading_date"]).startswith("2026-10-01")]) == 1

    # дробная часть из импорта сохранена
    target = [x for x in readings if str(x["reading_date"]).startswith("2026-10-01")][0]
    assert float(target["value"]) == 500.25


# ---------------- Кейс 10: деактивированный пользователь ----------------

def test_case10_deactivated_user_403(client):
    admin = auth(client)
    r = client.post("/api/users", json={
        "email": "victim@test.ru", "password": "password123", "role": "employee", "branch_id": 1},
        headers=admin)
    assert r.status_code == 201, r.text
    uid = r.json()["id"]

    victim = auth(client, "victim@test.ru")
    assert client.get("/api/auth/me", headers=victim).status_code == 200

    # деактивация -> текущий токен мгновенно нерабочий (403 Inactive user)
    r = client.patch(f"/api/users/{uid}", json={"is_active": False}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["is_active"] is False
    r = client.get("/api/auth/me", headers=victim)
    assert r.status_code == 403 and r.json()["detail"] == "Inactive user", r.text


# ---------------- Кейс 11: экспорт XLSX/CSV + защита от формул ----------------

def test_case11_export_xlsx_csv_and_formula_guard(client):
    admin = auth(client)
    evil = client.post("/api/branches", json={
        "index": "888888", "name": "=SUM(A1*A999)", "region_id": 1,
        "city": "@evil", "address": "+1+1", "area": 10.0}, headers=admin)
    assert evil.status_code == 201, evil.text

    # CSV: формульные префиксы экранированы апострофом
    r = client.get("/api/export/branches?format=csv", headers=admin)
    assert r.status_code == 200, r.text
    text = r.content.decode("utf-8-sig")
    assert "'=SUM(A1*A999)" in text, text[:400]
    assert "'@evil" in text
    assert "'+1+1" in text
    assert ",10.0,,Активно" in text  # обычные поля не испорчены

    # XLSX-экспорт показаний открывается как настоящий workbook
    head = auth(client, "head@post.ru")
    make_meter(client, admin, 1, "SN-EXP", tariff=8.0)
    assert client.post("/api/readings", json={
        "meter_id": client.get("/api/meters?branch_id=1", headers=admin).json()[-1]["id"],
        "reading_date": "2026-11-01T00:00:00", "value": 111.5}, headers=head).status_code == 201
    r = client.get("/api/export/readings?format=xlsx", headers=admin)
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][0] == "Счётчик"
    assert any(row[0] == "SN-EXP" for row in rows[1:])

    # CSV показаний тоже отдаётся
    assert client.get("/api/export/readings?format=csv", headers=admin).status_code == 200


def test_tariffs_require_auth(client):
    assert client.get("/api/tariffs").status_code == 401
    assert client.get("/api/tariffs", headers=auth(client)).status_code == 200
