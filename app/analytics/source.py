"""Convert the shared SQLAlchemy models into read-only monthly analytics."""

from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.branches.models import Branch as BranchRow
from app.maintenance.models import Equipment, MaintenanceTask
from app.resources.models import Attendance, Meter, MeterReading, ResourceType, Tariff
from app.users.models import User

from .models import Branch, Observation, Principal, Work
from .service import Analytics


def _month_after(year: int, month: int) -> date:
    return date(year + (month == 12), month % 12 + 1, 1)


def _visible(db: Session, user: User) -> list[BranchRow]:
    query = db.query(BranchRow).filter(BranchRow.is_archived.is_(False))
    role = str(getattr(user.role, "value", user.role))
    if role == "admin":
        return query.all()
    if role == "regional_manager" and user.region_id is not None:
        return query.filter(BranchRow.region_id == user.region_id).all()
    if role in {"branch_head", "employee", "maintenance"} and user.branch_id is not None:
        return query.filter(BranchRow.id == user.branch_id).all()
    return []


def load_analytics(db: Session, user: User) -> Analytics:
    visible = _visible(db, user)
    ids = {branch.id for branch in visible}
    role = str(getattr(user.role, "value", user.role))
    principal = Principal(
        user_id=user.id, role=role, region_id=user.region_id,
        branch_id=user.branch_id,
        allowed_branch_ids=frozenset(ids) if role == "maintenance" else frozenset(),
    )
    branches = [
        Branch(row.id, row.name, row.region_id, row.branch_type_id,
               Decimal(str(row.area)) if row.area is not None else None, row.work_hours)
        for row in visible
    ]
    if not ids:
        return Analytics(branches, [], [], principal)

    meters = db.query(Meter).filter(Meter.branch_id.in_(ids)).all()
    meter_ids = [meter.id for meter in meters]
    resources = {item.id: item for item in db.query(ResourceType).all()}
    readings = defaultdict(list)
    if meter_ids:
        for row in (db.query(MeterReading)
                    .filter(MeterReading.meter_id.in_(meter_ids))
                    .order_by(MeterReading.meter_id, MeterReading.reading_date, MeterReading.id)):
            readings[row.meter_id].append(row)

    # Keep the last reading of each calendar month. A complete monthly delta
    # needs two consecutive months for every meter of that branch/resource.
    by_resource = defaultdict(list)
    for meter in meters:
        by_resource[(meter.branch_id, meter.resource_type_id)].append(meter)

    tariffs = defaultdict(list)
    for tariff in (db.query(Tariff).order_by(Tariff.valid_from.desc(), Tariff.id.desc())):
        tariffs[tariff.resource_type_id].append(tariff)
    attendance = {
        (row.branch_id, row.year, row.month): row.visitors_count
        for row in db.query(Attendance).filter(Attendance.branch_id.in_(ids))
    }
    observations = []
    for (branch_id, resource_id), group in by_resource.items():
        unit = resources[resource_id].unit if resource_id in resources else ""
        per_meter = {}
        months = set()
        first_day_cadence = all(
            reading.reading_date.day == 1 for meter in group for reading in readings[meter.id]
        )
        for meter in group:
            latest = {}
            for reading in readings[meter.id]:
                key = (reading.reading_date.year, reading.reading_date.month)
                latest[key] = reading
                months.add(key)
            per_meter[meter.id] = latest
        if not months:
            continue
        first = min(date(year, month, 1) for year, month in months)
        last = max(date(year, month, 1) for year, month in months)
        current = _month_after(first.year, first.month)
        while current <= last:
            year, month = current.year, current.month
            current = date(year, month, 1)
            previous = date(year - (month == 1), (month - 2) % 12 + 1, 1)
            deltas = []
            prices = []
            for meter in group:
                history = per_meter[meter.id]
                end = history.get((year, month))
                start = history.get((previous.year, previous.month))
                if end is None or start is None:
                    break
                delta = Decimal(end.value) - Decimal(start.value)
                if delta < 0:
                    break  # meter reset/replacement: do not invent consumption
                deltas.append(delta)
                tariff = next((item for item in tariffs[resource_id]
                               if item.valid_from <= end.reading_date
                               and (item.valid_to is None or item.valid_to >= end.reading_date)), None)
                prices.append(Decimal(tariff.price) if tariff else None)
            complete = len(deltas) == len(group)
            amount = sum(deltas, Decimal("0")) if complete else None
            cost = sum((quantity * price for quantity, price in zip(deltas, prices)),
                       Decimal("0")) if complete and all(price is not None for price in prices) else None
            # The weighted price is only used to estimate potential savings.
            price = cost / amount if cost is not None and amount else (
                prices[0] if complete and len(set(prices)) == 1 else None
            )
            period_start = previous if first_day_cadence else current
            observations.append(Observation(
                branch_id, resource_id, unit, period_start, _month_after(period_start.year, period_start.month),
                amount, cost,
                price, attendance.get((branch_id, period_start.year, period_start.month)),
                "actual" if complete else "missing",
            ))
            current = _month_after(year, month)

    equipment = {row.id: row.name for row in db.query(Equipment).filter(Equipment.branch_id.in_(ids))}
    works = [
        Work(row.id, row.branch_id, row.planned_date,
             str(getattr(row.status, "value", row.status)),
             row.work_type.code if row.work_type else "maintenance",
             equipment.get(row.equipment_id))
        for row in db.query(MaintenanceTask).filter(MaintenanceTask.branch_id.in_(ids))
    ]
    return Analytics(branches, observations, works, principal)
