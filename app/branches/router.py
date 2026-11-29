from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database.session import get_db
from app.branches.models import Branch
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/branches", tags=["branches"])

class BranchCreate(BaseModel):
    index: str
    name: str
    region_id: int
    city: str
    address: str
    area: Optional[float] = None
    floors: Optional[int] = None
    branch_type_id: Optional[int] = None
    work_hours: Optional[str] = None
    responsible_person: Optional[str] = None

class BranchUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    area: Optional[float] = None
    work_hours: Optional[str] = None
    responsible_person: Optional[str] = None

@router.get("")
def get_branches(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    region_id: Optional[int] = None,
    branch_type_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Branch).filter(Branch.is_archived == False)
    
    if region_id:
        query = query.filter(Branch.region_id == region_id)
    if branch_type_id:
        query = query.filter(Branch.branch_type_id == branch_type_id)
    if search:
        query = query.filter(or_(
            Branch.index.ilike(f"%{search}%"),
            Branch.name.ilike(f"%{search}%"),
            Branch.address.ilike(f"%{search}%")
        ))
    
    if current_user.role == UserRole.REGIONAL_MANAGER:
        query = query.filter(Branch.region_id == current_user.region_id)
    elif current_user.role in [UserRole.BRANCH_HEAD, UserRole.EMPLOYEE, UserRole.MAINTENANCE]:
        query = query.filter(Branch.id == current_user.branch_id)

    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {"items": items, "total": total}

@router.post("", status_code=201)
def create_branch(
    branch_data: BranchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    new_branch = Branch(**branch_data.model_dump())
    db.add(new_branch)
    db.commit()
    db.refresh(new_branch)
    return new_branch

@router.patch("/{branch_id}")
def update_branch(
    branch_id: int,
    branch_data: BranchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if not branch:
        raise HTTPException(status_code=404, detail="Отделение не найдено")
    
    for field, value in branch_data.model_dump(exclude_unset=True).items():
        setattr(branch, field, value)
    
    db.commit()
    db.refresh(branch)
    return branch

@router.delete("/{branch_id}")
def archive_branch(
    branch_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if not branch:
        raise HTTPException(status_code=404, detail="Отделение не найдено")
    
    branch.is_archived = True
    db.commit()
    return {"message": "Отделение архивировано"}
