from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import extract
from datetime import datetime
from typing import Optional
import openpyxl
import csv
import io

from app.database.session import get_db
from app.branches.models import Branch
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User
from app.core.deps import get_current_user

router = APIRouter(prefix="/api/export", tags=["export"])

@router.get("/readings")
def export_readings(
    format: str = Query("xlsx", regex="^(xlsx|csv)$"),
    branch_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(MeterReading).join(Meter)
    
    
    user_role = current_user.role.value if hasattr(current_user.role, 'value') else str(current_user.role)
    
    if user_role == "admin":
        pass  # Админ видит всё
    elif user_role == "regional_manager":
        allowed_branches = db.query(Branch.id).filter(Branch.region_id == current_user.region_id).all()
        allowed_ids = [b[0] for b in allowed_branches]
        query = query.filter(Meter.branch_id.in_(allowed_ids))
        if branch_id and branch_id not in allowed_ids:
            raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
    elif user_role in ["branch_head", "employee"]:
        query = query.filter(Meter.branch_id == current_user.branch_id)
        if branch_id and branch_id != current_user.branch_id:
            raise HTTPException(status_code=403, detail="Нет доступа к этому отделению")
    elif user_role == "maintenance":
        # Пока ограничиваем своим отделением
        query = query.filter(Meter.branch_id == current_user.branch_id)
    else:
        raise HTTPException(status_code=403, detail="Неизвестная роль")
    
  

@router.get("/branches")
def export_branches(
    format: str = Query("xlsx", regex="^(xlsx|csv)$"),
    region_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Branch)
    
    if current_user.role != "admin":
        if current_user.role == "regional_manager":
            query = query.filter(Branch.region_id == current_user.region_id)
        else:
            query = query.filter(Branch.id == current_user.branch_id)
    
    if region_id:
        query = query.filter(Branch.region_id == region_id)
    
    branches = query.all()
    
    rows = [["ID", "Название", "Регион", "Город", "Адрес", "Площадь", "Тип", "Статус"]]
    for b in branches:
        rows.append([
            b.id,
            b.name,
            b.region_id,
            b.city,
            b.address,
            b.area,
            b.branch_type_id,
            "Архив" if b.is_archived else "Активно"
        ])
    
    if format == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Отделения"
        for row in rows:
            ws.append(row)
        
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=branches.xlsx"}
        )
    else:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerows(rows)
        
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode('utf-8-sig')),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=branches.csv"}
        )
