from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import Optional

from app.database.session import get_db
from app.users.models import User, UserRole
from app.users.schemas import UserResponse, UserCreate, UserUpdate
from app.core.security import get_password_hash
from app.core.deps import get_current_user, require_role, _role_str
from app.core.audit import log_audit
from app.branches.models import Branch

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    query = db.query(User)
    role = _role_str(current_user)
    if role == "regional_manager":
        # ТЗ п. 3: пользователи только в области своего региона
        from sqlalchemy import select
        scoped_branch_ids = select(Branch.id).where(Branch.region_id == current_user.region_id)
        query = query.filter(or_(User.region_id == current_user.region_id,
                                 User.branch_id.in_(scoped_branch_ids)))
    return query.offset(skip).limit(limit).all()


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN]))
):
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")
    
    # роль храним строкой в lowercase — как в seed и _role_str (иначе require_role не совпадёт)
    role_val = getattr(user_data.role, "value", user_data.role)
    new_user = User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role=str(role_val).lower(),
        region_id=user_data.region_id,
        branch_id=user_data.branch_id,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    log_audit(db, user_id=current_user.id, entity_type="user", entity_id=new_user.id,
              action="create", details={"email": new_user.email, "role": new_user.role})
    return new_user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    role = _role_str(current_user)
    # обычный пользователь может менять только свои данные
    if role == "regional_manager":
        # РМ — только пользователи в области его региона (ТЗ п. 3)
        if user.region_id != current_user.region_id:
            user_branch = db.query(Branch).filter(Branch.id == user.branch_id).first()
            if not (user_branch and user_branch.region_id == current_user.region_id):
                raise HTTPException(status_code=403, detail="Нет доступа к этому пользователю")
    elif role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав для изменения другого пользователя")
    
    update_data = user_data.model_dump(exclude_unset=True)
    
    # Только админ может менять роль, branch_id, region_id
    protected_fields = ["role", "branch_id", "region_id"]
    for field in protected_fields:
        if field in update_data and role != "admin":
            raise HTTPException(status_code=403, detail=f"Только администратор может изменять поле '{field}'")
    
    # Если пришёл пароль — хешируем
    if "password" in update_data:
        update_data["hashed_password"] = get_password_hash(update_data.pop("password"))
    
    changes = {}
    for field, value in update_data.items():
        old = getattr(user, field)
        if old != value:
            changes["password" if field == "hashed_password" else field] = {"old": "******" if field == "hashed_password" else str(old), "new": "******" if field == "hashed_password" else str(value)}
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    if changes:
        log_audit(db, user_id=current_user.id, entity_type="user", entity_id=user.id,
                  action="update", details=changes)
    return user