from datetime import date, timedelta

import pytest

from app.dictionaries.models import Periodicity
from app.maintenance.models import TaskStatus
from app.maintenance.service import is_overdue, next_date, today


def new_task(api, role="head", **extra):
    body = {"branch_id": 1, "work_type_id": 1, "title": "Работа",
            "planned_date": today().isoformat(), **extra}
    return api(role, "POST", "/maintenance", json=body)


@pytest.mark.parametrize("shift,status,expected", [
    (-1, TaskStatus.PLANNED, True), (-1, TaskStatus.IN_PROGRESS, True), (0, TaskStatus.PLANNED, False),
    (-1, TaskStatus.DONE, False), (-1, TaskStatus.CANCELLED, False), (1, TaskStatus.PLANNED, False)])
def test_overdue_rule(shift, status, expected):
    assert is_overdue(today() + timedelta(days=shift), status) is expected


def test_next_date_end_of_month():
    assert next_date(date(2027, 1, 31), Periodicity.MONTHLY) == date(2027, 2, 28)
    assert next_date(date(2026, 12, 15), Periodicity.MONTHLY) == date(2027, 1, 15)
    assert next_date(date(2026, 12, 15), Periodicity.ONCE) is None


def test_create_calendar_complete_history(api):
    task = new_task(api).json()
    window = {"date_from": today().isoformat(), "date_to": today().isoformat()}
    assert [t["id"] for t in api("head", "GET", "/maintenance/calendar", params=window).json()["items"]] == [task["id"]]
    done = api("head", "POST", f"/maintenance/{task['id']}/complete", json={"actual_cost": 100})
    assert done.status_code == 200 and done.json()["status"] == "done"
    assert done.json()["completed_by_id"] == 3
    history = api("head", "GET", f"/maintenance/{task['id']}/history").json()
    assert [h["new_status"] for h in history] == ["planned", "done"]
    assert api("head", "POST", f"/maintenance/{task['id']}/complete", json={}).status_code == 409


def test_reminders(api):
    late = new_task(api, planned_date=(today() - timedelta(days=2)).isoformat()).json()
    soon = new_task(api, planned_date=(today() + timedelta(days=2)).isoformat()).json()
    body = api("head", "GET", "/maintenance/overdue").json()
    assert [t["id"] for t in body["overdue"]] == [late["id"]] and body["overdue"][0]["is_overdue"]
    assert [t["id"] for t in body["upcoming"]] == [soon["id"]]


def test_periodic_task_creates_one_repeat(api):
    task = new_task(api, periodicity="weekly").json()
    url = f"/maintenance/{task['id']}/complete"
    api("head", "POST", url, json={})
    api("head", "POST", url, json={})
    items = api("head", "GET", "/maintenance").json()["items"]
    assert len(items) == 2 and items[1]["parent_task_id"] == task["id"]
    assert items[1]["planned_date"] == (today() + timedelta(weeks=1)).isoformat()


def test_access_by_role(api):
    foreign = new_task(api, "admin", branch_id=2).json()
    assert new_task(api, "head", branch_id=2).status_code == 403
    assert new_task(api, "tech", branch_id=3).status_code == 403
    assert new_task(api, "manager", branch_id=3).status_code == 201
    assert new_task(api, "manager", branch_id=2).status_code == 403
    assert new_task(api, "employee").status_code == 403
    for role in ("head", "employee", "tech", "manager"):
        assert api(role, "GET", f"/maintenance/{foreign['id']}").status_code == 403
        assert foreign["id"] not in [t["id"] for t in api(role, "GET", "/maintenance").json()["items"]]


def test_regional_manager_cannot_assign_responsible_from_other_region(api):
    # Manager #2 can create in region 1, but employee #6 belongs to region 2.
    task = new_task(api, "manager", branch_id=1, responsible_user_id=6)
    assert task.status_code == 422


def test_employee_cannot_change_assigned_task_status(api):
    mine = new_task(api, responsible_user_id=4).json()
    assert api("employee", "POST", f"/maintenance/{mine['id']}/start").status_code == 403
    assert api("employee", "POST", f"/maintenance/{mine['id']}/complete", json={}).status_code == 403
    # Employee's role is read-only for maintenance works, even when assigned.
    assert api("employee", "GET", f"/maintenance/{mine['id']}").json()["status"] == "planned"


def test_links_are_validated(api):
    equipment = api("admin", "POST", "/equipment",
                    json={"branch_id": 2, "equipment_type_id": 1, "name": "Котёл"}).json()
    assert new_task(api, equipment_id=equipment["id"]).status_code == 422
    assert new_task(api, work_type_id=999).status_code == 422
    assert new_task(api, meter_id=999).status_code == 422
    task = new_task(api).json()
    assert api("head", "PATCH", f"/maintenance/{task['id']}", json={"title": None}).status_code == 422


def test_history_survives_equipment_archive(api):
    equipment = api("head", "POST", "/equipment",
                    json={"branch_id": 1, "equipment_type_id": 1, "name": "Котёл"}).json()
    new_task(api, equipment_id=equipment["id"])
    assert api("head", "PATCH", f"/equipment/{equipment['id']}", json={"is_archived": True}).status_code == 200
    assert api("head", "GET", "/equipment").json()["total"] == 0
    assert len(api("head", "GET", f"/equipment/{equipment['id']}/history").json()) == 1
    assert new_task(api, equipment_id=equipment["id"]).status_code == 422


def test_task_output_exposes_analytics_fields(api):
    equipment = api("head", "POST", "/equipment",
                    json={"branch_id": 1, "equipment_type_id": 1, "name": "Тестовый котёл"}).json()
    task = new_task(api, equipment_id=equipment["id"]).json()
    assert task["planned_date"]
    assert task["kind"] == "repair"
    assert task["work_type_name"] == "Ремонт"
    assert task["equipment_name"] == "Тестовый котёл"
    unlinked = new_task(api).json()
    assert unlinked["equipment_name"] is None

