from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from app.database.session import get_db
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel

router = APIRouter(prefix="/api/readings", tags=["readings"])


class ReadingCreate(BaseModel):
    meter_id: int
    reading_date: datetime
    value: float


class ReadingResponse(BaseModel):
    id: int
    meter_id: int
    reading_date: datetime
    value: float
    consumption: float  # <-- ИСПРАВЛЕНО: было int, стало float
    cost: float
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

    # 🔥 ИСПРАВЛЕНИЕ 2: Защита от дубликатов (meter_id + reading_date)
    existing = db.query(MeterReading).filter(
        MeterReading.meter_id == data.meter_id,
        MeterReading.reading_date == data.reading_date
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Показание за эту дату уже существует")

    last_reading = db.query(MeterReading).filter(
        MeterReading.meter_id == data.meter_id
    ).order_by(MeterReading.reading_date.desc()).first()

    last_value = last_reading.value if last_reading else meter.initial_reading

    if data.value < last_value:
        raise HTTPException(status_code=400, detail=f"Ошибка: новое показание ({data.value}) меньше предыдущего ({last_value})")

    consumption = data.value - last_value

    tariff = db.query(Tariff).filter(
        Tariff.resource_type_id == meter.resource_type_id,
        Tariff.valid_from <= data.reading_date,
        (Tariff.valid_to == None) | (Tariff.valid_to >= data.reading_date)
    ).first()

    cost = consumption * tariff.price if tariff else 0.0

    new_reading = MeterReading(meter_id=data.meter_id, reading_date=data.reading_date, value=data.value)
    db.add(new_reading)
    db.commit()
    db.refresh(new_reading)

    return {"id": new_reading.id, "meter_id": new_reading.meter_id, "reading_date": new_reading.reading_date, "value": new_reading.value, "consumption": consumption, "cost": cost}


@router.get("/analytics/branch/{branch_id}/monthly")
def get_monthly_consumption(
    branch_id: int, year: int, month: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from sqlalchemy import func, extract
    meters = db.query(Meter).filter(Meter.branch_id == branch_id).all()
    meter_ids = [m.id for m in meters]
    if not meter_ids:
        return {"branch_id": branch_id, "year": year, "month": month, "consumption_by_type": {}}

    results = db.query(
        Meter.resource_type_id,
        func.max(MeterReading.value) - func.min(MeterReading.value)
    ).join(Meter).filter(
        Meter.id.in_(meter_ids),
        extract('year', MeterReading.reading_date) == year,
        extract('month', MeterReading.reading_date) == month
    ).group_by(Meter.resource_type_id).all()

    return {"branch_id": branch_id, "year": year, "month": month, "consumption_by_type": {str(r[0]): r[1] for r in results}}