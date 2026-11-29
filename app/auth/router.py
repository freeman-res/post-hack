from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from app.database.session import get_db
from app.users.models import User
from app.core.security import verify_password, create_access_token
from app.core.config import settings
from app.core.deps import get_current_user
from app.users.schemas import UserResponse
router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Пользователь не активен")
    
    access_token = create_access_token(
        data={"sub": str(user.id), "role": user.role},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    # Приводим роль к строке безопасно
    role_str = current_user.role.value if hasattr(current_user.role, 'value') else str(current_user.role)
    
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": role_str.lower(),  # <-- Всегда lowercase строка
        "region_id": current_user.region_id,
        "branch_id": current_user.branch_id,
        "is_active": current_user.is_active
    }