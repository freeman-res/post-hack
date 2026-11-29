from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database.session import get_db
from app.users.models import User, UserRole
from app.users.schemas import UserResponse, UserCreate, UserUpdate
from app.core.security import get_password_hash
from app.core.deps import get_current_user, require_role

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
def get_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER]))
):
    return db.query(User).offset(skip).limit(limit).all()


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    user_data: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN]))
):
    existing = db.query(User).filter(User.email == user_data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")
    
    new_user = User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role=user_data.role,
        region_id=user_data.region_id,
        branch_id=user_data.branch_id,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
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
    
    # обычный пользователь может менять только свои данные
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав для изменения другого пользователя")
    
    update_data = user_data.model_dump(exclude_unset=True)
    
    #Только админ может менять роль, branch_id, region_id
    protected_fields = ["role", "branch_id", "region_id"]
    for field in protected_fields:
        if field in update_data and current_user.role != "admin":
            raise HTTPException(status_code=403, detail=f"Только администратор может изменять поле '{field}'")
    
    # Если пришёл пароль — хешируем
    if "password" in update_data:
        update_data["hashed_password"] = get_password_hash(update_data.pop("password"))
    
    for field, value in update_data.items():
        setattr(user, field, value)
    
    db.commit()
    db.refresh(user)
    return user