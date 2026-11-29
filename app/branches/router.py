from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.database.session import get_db
from app.branches.models import Branch
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access, filter_by_branch_scope
from app.core.audit import log_audit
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
    # Все поля карточки из ТЗ п. 4 доступны для редактирования.
    # region_id/branch_type_id меняет только админ (см. проверку ниже).
    index: Optional[str] = None
    name: Optional[str] = None
    region_id: Optional[int] = None
    city: Optional[str] = None
    address: Optional[str] = None
    area: Optional[float] = None
    floors: Optional[int] = None
    branch_type_id: Optional[int] = None
    work_hours: Optional[str] = None
    responsible_person: Optional[str] = None
    is_archived: Optional[bool] = None

# Поля, допустимые для сортировки (защита от SQL-инъекций через order_by)
SORTABLE_FIELDS = {"id", "index", "name", "city", "address", "area", "floors", "created_at"}

@router.get("")
def get_branches(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    region_id: Optional[int] = None,
    branch_type_id: Optional[int] = None,
    search: Optional[str] = None,
    sort_by: str = Query("id"),
    sort_order: str = Query("asc", regex="^(asc|desc)$"),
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
    
    # Область доступа по роли (admin/regional_manager/branch_head/employee/maintenance)
    query = filter_by_branch_scope(query, current_user, Branch)

    # Сортировка (ТЗ п. 4)
    sort_field = sort_by if sort_field_ok(sort_by) else "id"
    column = getattr(Branch, sort_field)
    query = query.order_by(column.desc() if sort_order == "desc" else column.asc())
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {"items": items, "total": total}


def sort_field_ok(field: str) -> bool:
    return field in SORTABLE_FIELDS and hasattr(Branch, field)

@router.post("", status_code=201)
def create_branch(
    branch_data: BranchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    # Региональный менеджер создаёт отделения только в своём регионе (ТЗ п. 3)
    role = str(getattr(current_user.role, "value", current_user.role)).lower()
    if role == "regional_manager" and branch_data.region_id != current_user.region_id:
        raise HTTPException(status_code=403, detail="Можно создавать отделения только в своём регионе")

    new_branch = Branch(**branch_data.model_dump())
    db.add(new_branch)
    db.commit()
    db.refresh(new_branch)
    log_audit(db, user_id=current_user.id, entity_type="branch", entity_id=new_branch.id,
              action="create", details={"name": new_branch.name, "region_id": new_branch.region_id})
    return new_branch

@router.patch("/{branch_id}")
def update_branch(
    branch_id: int,
    branch_data: BranchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD]))
):
    # Доступ только в своей области (region для РМ, всё для админа); запись запрещена maintenance
    branch = check_branch_access(current_user, branch_id, db, require_write=True)

    update_data = branch_data.model_dump(exclude_unset=True)

    role = str(getattr(current_user.role, "value", current_user.role)).lower()
    if role in ("regional_manager", "branch_head"):
        # перенос между регионами и смена архивности — прерогатива админа
        if "region_id" in update_data and update_data["region_id"] != branch.region_id:
            raise HTTPException(status_code=403, detail="Только администратор может переносить отделение между регионами")
        update_data.pop("region_id", None)

    changes = {}
    for field, value in update_data.items():
        old = getattr(branch, field)
        if old != value:
            changes[field] = {"old": str(old) if old is not None else None, "new": str(value) if value is not None else None}
        setattr(branch, field, value)
    
    db.commit()
    db.refresh(branch)
    if changes:
        log_audit(db, user_id=current_user.id, entity_type="branch", entity_id=branch.id,
                  action="update", details=changes)
    return branch

@router.delete("/{branch_id}")
def archive_branch(
    branch_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    # Архивирование без удаления истории (ТЗ п. 4)
    branch = check_branch_access(current_user, branch_id, db, require_write=True)
    
    branch.is_archived = True
    db.commit()
    log_audit(db, user_id=current_user.id, entity_type="branch", entity_id=branch.id,
              action="archive", details={"name": branch.name})
    return {"message": "Отделение архивировано"}
