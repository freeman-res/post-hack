from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from typing import Optional
from datetime import datetime
from decimal import Decimal

from app.database.session import get_db
from app.branches.models import Region, Branch
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user, check_branch_access, filter_by_branch_scope, _role_str
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["core"])

class PaginatedResponse(BaseModel):
    items: list
    total: int

# GET /regions
@router.get("/regions")
def get_regions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    query = db.query(Region)
    role = _role_str(current_user)
    if role != "admin":
        if role == "regional_manager":
            query = query.filter(Region.id == current_user.region_id)
        else:
            # branch-level роли видят только регион своего отделения
            query = query.filter(Region.id.in_(
                db.query(Branch.region_id).filter(Branch.id == current_user.branch_id)
            ))
    regions = query.all()
    return {"items": [{"id": r.id, "name": r.name} for r in regions], "total": len(regions)}

# GET /branches/{id}
@router.get("/branches/{branch_id}")
def get_branch(branch_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Единая серверная проверка области доступа (ТЗ п. 3)
    branch = check_branch_access(current_user, branch_id, db)
    return branch

# GET /readings с фильтрами и пагинацией
@router.get("/readings")
def get_readings(
    meter_id: Optional[int] = None,
    branch_id: Optional[int] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(MeterReading).join(Meter)
    
    # Фильтрация по области доступа (admin/регион/отделение; maintenance — чтение)
    query = filter_by_branch_scope(query, current_user, Meter)
    
    # Применяем фильтры
    if meter_id:
        m_obj = db.query(Meter).filter(Meter.id == meter_id).first()
        if not m_obj:
            raise HTTPException(status_code=404, detail="Счётчик не найден")
        check_branch_access(current_user, m_obj.branch_id, db)
        query = query.filter(MeterReading.meter_id == meter_id)
    if branch_id:
        check_branch_access(current_user, branch_id, db)
        query = query.filter(Meter.branch_id == branch_id)
    if date_from:
        query = query.filter(MeterReading.reading_date >= date_from)
    if date_to:
        query = query.filter(MeterReading.reading_date <= date_to)
    
    total = query.count()
    items = query.order_by(MeterReading.reading_date.desc()).offset(offset).limit(limit).all()
    
    return {"items": items, "total": total}

# GET /consumption - расчёт потребления и стоимости
@router.get("/consumption")
def get_consumption(
    branch_id: Optional[int] = None,
    resource_type_id: Optional[int] = None,
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Проверка прав
    role = _role_str(current_user)
    scoped_branch_ids = None
    if role != "admin":
        if role == "regional_manager":
            allowed_ids = [b[0] for b in db.query(Branch.id).filter(
                Branch.region_id == current_user.region_id).all()]
            if branch_id:
                if branch_id not in allowed_ids:
                    raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
            else:
                # без явного branch_id — агрегируем только по отделениям региона
                scoped_branch_ids = allowed_ids
        else:
            if branch_id and branch_id != current_user.branch_id:
                raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
            branch_id = current_user.branch_id
    
    # Расчёт потребления и стоимости за месяц (ТЗ п. 5):
    # - база периода: последнее показание прошлого месяца, иначе initial_reading,
    #   иначе первое показание месяца (база, а НЕ расход);
    # - смена тарифа внутри месяца: расчёт по сегментам между показаниями,
    #   при отсутствии промежуточного показания на границе тарифа — is_estimated=True;
    # - отсутствие тарифа: cost=None, tariff_missing=True (не 0.0 и не 422).
    month_start = datetime(year, month, 1)
    month_end = datetime(year, month + 1, 1) if month < 12 else datetime(year + 1, 1, 1)

    meter_query = db.query(Meter)
    if branch_id:
        meter_query = meter_query.filter(Meter.branch_id == branch_id)
    if scoped_branch_ids is not None:
        meter_query = meter_query.filter(Meter.branch_id.in_(scoped_branch_ids))
    if resource_type_id:
        meter_query = meter_query.filter(Meter.resource_type_id == resource_type_id)
    meters = meter_query.all()

    all_tariffs = db.query(Tariff).order_by(Tariff.valid_from.desc()).all()

    def tariff_at(ts, res_type_id: int):
        for t in all_tariffs:
            if t.resource_type_id == res_type_id and t.valid_from <= ts and (t.valid_to is None or ts <= t.valid_to):
                return t
        return None

    result = []
    for meter in meters:
        readings = db.query(MeterReading).filter(
            MeterReading.meter_id == meter.id,
            MeterReading.reading_date >= month_start,
            MeterReading.reading_date < month_end,
        ).order_by(MeterReading.reading_date).all()
        if not readings:
            continue  # нет данных — не путать с нулевым потреблением (ТЗ п. 5)

        prev = db.query(MeterReading).filter(
            MeterReading.meter_id == meter.id,
            MeterReading.reading_date < month_start,
        ).order_by(MeterReading.reading_date.desc()).first()

        seg_start = None  # (timestamp, значение) начала текущего сегмента
        if prev is not None:
            seg_start = (prev.reading_date, Decimal(str(prev.value)))
        elif meter.initial_reading is not None and Decimal(str(meter.initial_reading)) > 0:
            seg_start = (month_start, Decimal(str(meter.initial_reading)))

        if seg_start is None and len(readings) == 1:
            # первое показание без истории и без начального — база, расхода нет
            consumption = None
            cost = None
            tariff_missing = False
            is_estimated = False
        else:
            if seg_start is None:
                seg_start = (readings[0].reading_date, Decimal(str(readings[0].value)))
            consumption = Decimal("0")
            cost = None
            tariff_missing = False
            is_estimated = False
            start_ts, start_val = seg_start
            for r in readings:
                v = Decimal(str(r.value))
                if v < start_val:
                    # сброс счётчика — сегмент не учитываем, стартуем от нового значения
                    start_ts, start_val = r.reading_date, v
                    continue
                delta = v - start_val
                consumption += delta
                t = tariff_at(r.reading_date, meter.resource_type_id)
                if t is None:
                    tariff_missing = True  # сегмент без тарифа: не подставляем 0
                else:
                    if t.valid_from > start_ts and len(readings) < 2:
                        is_estimated = True  # тариф сменился внутри периода без промежуточных показаний
                    cost = (cost or Decimal("0")) + delta * Decimal(str(t.price))
                start_ts, start_val = r.reading_date, v

        result.append({
            "meter_id": meter.id,
            "serial_number": meter.serial_number,
            "branch_id": meter.branch_id,
            "resource_type_id": meter.resource_type_id,
            "consumption": float(consumption) if consumption is not None else None,
            "cost": float(cost) if cost is not None else None,
            "tariff_missing": tariff_missing,
            "is_estimated": is_estimated,
        })

    return {"items": result, "total": len(result), "year": year, "month": month}
