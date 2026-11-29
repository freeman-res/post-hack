from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from typing import Optional
from datetime import datetime

from app.database.session import get_db
from app.branches.models import Region, Branch
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["core"])

class PaginatedResponse(BaseModel):
    items: list
    total: int

# GET /regions
@router.get("/regions")
def get_regions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    regions = db.query(Region).all()
    return {"items": [{"id": r.id, "name": r.name} for r in regions], "total": len(regions)}

# GET /branches/{id}
@router.get("/branches/{branch_id}")
def get_branch(branch_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if not branch:
        raise HTTPException(status_code=404, detail="Отделение не найдено")
    
    # Проверка прав доступа
    if current_user.role != "admin":
        if current_user.role == "regional_manager" and branch.region_id != current_user.region_id:
            raise HTTPException(status_code=403, detail="Нет доступа к этому региону")
        if current_user.role in ["branch_head", "employee", "maintenance"] and branch.id != current_user.branch_id:
            raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
    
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
    
    # Фильтрация по правам
    if current_user.role != "admin":
        if current_user.role == "regional_manager":
            query = query.filter(Meter.branch_id.in_(
                db.query(Branch.id).filter(Branch.region_id == current_user.region_id)
            ))
        else:
            query = query.filter(Meter.branch_id == current_user.branch_id)
    
    # Применяем фильтры
    if meter_id:
        query = query.filter(MeterReading.meter_id == meter_id)
    if branch_id:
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
    if current_user.role != "admin":
        if current_user.role == "regional_manager":
            allowed_branches = db.query(Branch.id).filter(Branch.region_id == current_user.region_id).all()
            allowed_ids = [b[0] for b in allowed_branches]
            if branch_id and branch_id not in allowed_ids:
                raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
        else:
            if branch_id and branch_id != current_user.branch_id:
                raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
            branch_id = current_user.branch_id
    
    # Получаем показания за период
    query = db.query(MeterReading).join(Meter).filter(
        extract('year', MeterReading.reading_date) == year,
        extract('month', MeterReading.reading_date) == month
    )
    
    if branch_id:
        query = query.filter(Meter.branch_id == branch_id)
    if resource_type_id:
        query = query.filter(Meter.resource_type_id == resource_type_id)
    
    readings = query.all()
    
    # Группируем по счётчикам и считаем потребление
    consumption_data = {}
    for reading in readings:
        meter = reading.meter
        key = f"{meter.id}_{meter.resource_type_id}"
        
        if key not in consumption_data:
            consumption_data[key] = {
                "meter_id": meter.id,
                "serial_number": meter.serial_number,
                "resource_type_id": meter.resource_type_id,
                "min_value": reading.value,
                "max_value": reading.value,
                "branch_id": meter.branch_id
            }
        else:
            consumption_data[key]["min_value"] = min(consumption_data[key]["min_value"], reading.value)
            consumption_data[key]["max_value"] = max(consumption_data[key]["max_value"], reading.value)
    
    # Считаем потребление и стоимость
    result = []
    for data in consumption_data.values():
        consumption = data["max_value"] - data["min_value"]
        
        # Ищем тариф
        tariff = db.query(Tariff).filter(
            Tariff.resource_type_id == data["resource_type_id"],
            Tariff.valid_from <= datetime(year, month, 1)
        ).order_by(Tariff.valid_from.desc()).first()
        
        if not tariff:
            raise HTTPException(status_code=422, detail=f"Тариф для ресурса {data['resource_type_id']} не найден")
        
        cost = consumption * tariff.price
        
        result.append({
            "meter_id": data["meter_id"],
            "serial_number": data["serial_number"],
            "branch_id": data["branch_id"],
            "resource_type_id": data["resource_type_id"],
            "consumption": consumption,
            "cost": cost,
            "tariff_price": tariff.price
        })
    
    return {"items": result, "total": len(result), "year": year, "month": month}
