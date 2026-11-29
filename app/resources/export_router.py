from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import extract
from datetime import datetime
from decimal import Decimal
from typing import Optional
import openpyxl
import csv
import io

from app.database.session import get_db
from app.branches.models import Branch
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User
from app.core.deps import get_current_user, filter_by_branch_scope, check_branch_access

router = APIRouter(prefix="/api/export", tags=["export"])


# Защита от CSV/Excel Formula Injection: значения-формулы обезвреживаются апострофом
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

def csv_safe(value):
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def _stream_xlsx(rows, sheet_name: str, filename: str) -> StreamingResponse:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    for row in rows:
        ws.append([csv_safe(cell) for cell in row])
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def _stream_csv(rows, filename: str) -> StreamingResponse:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows([[csv_safe(cell) for cell in row] for row in rows])
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/readings")
def export_readings(
    format: str = Query("xlsx", regex="^(xlsx|csv)$"),
    branch_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Экспорт подчиняется тем же правам, что и просмотр (ТЗ п. 3, 6)
    if branch_id:
        check_branch_access(current_user, branch_id, db)

    query = db.query(MeterReading, Meter).join(Meter, MeterReading.meter_id == Meter.id)
    query = filter_by_branch_scope(query, current_user, Meter)

    if branch_id:
        query = query.filter(Meter.branch_id == branch_id)
    if year:
        query = query.filter(extract("year", MeterReading.reading_date) == year)
    if month:
        query = query.filter(extract("month", MeterReading.reading_date) == month)

    rows = query.order_by(Meter.id, MeterReading.reading_date).all()

    header = ["Счётчик", "Отделение", "Ресурс", "Дата", "Показание",
              "Потребление", "Тариф", "Стоимость"]
    data = [header]
    prev_value: dict[int, Decimal] = {}
    for reading, meter in rows:
        base = prev_value.get(meter.id)
        if base is None:
            base = meter.initial_reading
        consumption = reading.value - base  # первое показание относительно начальных
        prev_value[meter.id] = reading.value

        tariff = db.query(Tariff).filter(
            Tariff.resource_type_id == meter.resource_type_id,
            Tariff.valid_from <= reading.reading_date,
            (Tariff.valid_to == None) | (Tariff.valid_to >= reading.reading_date),
        ).order_by(Tariff.valid_from.desc()).first()
        cost = consumption * tariff.price if tariff else None  # без тарифа — не подставляем 0

        data.append([
            meter.serial_number,
            meter.branch_id,
            meter.resource_type_id,
            reading.reading_date.strftime("%Y-%m-%d %H:%M"),
            float(reading.value),
            float(consumption),
            float(tariff.price) if tariff else None,
            float(cost) if cost is not None else None,
        ])

    if format == "xlsx":
        return _stream_xlsx(data, "Показания", "readings.xlsx")
    return _stream_csv(data, "readings.csv")


@router.get("/branches")
def export_branches(
    format: str = Query("xlsx", regex="^(xlsx|csv)$"),
    region_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    # Область доступа: admin — всё, РМ — регион, остальные — своё отделение
    query = db.query(Branch)
    query = filter_by_branch_scope(query, current_user, Branch)

    if region_id:
        # запрос конкретного региона вне области — 403 (РМ sees только свой регион)
        if _role_outside_region(current_user, region_id, db):
            raise HTTPException(status_code=403, detail="Нет доступа к этому региону")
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
        return _stream_xlsx(rows, "Отделения", "branches.xlsx")
    return _stream_csv(rows, "branches.csv")


def _role_outside_region(user: User, region_id: int, db: Session) -> bool:
    role = str(getattr(user.role, "value", user.role) or "").lower()
    if role == "admin":
        return False
    if role == "regional_manager":
        return region_id != user.region_id
    # branch-level роли — только регион своего отделения
    own = db.query(Branch.region_id).filter(Branch.id == user.branch_id).first()
    return not (own and own[0] == region_id)
