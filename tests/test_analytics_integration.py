from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.analytics.service import Query
from app.analytics.source import load_analytics
from app.branches.models import Branch, BranchType, Region
from app.core import audit_models  # noqa: F401 - register mapped tables
from app.database.base import Base
from app.dictionaries.models import EquipmentType, WorkType
from app.maintenance.models import MaintenanceTask
from app.resources.models import Attendance, Meter, MeterReading, ResourceType, Tariff
from app.users.models import User


def test_shared_models_monthly_delta_cost_scope_and_work():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Region(id=1, name="A"), Region(id=2, name="B"),
                    BranchType(id=1, name="post"), ResourceType(id=1, name="power", unit="kWh"),
                    WorkType(id=1, name="repair", code="repair")])
        db.flush()
        db.add_all([
            Branch(id=1, index="1", name="One", region_id=1, city="A", address="A",
                   branch_type_id=1, area=100),
            Branch(id=2, index="2", name="Two", region_id=2, city="B", address="B",
                   branch_type_id=1, area=100),
        ])
        db.flush()
        user = User(id=1, email="head@example.org", hashed_password="x",
                    role="branch_head", branch_id=1, region_id=1)
        db.add_all([
            user,
            Meter(id=1, serial_number="one", branch_id=1, resource_type_id=1,
                  install_date=datetime(2026, 1, 1), initial_reading=0),
            Meter(id=2, serial_number="two", branch_id=2, resource_type_id=1,
                  install_date=datetime(2026, 1, 1), initial_reading=0),
            Tariff(resource_type_id=1, price=Decimal("5"), valid_from=datetime(2026, 1, 1)),
            Attendance(branch_id=1, year=2026, month=2, visitors_count=10),
            MaintenanceTask(id=1, branch_id=1, work_type_id=1, title="Inspect",
                            planned_date=date(2026, 2, 20)),
        ])
        db.flush()
        db.add_all([
            MeterReading(meter_id=1, reading_date=datetime(2026, 1, 31), value=100),
            MeterReading(meter_id=1, reading_date=datetime(2026, 2, 28), value=120),
            MeterReading(meter_id=1, reading_date=datetime(2026, 3, 31), value=160),
            MeterReading(meter_id=2, reading_date=datetime(2026, 1, 31), value=100),
            MeterReading(meter_id=2, reading_date=datetime(2026, 2, 28), value=999),
        ])
        db.commit()
        analytics = load_analytics(db, user)
        rows = analytics.consumption(Query(date(2026, 2, 1), date(2026, 3, 31)))["items"]
        assert [row["consumption"] for row in rows] == ["20.00", "40.00"]
        assert [row["cost_rub"] for row in rows] == ["100.00", "200.00"]
        assert rows[0]["per_visitor"] == "2.0000"
        assert rows[1]["change_previous_pct"] == "100.00"
        assert analytics.overview(Query(date(2026, 2, 1), date(2026, 2, 28)),
                                  today=date(2026, 3, 1))["overdue_work_count"] == 1
        assert all(row.branch_id == 1 for row in analytics.observations)

        db.add(Meter(id=3, serial_number="missing", branch_id=1, resource_type_id=1,
                     install_date=datetime(2026, 1, 1), initial_reading=0))
        db.flush()
        db.add_all([
            MeterReading(meter_id=3, reading_date=datetime(2026, 1, 31), value=10),
            MeterReading(meter_id=3, reading_date=datetime(2026, 3, 31), value=30),
        ])
        db.commit()
        incomplete = load_analytics(db, user)
        february = incomplete.consumption(Query(date(2026, 2, 1), date(2026, 2, 28)))["items"][0]
        assert february["quality"] == "missing"
        assert february["consumption"] is None
        assert february["cost_rub"] is None


def test_first_of_month_reading_reports_the_preceding_month():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([Region(id=1, name="A"), BranchType(id=1, name="post"),
                    ResourceType(id=1, name="power", unit="kWh")])
        db.flush()
        db.add(Branch(id=1, index="1", name="One", region_id=1, city="A", address="A",
                      branch_type_id=1, area=100))
        db.add(User(id=1, email="admin@example.org", hashed_password="x", role="admin"))
        db.add(Meter(id=1, serial_number="one", branch_id=1, resource_type_id=1,
                     install_date=datetime(2025, 12, 1), initial_reading=0))
        db.flush()
        db.add_all([MeterReading(meter_id=1, reading_date=datetime(2026, 1, 1), value=100),
                    MeterReading(meter_id=1, reading_date=datetime(2026, 2, 1), value=120),
                    MeterReading(meter_id=1, reading_date=datetime(2026, 3, 1), value=160)])
        db.commit()
        items = load_analytics(db, db.get(User, 1)).consumption(
            Query(date(2026, 1, 1), date(2026, 2, 28)))["items"]
        assert [(item["period_start"], item["consumption"]) for item in items] == [
            ("2026-01-01", "20.00"), ("2026-02-01", "40.00")]
