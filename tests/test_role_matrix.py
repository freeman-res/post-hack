from app.maintenance.service import today


def body(**extra):
    return {"branch_id": 1, "work_type_id": 1, "title": "Работа",
            "planned_date": today().isoformat(), **extra}


def test_technician_changes_only_status(api):
    assert api("tech", "POST", "/maintenance", json=body()).status_code == 403
    task = api("head", "POST", "/maintenance", json=body(responsible_user_id=5)).json()
    url = f"/maintenance/{task['id']}"
    for change in ({"title": "x"}, {"planned_cost": 1}, {"planned_date": "2030-01-01"},
                   {"responsible_user_id": 3}):
        assert api("tech", "PATCH", url, json=change).status_code == 403, change
    assert api("tech", "PATCH", url, json={"status": "in_progress", "comment": "начал"}).status_code == 200
    done = api("tech", "POST", url + "/complete", json={"actual_cost": 10})
    assert done.status_code == 200 and done.json()["title"] == "Работа"


def test_regional_manager_fills_but_does_not_overwrite(api):
    for key in ("windows", "doors"):
        api("admin", "POST", "/custom-fields", json={"name": key, "key": key, "field_type": "number"})
    url = "/branches/1/custom-values"
    assert api("manager", "PUT", url, json={"values": {"windows": 3}}).status_code == 200
    assert api("manager", "PUT", url, json={"values": {"windows": 3, "doors": 1}}).status_code == 200
    for value in (4, None):
        assert api("manager", "PUT", url, json={"values": {"windows": value}}).status_code == 403
    assert api("head", "PUT", url, json={"values": {"windows": 4}}).status_code == 200


def test_only_admin_edits_contractors(api):
    for role in ("manager", "head", "employee", "tech"):
        assert api(role, "POST", "/contractors", json={"name": "x"}).status_code == 403
    assert api("admin", "POST", "/contractors", json={"name": "x"}).status_code == 201
