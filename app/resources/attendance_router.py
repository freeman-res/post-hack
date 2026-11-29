from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from app.database.session import get_db
from app.resources.models import Attendance
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access, filter_by_branch_scope
from app.core.audit import log_audit
from pydantic import BaseModel

router = APIRouter(prefix="/api/attendance", tags=["attendance"])

class AttendanceCreate(BaseModel):
    branch_id: int
    year: int
    month: int
    visitors_count: Optional[int] = None

class AttendanceResponse(BaseModel):
    id: int
    branch_id: int
    year: int
    month: int
    visitors_count: Optional[int] = None
    class Config:
        from_attributes = True

@router.post("", response_model=AttendanceResponse, status_code=201)
def add_attendance(
    data: AttendanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
    # Посещаемость вносится только в своей области; maintenance — запрещено (ТЗ п. 3)
    check_branch_access(current_user, data.branch_id, db, require_write=True)

    # Проверка на дубликат (месяц+год+отделение)
    existing = db.query(Attendance).filter(
        Attendance.branch_id == data.branch_id,
        Attendance.year == data.year,
        Attendance.month == data.month
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Посещаемость за этот месяц уже внесена")
    
    record = Attendance(**data.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    log_audit(db, user_id=current_user.id, entity_type="attendance", entity_id=record.id,
              action="create", details={"branch_id": record.branch_id, "year": record.year,
                                        "month": record.month, "visitors_count": record.visitors_count})
    return record

@router.get("", response_model=list[AttendanceResponse])
def get_attendance(
    branch_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Attendance)
    if branch_id:
        check_branch_access(current_user, branch_id, db)  # 403 при запросе чужого отделения
        query = query.filter(Attendance.branch_id == branch_id)
    # область по роли
    query = filter_by_branch_scope(query, current_user, Attendance)
    if year:
        query = query.filter(Attendance.year == year)
    if month:
        query = query.filter(Attendance.month == month)
    return query.all()

@router.patch("/{attendance_id}", response_model=AttendanceResponse)
def update_attendance(
    attendance_id: int,
    data: AttendanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
    record = db.query(Attendance).filter(Attendance.id == attendance_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    check_branch_access(current_user, record.branch_id, db, require_write=True)
    if data.branch_id != record.branch_id:
        check_branch_access(current_user, data.branch_id, db, require_write=True)
    dup = db.query(Attendance).filter(
        Attendance.id != attendance_id,
        Attendance.branch_id == data.branch_id,
        Attendance.year == data.year,
        Attendance.month == data.month,
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail="Посещаемость за этот период уже существует")
    for field, value in data.model_dump().items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record
