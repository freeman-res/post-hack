

from app.resources.models import ResourceType


def meter_payload(branch_id=1, serial="M-TEST", initial_reading=10):
    return {
        "serial_number": serial,
        "branch_id": branch_id,
        "resource_type_id": 1,
        "install_date": "2026-01-01T00:00:00",
        "status": "active",
        "initial_reading": initial_reading,
    }


def ensure_resource(seeded):
    with seeded() as db:
        if db.get(ResourceType, 1) is None:
            db.add(ResourceType(id=1, name="Вода", unit="м3"))
            db.commit()


def test_meter_listing_and_writes_are_branch_scoped(api, seeded):
    ensure_resource(seeded)
    foreign = api("admin", "POST", "/meters", json=meter_payload(2, "M-FR-1"))
    assert foreign.status_code == 201
    assert api("head", "GET", "/meters").json() == []
    assert api("head", "GET", "/meters", params={"branch_id": 2}).status_code == 403
    assert api("head", "PATCH", f"/meters/{foreign.json()['id']}", json={"status": "inactive"}).status_code == 403
    assert api("manager", "POST", "/meters", json=meter_payload(3, "M-RM-3")).status_code == 201
    assert api("manager", "POST", "/meters", json=meter_payload(2, "M-RM-2")).status_code == 403


def test_reading_validation_and_branch_scope(api, seeded):
    ensure_resource(seeded)
    own = api("head", "POST", "/meters", json=meter_payload(1, "M-READ-1"))
    assert own.status_code == 201
    meter_id = own.json()["id"]
    assert api("employee", "POST", "/readings", json={
        "meter_id": meter_id, "reading_date": "2026-01-02T00:00:00", "value": 20
    }).status_code == 201
    assert api("employee", "POST", "/readings", json={
        "meter_id": meter_id, "reading_date": "2026-01-02T00:00:00", "value": 21
    }).status_code == 400
    assert api("employee", "POST", "/readings", json={
        "meter_id": meter_id, "reading_date": "2026-01-03T00:00:00", "value": -1
    }).status_code == 422
    foreign = api("admin", "POST", "/meters", json=meter_payload(2, "M-READ-2"))
    assert foreign.status_code == 201
    assert api("employee", "POST", "/readings", json={
        "meter_id": foreign.json()["id"], "reading_date": "2026-01-02T00:00:00", "value": 20
    }).status_code == 403


def test_monthly_analytics_is_branch_scoped(api, seeded):
    ensure_resource(seeded)
    assert api("head", "GET", "/readings/analytics/branch/2/monthly", params={
        "year": 2026, "month": 1
    }).status_code == 403
    assert api("manager", "GET", "/readings/analytics/branch/2/monthly", params={
        "year": 2026, "month": 1
    }).status_code == 403
    assert api("manager", "GET", "/readings/analytics/branch/3/monthly", params={
        "year": 2026, "month": 1
    }).status_code == 200


def test_monthly_analytics_uses_previous_month_baseline(api, seeded):
    ensure_resource(seeded)
    meter = api("head", "POST", "/meters", json=meter_payload(1, "M-MONTH-1", 10)).json()
    assert api("head", "POST", "/readings", json={
        "meter_id": meter["id"], "reading_date": "2026-01-15T00:00:00", "value": 100
    }).status_code == 201
    assert api("head", "POST", "/readings", json={
        "meter_id": meter["id"], "reading_date": "2026-02-15T00:00:00", "value": 150
    }).status_code == 201
    report = api("head", "GET", "/readings/analytics/branch/1/monthly", params={
        "year": 2026, "month": 2
    })
    assert report.status_code == 200
    assert report.json()["consumption_by_type"]["1"] == 50
    assert report.json()["data_gaps_by_type"] == {}
