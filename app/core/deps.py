from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.users.models import User, UserRole
from app.core.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Не удалось проверить учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_exception
    return user

def require_role(allowed_roles: list):
    def role_checker(current_user: User = Depends(get_current_user)):
        if hasattr(current_user.role, 'value'):
            user_role_str = str(current_user.role.value).lower()
        else:
            user_role_str = str(current_user.role).lower()
        
        is_allowed = False
        for role in allowed_roles:
            if hasattr(role, 'value'):
                allowed_str = str(role.value).lower()
            else:
                allowed_str = str(role).lower()
            
            if user_role_str == allowed_str or user_role_str in allowed_str:
                is_allowed = True
                break
        
        if not is_allowed:
            allowed_names = [str(r.value) if hasattr(r, 'value') else str(r) for r in allowed_roles]
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Недостаточно прав. Требуется: {allowed_names}, текущая роль в БД: '{current_user.role}' (тип: {type(current_user.role).__name__})"
            )
        return current_user
    return role_checker