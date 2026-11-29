"""Хелпер аудита (ТЗ п. 2: audit_logs — история изменений критичных данных).

Использование:
    from app.core.audit import log_audit

    log_audit(db, user_id=current_user.id, entity_type="reading",
              entity_id=reading.id, action="create",
              details={"value": str(reading.value), "meter_id": reading.meter_id})
"""
import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.audit_models import AuditLog


def log_audit(
    db: Session,
    user_id: int,
    entity_type: str,
    entity_id: int,
    action: str,
    details: Optional[Any] = None,
) -> AuditLog:
    """Записать событие в audit_logs.

    Args:
        db: активная сессия SQLAlchemy.
        user_id: id пользователя-инициатора (FK users.id).
        entity_type: тип сущности ("user", "branch", "meter", "reading", "tariff", ...).
        entity_id: id сущности.
        action: действие ("create", "update", "delete", "archive", "import", ...).
        details: произвольные детали; dict/list сериализуются в JSON,
                 строка сохраняется как есть (колонка audit_logs.changes).

    Returns:
        Сохранённая запись AuditLog.

    Замечание: коммит выполняется внутри хелпера. При ошибке делается rollback
    и исключение пробрасывается наверх — вызывающий код сам решает, критично ли
    для бизнес-операции отсутствие записи аудита.
    """
    changes: Optional[str]
    if details is None:
        changes = None
    elif isinstance(details, str):
        changes = details
    else:
        changes = json.dumps(details, ensure_ascii=False, default=str)

    entry = AuditLog(
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        changes=changes,
    )
    db.add(entry)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(entry)
    return entry
