from app.resources.models import ResourceType


def test_tariff_rejects_archived_or_missing_resource(api, seeded):
    with seeded() as db:
        db.add(ResourceType(id=1, name="Газ", unit="м3", is_archived=True))
        db.commit()
    body = {"resource_type_id": 1, "price": 1.2, "valid_from": "2026-01-01T00:00:00"}
    assert api("admin", "POST", "/tariffs", json=body).status_code == 422
    body["resource_type_id"] = 999
    assert api("admin", "POST", "/tariffs", json=body).status_code == 422


def test_tariff_period_validation_and_overlap(api, seeded):
    with seeded() as db:
        db.add(ResourceType(id=1, name="Газ", unit="м3"))
        db.commit()
    base = {"resource_type_id": 1, "price": 1.2, "valid_from": "2026-01-01T00:00:00",
            "valid_to": "2026-03-01T00:00:00"}
    assert api("admin", "POST", "/tariffs", json={**base, "price": -1}).status_code == 422
    assert api("admin", "POST", "/tariffs", json={**base,
        "valid_to": "2025-12-01T00:00:00"}).status_code == 422
    assert api("admin", "POST", "/tariffs", json=base).status_code == 201
    assert api("admin", "POST", "/tariffs", json={**base,
        "valid_from": "2026-02-01T00:00:00", "valid_to": None}).status_code == 409
