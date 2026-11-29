from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
from app.database.session import get_db
from app.maintenance.models import Work, WorkStatus
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel

router = APIRouter(prefix="/api/works", tags=["works"])

class WorkCreate(BaseModel):
    branch_id: int
    title: str
    description: Optional[str] = None
    planned_date: datetime

class WorkUpdate(BaseModel):
    status: Optional[WorkStatus] = None
    completed_date: Optional[datetime] = None

class WorkResponse(BaseModel):
    id: int
    branch_id: int
    title: str
    description: Optional[str]
    status: WorkStatus
    planned_date: datetime
    completed_date: Optional[datetime]
    class Config:
        from_attributes = True

@router.post("", response_model=WorkResponse, status_code=201)
def create_work(
    data: WorkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.MAINTENANCE]))
):
    work = Work(**data.model_dump())
    db.add(work)
    db.commit()
    db.refresh(work)
    return work

@router.get("", response_model=list[WorkResponse])
def get_works(
    branch_id: Optional[int] = None,
    status: Optional[WorkStatus] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Work)
    if branch_id:
        query = query.filter(Work.branch_id == branch_id)
    if status:
        query = query.filter(Work.status == status)
    return query.all()

@router.patch("/{work_id}", response_model=WorkResponse)
def update_work(
    work_id: int,
    data: WorkUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.MAINTENANCE]))
):
    work = db.query(Work).filter(Work.id == work_id).first()
    if not work:
        raise HTTPException(status_code=404, detail="Работа не найдена")
    
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(work, field, value)
    
    db.commit()
    db.refresh(work)
    return work
