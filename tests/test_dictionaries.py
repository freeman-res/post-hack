import pytest


@pytest.mark.parametrize("kind,body", [
    ("branch_types", {"name": "Новый тип"}), ("resource_types", {"name": "Пар", "unit": "т"}),
    ("equipment_types", {"name": "Лифт"}), ("work_types", {"name": "Покраска"})])
def test_admin_adds_and_archives(api, kind, body):
    assert api("head", "POST", f"/dictionaries/{kind}", json=body).status_code == 403
    item = api("admin", "POST", f"/dictionaries/{kind}", json=body)
    assert item.status_code == 201
    if kind == "work_types":
        assert item.json()["code"] == "pokraska"
        assert api("admin", "PATCH", f"/dictionaries/{kind}/{item.json()['id']}", json={"code": "changed"}).status_code == 422
    assert api("admin", "POST", f"/dictionaries/{kind}", json=body).status_code == 409
    url = f"/dictionaries/{kind}/{item.json()['id']}"
    assert api("admin", "PATCH", url, json={"is_archived": True}).status_code == 200
    assert body["name"] not in [i["name"] for i in api("head", "GET", f"/dictionaries/{kind}").json()]


def test_resource_needs_unit(api):
    assert api("admin", "POST", "/dictionaries/resource_types", json={"name": "Пар"}).status_code == 422


def add_field(api, key, field_type, **extra):
    return api("admin", "POST", "/custom-fields",
               json={"name": key, "key": key, "field_type": field_type, **extra})


def test_four_field_types(api):
    for key, kind in [("note", "text"), ("seats", "number"), ("opened", "date"), ("ramp", "boolean")]:
        assert add_field(api, key, kind).status_code == 201
    good = {"note": "текст", "seats": 2.5, "opened": "2026-11-28", "ramp": False}
    saved = api("head", "PUT", "/branches/1/custom-values", json={"values": good})
    assert saved.status_code == 200
    assert {v["key"]: v["value"] for v in saved.json()} == good

    for key, bad in [("note", 5), ("note", "  "), ("seats", "5"), ("seats", True),
                     ("opened", "2026-02-30"), ("opened", "28.11.2026"), ("ramp", "да"), ("ramp", 1),
                     ("unknown", 1)]:
        reply = api("head", "PUT", "/branches/1/custom-values", json={"values": {key: bad}})
        assert reply.status_code == 422, (key, bad)


def test_field_rules(api):
    first = add_field(api, "seats", "number").json()
    assert add_field(api, "seats", "text").status_code == 409
    assert add_field(api, "Плохой ключ", "text").status_code == 422
    add_field(api, "village", "text", branch_type_id=2, is_required=True)
    url = "/branches/1/custom-values"  # тип отделения 1: поле village к нему не относится
    assert [v["key"] for v in api("head", "GET", url).json()] == ["seats"]
    assert api("admin", "PUT", "/branches/3/custom-values", json={"values": {"seats": 1}}).status_code == 422
    api("head", "PUT", url, json={"values": {"seats": 3}})
    change = api("admin", "PATCH", f"/custom-fields/{first['id']}", json={"field_type": "text"})
    assert change.status_code == 409
    assert api("head", "PUT", "/branches/2/custom-values", json={"values": {"seats": 1}}).status_code == 403


def test_patch_custom_field_preserves_branch_type_scope(api):
    field = add_field(api, "scoped_note", "text", branch_type_id=2).json()
    patch = api("admin", "PATCH", f"/custom-fields/{field['id']}", json={"name": "Новое имя"})
    assert patch.status_code == 200
    assert patch.json()["branch_type_id"] == 2


def test_employee_cannot_read_contractor_contacts(api):
    assert api("employee", "GET", "/contractors").status_code == 403
    assert api("head", "GET", "/contractors").status_code == 200
