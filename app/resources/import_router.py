from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Optional
import openpyxl
import csv
import io

from app.database.session import get_db
from app.resources.models import Meter, MeterReading, Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access
from pydantic import BaseModel

router = APIRouter(prefix="/api/import", tags=["import"])

class ImportReport(BaseModel):
    total_rows: int
    success_count: int
    error_count: int
    errors: list[dict]

def _parse_reading_row(row, row_index):
    """Парсит строку из файла. Ожидается: serial_number, reading_date, value"""
    try:
        serial = str(row[0]).strip() if row[0] else None
        if not serial:
            return None, f"Строка {row_index}: пустой номер счётчика"
        
        # Парсим дату (поддерживаем несколько форматов)
        date_val = row[1]
        if isinstance(date_val, datetime):
            reading_date = date_val
        elif isinstance(date_val, str):
            for fmt in ["%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y", "%d/%m/%Y"]:
                try:
                    reading_date = datetime.strptime(date_val.strip(), fmt)
                    break
                except ValueError:
                    continue
            else:
                return None, f"Строка {row_index}: неверный формат даты '{date_val}'"
        else:
            return None, f"Строка {row_index}: некорректная дата"
        
        # Парсим значение. ВАЖНО: Decimal сохраняет дробную часть;
        # прежний int(float(...)) терял ".75" и округлял показания вниз.
        try:
            value = Decimal(str(row[2]).strip())
        except (ValueError, TypeError, InvalidOperation):
            return None, f"Строка {row_index}: значение должно быть числом"
        
        if value < 0:
            return None, f"Строка {row_index}: отрицательное значение"
        
        return {"serial_number": serial, "reading_date": reading_date, "value": value}, None
    except Exception as e:
        return None, f"Строка {row_index}: ошибка обработки - {str(e)}"

@router.post("/readings", response_model=ImportReport)
async def import_readings(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.EMPLOYEE]))
):
    """
    Импорт показаний из XLSX или CSV.
    Формат файла: serial_number | reading_date | value
    Первая строка считается заголовком и пропускается.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Файл не указан")
    
    ext = file.filename.lower().split('.')[-1]
    if ext not in ['xlsx', 'csv']:
        raise HTTPException(status_code=400, detail="Поддерживаются только файлы .xlsx и .csv")
    
    MAX_IMPORT_SIZE = 5 * 1024 * 1024  # 5 MB
    chunks = []
    total_bytes = 0
    while True:
        chunk = await file.read(64 * 1024)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_IMPORT_SIZE:
            raise HTTPException(status_code=413, detail="Файл слишком большой. Максимальный размер: 5 MB")
        chunks.append(chunk)
    content = b"".join(chunks)
    rows = []
    
    try:
        if ext == 'xlsx':
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(min_row=2, values_only=True))  # Пропускаем заголовок
            wb.close()
        else:  # csv
            text = content.decode('utf-8-sig')
            reader = csv.reader(io.StringIO(text))
            all_rows = list(reader)
            rows = all_rows[1:] if len(all_rows) > 1 else []  # Пропускаем заголовок
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка чтения файла: {str(e)}")
    
    report = {"total_rows": len(rows), "success_count": 0, "error_count": 0, "errors": []}
    seen_pairs = set()  # дубликаты ВНУТРИ файла: (meter_id, reading_date)
    
    for idx, row in enumerate(rows, start=2):
        if not row or all(cell is None or str(cell).strip() == '' for cell in row):
            continue  # Пропускаем пустые строки
        
        parsed, error = _parse_reading_row(row, idx)
        if error:
            report["error_count"] += 1
            report["errors"].append({"row": idx, "error": error})
            continue
        
        # Ищем счётчик по серийному номеру
        meter = db.query(Meter).filter(Meter.serial_number == parsed["serial_number"]).first()
        if not meter:
            report["error_count"] += 1
            report["errors"].append({"row": idx, "error": f"Счётчик '{parsed['serial_number']}' не найден"})
            continue

        # Импорт показаний — только в своей области (ТЗ п. 3); maintenance — запрещено
        try:
            check_branch_access(current_user, meter.branch_id, db, require_write=True)
        except HTTPException as e:
            if e.status_code == 403:
                report["error_count"] += 1
                report["errors"].append({"row": idx, "error": f"Нет доступа к отделению счётчика '{parsed['serial_number']}'"})
                continue
            raise
        
        # Дубликаты (тот же счётчик + дата): сначала внутри файла (set),
        # затем в БД. В обоих случаях error_count увеличивается.
        pair = (meter.id, parsed["reading_date"])
        if pair in seen_pairs:
            report["error_count"] += 1
            report["errors"].append({"row": idx, "error": f"Дубликат внутри файла: {parsed['serial_number']} на {parsed['reading_date'].date()}", "skipped": True})
            continue
        existing = db.query(MeterReading).filter(
            MeterReading.meter_id == meter.id,
            MeterReading.reading_date == parsed["reading_date"]
        ).first()
        if existing:
            report["error_count"] += 1
            report["errors"].append({"row": idx, "error": f"Дубликат: показание на {parsed['reading_date'].date()} уже есть", "skipped": True})
            continue
        seen_pairs.add(pair)
        
        # Проверяем, что новое показание не меньше предыдущего
        last_reading = db.query(MeterReading).filter(
            MeterReading.meter_id == meter.id
        ).order_by(MeterReading.reading_date.desc()).first()
        last_value = last_reading.value if last_reading else meter.initial_reading
        
        if parsed["value"] < Decimal(str(last_value)):
            report["error_count"] += 1
            report["errors"].append({
                "row": idx, 
                "error": f"Показание {parsed['value']} меньше предыдущего {last_value}"
            })
            continue
        
        # Всё ок — добавляем
        new_reading = MeterReading(
            meter_id=meter.id,
            reading_date=parsed["reading_date"],
            value=parsed["value"],
            created_by=current_user.id,   # автор импорта
            source="import",              # источник: импорт файла
        )
        db.add(new_reading)
        report["success_count"] += 1
    
    db.commit()
    return report
