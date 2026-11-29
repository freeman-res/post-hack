from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Query, Session

from app.database.session import get_db
from app.users.models import User, UserRole
from app.core.config import settings

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def _role_str(user: User) -> str:
    """Нормализованная строковая роль пользователя (в БД роль хранится строкой)."""
    role = getattr(user, "role", None)
    return str(getattr(role, "value", role) or "").lower()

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
    # Деактивированный пользователь не должен работать с API,
    # даже если его JWT ещё не истёк (ТЗ п. 3: проверка полномочий на сервере)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")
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
            
            if user_role_str == allowed_str:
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

# ---------------------------------------------------------------------------
# Хелперы области доступа (ТЗ п. 3: проверять полномочия и область доступа
# (отделение/регион) на сервере). Матрица:
#   admin            — полный доступ
#   regional_manager — только отделения и пользователи своего region_id
#   branch_head,
#   employee         — только своё branch_id
#   maintenance      — ТОЛЬКО чтение отделений/счётчиков/показаний в своём
#                      branch_id (или всем region_id, если branch_id не задан);
#                      создание/изменение карточек, пользователей, показаний,
#                      тарифов и посещаемости запрещено
# ---------------------------------------------------------------------------

READONLY_ROLES = {"maintenance"}


def _scoped_branch_ids_subquery(user: User):
    """SQL-подзапрос id отделений, доступных региональному менеджеру."""
    from app.branches.models import Branch
    from sqlalchemy import select
    return select(Branch.id).where(Branch.region_id == user.region_id)


def check_branch_access(user: User, branch_id: int, db: Session,
                        require_write: bool = False):
    """Проверяет доступ пользователя к отделению; при успехе возвращает Branch.

    require_write=True — запрещает запись ролям только на чтение (maintenance).
    HTTPException 404, если отделение не существует, 403 — если доступа нет.
    """
    from app.branches.models import Branch

    branch = db.query(Branch).filter(Branch.id == branch_id).first()
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Отделение не найдено")

    role = _role_str(user)

    if role == "admin":
        return branch

    if role == "regional_manager":
        if branch.region_id != user.region_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Нет доступа к этому отделению (вне вашего региона)")
        return branch

    if role in ("branch_head", "employee"):
        if user.branch_id is None or branch.id != user.branch_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Нет доступа к этому отделению")
        return branch

    if role in READONLY_ROLES:
        if require_write:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Роль эксплуатации имеет только доступ на чтение")
        # чтение: своё отделение, а при отсутствии branch_id — всё отделение региона
        if user.branch_id is not None:
            allowed = branch.id == user.branch_id
        else:
            allowed = branch.region_id == user.region_id
        if not allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail="Нет доступа к этому отделению")
        return branch

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Неизвестная роль: '{user.role}'")


def check_write_permission(user: User):
    """Блокирует запись для ролей только на чтение (ТЗ п. 3, maintenance)."""
    if _role_str(user) in READONLY_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Роль эксплуатации имеет только доступ на чтение")


def filter_by_branch_scope(query: Query, user: User, branch_model=None):
    """Ограничивает query строками, доступными в области пользователя.

    branch_model — модель с колонкой branch_id (например, Meter, Attendance).
    По умолчанию (None) ожидается запрос по Branch.
    """
    from app.branches.models import Branch

    if branch_model is None:
        branch_model = Branch

    role = _role_str(user)

    if role == "admin":
        return query

    if role == "regional_manager":
        if branch_model is Branch:
            return query.filter(Branch.region_id == user.region_id)
        return query.filter(branch_model.branch_id.in_(_scoped_branch_ids_subquery(user)))

    if role in ("branch_head", "employee"):
        if branch_model is Branch:
            return query.filter(Branch.id == user.branch_id)
        return query.filter(branch_model.branch_id == user.branch_id)

    if role in READONLY_ROLES:
        # только чтение; область: своё отделение, иначе — весь регион
        if user.branch_id is not None:
            if branch_model is Branch:
                return query.filter(Branch.id == user.branch_id)
            return query.filter(branch_model.branch_id == user.branch_id)
        if user.region_id is not None:
            if branch_model is Branch:
                return query.filter(Branch.region_id == user.region_id)
            return query.filter(branch_model.branch_id.in_(_scoped_branch_ids_subquery(user)))
        from sqlalchemy import false
        return query.filter(false())

    from sqlalchemy import false
    return query.filter(false())
