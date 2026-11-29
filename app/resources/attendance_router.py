from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from app.database.session import get_db
from app.resources.models import Attendance
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel

router = APIRouter(prefix="/api/attendance", tags=["attendance"])

class AttendanceCreate(BaseModel):
    branch_id: int
    year: int
    month: int
    visitors_count: int

class AttendanceResponse(BaseModel):
    id: int
    branch_id: int
    year: int
    month: int
    visitors_count: int
    class Config:
        from_attributes = True

@router.post("", response_model=AttendanceResponse, status_code=201)
def add_attendance(
    data: AttendanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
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
        query = query.filter(Attendance.branch_id == branch_id)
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
    for field, value in data.model_dump().items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record
