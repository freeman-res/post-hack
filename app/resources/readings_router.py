from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from decimal import Decimal
from calendar import monthrange
from app.database.session import get_db
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access
from app.core.audit import log_audit
from pydantic import BaseModel, Field
from typing import Optional

router = APIRouter(prefix="/api/readings", tags=["readings"])


class ReadingCreate(BaseModel):
    meter_id: int
    reading_date: datetime
    value: float = Field(..., ge=0)  # отрицательные показания запрещены (и на уровне БД)


class ReadingResponse(BaseModel):
    id: int
    meter_id: int
    reading_date: datetime
    value: float
    # None = первое показание принято за базу (ТЗ п. 5), НЕ 0
    consumption: Optional[float] = None
    cost: Optional[float] = None  # ТЗ п. 5: при отсутствии тарифа не подставляем ноль
    tariff_missing: bool = False
    class Config:
        from_attributes = True


@router.post("", response_model=ReadingResponse, status_code=201)
def add_reading(
    data: ReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.EMPLOYEE]))
):
    meter = db.query(Meter).filter(Meter.id == data.meter_id).first()
    if not meter:
        raise HTTPException(status_code=404, detail="Счётчик не найден")

    # Внесение показания — только в своей области; maintenance только читает (ТЗ п. 3)
    check_branch_access(current_user, meter.branch_id, db, require_write=True)
    reading_date = data.reading_date
    if reading_date.tzinfo is not None:
        reading_date = reading_date.astimezone(timezone.utc).replace(tzinfo=None)
    if reading_date < meter.install_date:
        raise HTTPException(status_code=422, detail="Reading is before meter installation")

    # 🔥 ИСПРАВЛЕНИЕ 2: Защита от дубликатов (meter_id + reading_date)
    existing = db.query(MeterReading).filter(
        MeterReading.meter_id == data.meter_id,
        MeterReading.reading_date == reading_date
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Показание за эту дату уже существует")

    last_reading = db.query(MeterReading).filter(
        MeterReading.meter_id == data.meter_id
    ).order_by(MeterReading.reading_date.desc()).first()
    if last_reading and reading_date < last_reading.reading_date:
        raise HTTPException(status_code=409, detail="Earlier readings must be entered first")

    # Numeric(12,4) из БД приходит как Decimal — считаем в Decimal без float-ошибок
    value = Decimal(str(data.value))
    initial = Decimal(str(meter.initial_reading or 0))

    if last_reading:
        if value < Decimal(str(last_reading.value)):
            raise HTTPException(status_code=400,
                detail=f"Ошибка: новое показание ({value}) меньше предыдущего ({last_reading.value})")
        consumption = value - Decimal(str(last_reading.value))
    elif initial > 0:
        if value < initial:
            raise HTTPException(status_code=400,
                detail=f"Ошибка: новое показание ({value}) меньше начального ({initial})")
        consumption = value - initial
    else:
        # Первое показание без истории и без initial_reading > 0 — это база, а не расход (ТЗ п. 5)
        consumption = None

    tariff = db.query(Tariff).filter(
        Tariff.resource_type_id == meter.resource_type_id,
        Tariff.valid_from <= reading_date,
        (Tariff.valid_to == None) | (Tariff.valid_to >= reading_date)
    ).order_by(Tariff.valid_from.desc(), Tariff.id.desc()).first()

    cost = consumption * tariff.price if (tariff and consumption is not None) else None
    tariff_missing = tariff is None and consumption is not None

    new_reading = MeterReading(
        meter_id=data.meter_id,
        reading_date=reading_date,
        value=value,
        created_by=current_user.id,  # автор внесения (ТЗ п. 5)
        source="manual",              # источник: вручную
    )
    db.add(new_reading)
    try:
        # гонка/обход проверки: UniqueConstraint uq_meter_reading_date и
        # CheckConstraint ck_reading_value_non_negative -> 400, не 500
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Нарушение ограничений: дубликат показания или недопустимое значение")
    db.refresh(new_reading)

    log_audit(db, user_id=current_user.id, entity_type="reading", entity_id=new_reading.id,
              action="create", details={"meter_id": new_reading.meter_id,
                                        "value": str(new_reading.value),
                                        "reading_date": str(new_reading.reading_date)})

    return {"id": new_reading.id, "meter_id": new_reading.meter_id, "reading_date": new_reading.reading_date,
            "value": new_reading.value, "consumption": float(consumption) if consumption is not None else None,
            "cost": float(cost) if cost is not None else None, "tariff_missing": tariff_missing}


@router.get("/analytics/branch/{branch_id}/monthly")
def get_monthly_consumption(
    branch_id: int, year: int, month: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    check_branch_access(current_user, branch_id, db)  # чтение в своей области
    # Потребление считаем по КАЖДОМУ счётчику отдельно (max-min за месяц),
    # затем суммируем по resource_type — иначе разные счётчики одного ресурса смешиваются.
    if not 1 <= month <= 12 or not 1900 <= year <= 2100:
        raise HTTPException(status_code=422, detail="Invalid month or year")
    from app.analytics.source import load_analytics

    analytics = load_analytics(db, current_user)
    rows = [
        row for row in analytics.observations
        if row.branch_id == branch_id and row.period_start.year == year
        and row.period_start.month == month
    ]
    totals = {str(row.resource_type_id): float(row.consumption)
              for row in rows if row.consumption is not None}
    gaps = {str(row.resource_type_id): 1 for row in rows if row.quality == "missing"}
    partial = {}
    # Keep the older endpoint's within-month result for multiple readings,
    # explicitly marked as partial when a previous-month baseline is absent.
    meters = db.query(Meter).filter(Meter.branch_id == branch_id).all()
    missing_types = {str(meter.resource_type_id) for meter in meters} - totals.keys()
    if missing_types:
        month_start = datetime(year, month, 1)
        month_end = datetime(year + (month == 12), month % 12 + 1, 1)
        by_type = {}
        incomplete = set()
        for meter in meters:
            key = str(meter.resource_type_id)
            if key not in missing_types:
                continue
            values = [
                row.value for row in db.query(MeterReading).filter(
                    MeterReading.meter_id == meter.id,
                    MeterReading.reading_date >= month_start,
                    MeterReading.reading_date < month_end,
                )
            ]
            if not values:
                continue
            if len(values) < 2:
                incomplete.add(key)
                continue
            by_type[key] = by_type.get(key, Decimal("0")) + max(values) - min(values)
        for key, value in by_type.items():
            if key in incomplete:
                continue
            totals[key] = float(value)
            partial[key] = True
    return {"branch_id": branch_id, "year": year, "month": month,
            "consumption_by_type": totals, "data_gaps_by_type": gaps,
            "partial_by_type": partial}
