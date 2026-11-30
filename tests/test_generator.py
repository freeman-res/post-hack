from collections import Counter

from sqlalchemy import func, select

from app.maintenance.models import MaintenanceTask
from app.resources.models import MeterReading
from data.generate_data import generate, load


def test_reproducible_and_consistent():
    data = generate()
    assert data == generate()
    assert len(data["branches"]) == 120 and len(data["maintenance_tasks"]) == 500
    assert Counter(a["category"] for a in data["anomalies"]) == {"consumption": 20, "data_gap": 6, "overdue": 10}
    by_meter = {}
    for r in data["meter_readings"]:
        by_meter.setdefault(r["meter_id"], []).append((r["reading_date"], r["value"]))
    for rows in by_meter.values():
        assert rows == sorted(rows) and [v for _, v in rows] == sorted(v for _, v in rows)
    assert all(row["id"] >= 1000 for table, rows in data.items() if table != "anomalies" for row in rows)


def test_second_load_adds_nothing(session_factory):
    data = generate()
    with session_factory() as db:
        first = load(data, db)
        db.get(MaintenanceTask, 1000).title = "Изменено пользователем"
        db.commit()
        second = load(data, db)
        assert first["maintenance_tasks"] == 500 and not any(second.values())
        assert db.get(MaintenanceTask, 1000).title == "Изменено пользователем"
        assert db.execute(select(func.count(MeterReading.id))).scalar() == len(data["meter_readings"])


def test_loader_refuses_id_collision_and_rolls_back(seeded):
    from app.branches.models import Branch
    import pytest

    data = generate()
    with seeded() as db:
        # Существующий ID 1000 принадлежит чужому отделению. До него loader успеет
        # подготовить справочники, поэтому проверяем и защиту, и rollback.
        db.add(Branch(id=1000, index="FOREIGN-1000", name="Чужое отделение", region_id=1,
                      city="Город", address="Адрес", branch_type_id=1))
        db.commit()
        with pytest.raises(ValueError, match="Конфликт ID демо-данных"):
            load(data, db)
        assert db.query(Branch).count() == 4  # fixture 3 + чужая; демо-branches не добавлены
