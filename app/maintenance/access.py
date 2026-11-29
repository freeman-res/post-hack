"""Фильтры доступа к отделениям; права конкретных ролей проверяются в service.py.

Матрица (ожидает подтверждения):
  admin            — полный доступ
  regional_manager — свой регион: чтение и создание, без изменения существующего
  branch_head      — своё отделение: полное управление (удаление = архив)
  maintenance      — назначенные ему работы и их оборудование: чтение и смена статусов
  employee         — своё отделение: чтение и ввод показаний
"""
from fastapi import HTTPException
from sqlalchemy import false
from sqlalchemy.orm import Session

from app.branches.models import Branch
from app.users.models import User, UserRole

# кто может создавать и изменять работы и оборудование
EDITORS = [UserRole.ADMIN, UserRole.REGIONAL_MANAGER, UserRole.BRANCH_HEAD, UserRole.MAINTENANCE]


def branch_filter(user: User):
    """Условие SQL: какие отделения видит пользователь."""
    if user.role == UserRole.ADMIN:
        return Branch.id.isnot(None)
    if user.role == UserRole.REGIONAL_MANAGER:
        return Branch.region_id == user.region_id if user.region_id else false()
    return Branch.id == user.branch_id if user.branch_id else false()


def get_branch_or_403(db: Session, user: User, branch_id: int, for_write: bool = False) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(404, "Отделение не найдено")
    visible = db.query(Branch.id).filter(Branch.id == branch_id, branch_filter(user)).first()
    if not visible:
        raise HTTPException(403, "Нет доступа к этому отделению")
    if for_write and branch.is_archived:
        raise HTTPException(409, "Отделение в архиве, изменения запрещены")
    return branch
