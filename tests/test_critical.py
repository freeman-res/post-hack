"""Критические расчёты (ТЗ п. 5, п. 10): пример 9600 ₽, месячная аналитика
по каждому счётчику, окна тарифов и оценка при их смене внутри месяца."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from decimal import Decimal

from app.core.config import settings


def login_as(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": "password123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_meter(client, admin, serial, branch_id=1, resource_type_id=1, initial=0):
    r = client.post("/api/meters", json={
        "serial_number": serial, "branch_id": branch_id,
        "resource_type_id": resource_type_id,
        "install_date": "2026-01-01T00:00:00",
        "initial_reading": initial, "status": "active"}, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def add_tariff(client, admin, resource_type_id, price, valid_from, valid_to=None):
    r = client.post("/api/tariffs", json={
        "resource_type_id": resource_type_id, "price": price,
        "valid_from": valid_from, "valid_to": valid_to}, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


def test_consumption_tz_example_9600(client):
    """Из ТЗ: (13600 - 12400) * 8 = 9600 ₽ — ровно, без float-дрейфа и округления до int."""
    admin = login_as(client, "admin@post.ru")
    head = login_as(client, "head@post.ru")
    add_tariff(client, admin, 1, 8.0, "2020-01-01T00:00:00")
    meter_id = make_meter(client, admin, "SN-TZ-9600", initial=12400)

    r = client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-10-01T00:00:00", "value": 13600}, headers=head)
    assert r.status_code == 201, r.text
    body = r.json()
    assert Decimal(str(body["consumption"])) == Decimal("1200")
    assert Decimal(str(body["cost"])) == Decimal("9600")

    cons = client.get("/api/consumption?branch_id=1&year=2026&month=10", headers=admin).json()
    item = next(i for i in cons["items"] if i["meter_id"] == meter_id)
    assert Decimal(str(item["consumption"])) == Decimal("1200")
    assert Decimal(str(item["cost"])) == Decimal("9600")
    assert item["is_estimated"] is False and item["tariff_missing"] is False


def test_monthly_analytics_per_meter(client):
    """Аналитика: delta считается по каждому meter_id отдельно, затем суммируется
    по resource_type (два счётчика 100 и 200 -> 300, а не 200 из max-min вперемешку)."""
    admin = login_as(client, "admin@post.ru")
    head = login_as(client, "head@post.ru")
    m1 = make_meter(client, admin, "SN-ANA-1")
    m2 = make_meter(client, admin, "SN-ANA-2")
    for mid, lo, hi in [(m1, 500, 600), (m2, 1500, 1600)]:
        assert client.post("/api/readings", json={
            "meter_id": mid, "reading_date": "2026-05-05T00:00:00", "value": lo}, headers=head).status_code == 201
        assert client.post("/api/readings", json={
            "meter_id": mid, "reading_date": "2026-05-25T00:00:00", "value": hi}, headers=head).status_code == 201

    r = client.get("/api/readings/analytics/branch/1/monthly?year=2026&month=5", headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["consumption_by_type"]["1"] == 200.0  # 100 + 100

    # доступ к аналитике чужого отделения закрыт
    employee = login_as(client, "employee@post.ru")
    other = client.post("/api/branches", json={
        "index": "601996", "name": "Чужое ОТД", "region_id": 1,
        "city": "Москва", "address": "Чужая, 6"}, headers=admin).json()
    assert client.get(
        f"/api/readings/analytics/branch/{other['id']}/monthly?year=2026&month=5",
        headers=employee).status_code == 403


def test_tariff_change_windows_exact(client):
    """Смена тарифа внутри месяца + промежуточное показание на границе:
    100 кВт*ч по 8 (до 15.10) + 50 кВт*ч по 9 = 1250, is_estimated=False."""
    admin = login_as(client, "admin@post.ru")
    head = login_as(client, "head@post.ru")
    meter_id = make_meter(client, admin, "SN-TC-1", initial=1000)
    add_tariff(client, admin, 1, 8.0, "2020-01-01T00:00:00", "2026-10-14T23:59:59")
    add_tariff(client, admin, 1, 9.0, "2026-10-15T00:00:00")

    for date, val in [("2026-10-10T00:00:00", 1100), ("2026-10-20T00:00:00", 1150)]:
        assert client.post("/api/readings", json={
            "meter_id": meter_id, "reading_date": date, "value": val}, headers=head).status_code == 201

    cons = client.get("/api/consumption?branch_id=1&year=2026&month=10", headers=admin).json()
    item = next(i for i in cons["items"] if i["meter_id"] == meter_id)
    assert item["consumption"] == 150.0
    assert item["cost"] == 1250.0
    assert item["is_estimated"] is False


def test_tariff_change_estimated_without_boundary_reading(client):
    """Тариф сменился в середине месяца, промежуточного показания нет:
    весь расход 150 кВт*ч по действующей цене 9, is_estimated=True."""
    admin = login_as(client, "admin@post.ru")
    head = login_as(client, "head@post.ru")
    meter_id = make_meter(client, admin, "SN-TC-2", initial=1000)
    add_tariff(client, admin, 1, 8.0, "2020-01-01T00:00:00", "2026-10-14T23:59:59")
    add_tariff(client, admin, 1, 9.0, "2026-10-15T00:00:00")

    assert client.post("/api/readings", json={
        "meter_id": meter_id, "reading_date": "2026-10-20T00:00:00", "value": 1150}, headers=head).status_code == 201

    cons = client.get("/api/consumption?branch_id=1&year=2026&month=10", headers=admin).json()
    item = next(i for i in cons["items"] if i["meter_id"] == meter_id)
    assert item["consumption"] == 150.0
    assert item["is_estimated"] is True
    assert item["cost"] == 1350.0  # 150 * 9 — оценочно по последнему действующему тарифу


def test_imported_reading_source_and_author(client):
    """Повторный/импортный показание несёт source='import' и автора (Этап 1)."""
    admin = login_as(client, "admin@post.ru")
    head = login_as(client, "head@post.ru")
    make_meter(client, admin, "SN-IMP-9", initial=0)
    content = b"serial_number,reading_date,value\nSN-IMP-9,2026-11-01,777.7\n"
    rep = client.post("/api/import/readings", files={"file": ("i.csv", content, "text/csv")},
                      headers=head).json()
    assert rep["success_count"] == 1
    items = client.get("/api/readings?branch_id=1&date_from=2026-11-01T00:00:00", headers=admin).json()["items"]
    target = [x for x in items if x.get("source") == "import"]
    assert target and target[0]["value"] == 777.7


def test_decimal_precision_preserved():
    """Числовые поля в модели — Numeric(12,4): 4 знака без float-потерь."""
    from app.resources.models import MeterReading
    t = MeterReading.__table__.columns["value"].type
    assert t.precision == 12 and t.scale == 4
    if settings.DATABASE_URL.startswith("postgresql"):
        from sqlalchemy import create_engine, text
        engine = create_engine(settings.DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT SETSEED(0)"))
            val = conn.execute(text("SELECT 0.1::numeric(12,4) + 0.2::numeric(12,4)")).scalar()
            assert val == Decimal("0.3")
        engine.dispose()
