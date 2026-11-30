import math
import re
import unicodedata
from datetime import date
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.branches.models import BranchType
from app.dictionaries import schemas
from app.dictionaries.models import (CustomField, CustomValue, EquipmentType, FieldType,
                                     Periodicity, WorkType)
from app.maintenance.access import get_branch_or_403
from app.maintenance.service import commit
from app.resources.models import Meter, ResourceType, Tariff
from app.users.models import User, UserRole

MODELS = {
    schemas.Kind.BRANCH_TYPES: BranchType,
    schemas.Kind.RESOURCE_TYPES: ResourceType,
    schemas.Kind.EQUIPMENT_TYPES: EquipmentType,
    schemas.Kind.WORK_TYPES: WorkType,
}
EXTRA = {
    schemas.Kind.BRANCH_TYPES: set(),
    schemas.Kind.RESOURCE_TYPES: {"unit"},
    schemas.Kind.EQUIPMENT_TYPES: {"description"},
    schemas.Kind.WORK_TYPES: {"description", "default_periodicity"},
}
DUPLICATE = "Элемент с таким названием уже существует"

_TRANSLIT = str.maketrans({
    "а":"a", "б":"b", "в":"v", "г":"g", "д":"d", "е":"e", "ё":"e",
    "ж":"zh", "з":"z", "и":"i", "й":"y", "к":"k", "л":"l", "м":"m",
    "н":"n", "о":"o", "п":"p", "р":"r", "с":"s", "т":"t", "у":"u",
    "ф":"f", "х":"kh", "ц":"ts", "ч":"ch", "ш":"sh", "щ":"shch",
    "ъ":"", "ы":"y", "ь":"", "э":"e", "ю":"yu", "я":"ya",
})

def _stable_work_code(name: str) -> str:
    raw = unicodedata.normalize("NFKD", name.casefold()).translate(_TRANSLIT)
    code = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")
    return (code or "work")[:80]

def _unique_work_code(db: Session, name: str) -> str:
    base = _stable_work_code(name)
    code, suffix = base, 2
    while db.query(WorkType.id).filter(WorkType.code == code).first():
        code = f"{base[:72]}_{suffix}"
        suffix += 1
    return code


def _check_extra(kind: schemas.Kind, values: dict):
    wrong = set(values) - EXTRA[kind] - {"name", "is_archived"}
    if wrong:
        raise HTTPException(422, f"Для {kind.value} не поддерживаются поля: {', '.join(sorted(wrong))}")


def _check_name(db: Session, model, name: str, item_id=None):
    # сравнение в Python: lower() в SQLite не понимает кириллицу
    for other_id, other in db.query(model.id, model.name):
        if other_id != item_id and other.casefold() == name.casefold():
            raise HTTPException(409, DUPLICATE)


def list_items(db: Session, kind: schemas.Kind, include_archived: bool):
    model = MODELS[kind]
    query = db.query(model)
    if not include_archived:
        query = query.filter(model.is_archived.is_(False))
    return query.order_by(model.id).all()


def create_item(db: Session, kind: schemas.Kind, data: schemas.ItemCreate):
    values = data.model_dump(exclude_none=True)
    _check_extra(kind, values)
    if kind == schemas.Kind.RESOURCE_TYPES and "unit" not in values:
        raise HTTPException(422, "Для ресурса нужна единица измерения (unit)")
    if kind == schemas.Kind.WORK_TYPES:
        values.setdefault("default_periodicity", Periodicity.ONCE)
        values["code"] = _unique_work_code(db, data.name)
    model = MODELS[kind]
    _check_name(db, model, data.name)
    item = model(**values)
    db.add(item)
    commit(db, DUPLICATE)
    return item


def update_item(db: Session, kind: schemas.Kind, item_id: int, data: schemas.ItemUpdate):
    item = db.get(MODELS[kind], item_id)
    if item is None:
        raise HTTPException(404, "Элемент справочника не найден")
    values = data.model_dump(exclude_unset=True)
    _check_extra(kind, values)
    if "code" in values:
        raise HTTPException(422, "Код вида работы создаётся автоматически и не изменяется")
    if "name" in values:
        _check_name(db, MODELS[kind], values["name"], item_id)
    if "unit" in values and values["unit"] != item.unit:
        used = (db.query(Meter.id).filter(Meter.resource_type_id == item_id).first()
                or db.query(Tariff.id).filter(Tariff.resource_type_id == item_id).first())
        if used:
            raise HTTPException(409, "Ресурс уже используется: смена единицы исказит данные")
    for key, value in values.items():
        setattr(item, key, value)
    commit(db, DUPLICATE)
    return item


# ---------- пользовательские поля ----------
def _check_branch_type(db: Session, branch_type_id):
    if branch_type_id is None:
        return
    item = db.get(BranchType, branch_type_id)
    if item is None or item.is_archived:
        raise HTTPException(422, "Тип объекта не найден или в архиве")


def create_field(db: Session, data: schemas.FieldCreate) -> CustomField:
    _check_branch_type(db, data.branch_type_id)
    field = CustomField(**data.model_dump())
    db.add(field)
    commit(db, "Поле с таким ключом уже существует")
    return field


def update_field(db: Session, field_id: int, data: schemas.FieldUpdate) -> CustomField:
    field = db.get(CustomField, field_id)
    if field is None:
        raise HTTPException(404, "Поле не найдено")
    values = data.model_dump(exclude_unset=True)
    if "field_type" in values and values["field_type"] != field.field_type:
        if db.query(CustomValue.id).filter(CustomValue.field_id == field_id).first():
            raise HTTPException(409, "У поля уже есть значения: тип менять нельзя, создайте новое поле")
    # Do not clear the field's branch_type scope when the client omits it in PATCH.
    # Only validate when the caller explicitly changes (or clears) the scope.
    if "branch_type_id" in values and values["branch_type_id"] != field.branch_type_id:
        _check_branch_type(db, values["branch_type_id"])
    for key, value in values.items():
        setattr(field, key, value)
    db.commit()
    return field


def validate_value(field_type: FieldType, value: Any) -> Any:
    """Возвращает значение для сохранения или бросает ValueError."""
    if field_type == FieldType.TEXT:
        if isinstance(value, str) and 0 < len(value.strip()) <= 1000:
            return value.strip()
        raise ValueError("нужен непустой текст до 1000 символов")
    if field_type == FieldType.NUMBER:
        # bool в Python — подкласс int, поэтому проверяется отдельно
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            return value
        raise ValueError("нужно число")
    if field_type == FieldType.DATE:
        if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            try:
                return date.fromisoformat(value).isoformat()
            except ValueError:
                pass
        raise ValueError("нужна существующая дата в формате ГГГГ-ММ-ДД")
    if isinstance(value, bool):
        return value
    raise ValueError("нужно true или false")


def _applicable_fields(db: Session, branch) -> list[CustomField]:
    condition = CustomField.branch_type_id.is_(None)
    if branch.branch_type_id is not None:
        condition = condition | (CustomField.branch_type_id == branch.branch_type_id)
    return (db.query(CustomField)
            .filter(condition, CustomField.is_active.is_(True), CustomField.is_archived.is_(False))
            .order_by(CustomField.id).all())


def _stored(db: Session, branch_id: int) -> dict[int, CustomValue]:
    rows = db.query(CustomValue).filter(CustomValue.branch_id == branch_id)
    return {row.field_id: row for row in rows}


def get_values(db: Session, user: User, branch_id: int):
    branch = get_branch_or_403(db, user, branch_id)
    stored = _stored(db, branch_id)
    return [{"field_id": f.id, "key": f.key, "name": f.name, "field_type": f.field_type,
             "is_required": f.is_required,
             "value": stored[f.id].value if f.id in stored else None}
            for f in _applicable_fields(db, branch)]


def save_values(db: Session, user: User, branch_id: int, data: schemas.ValuesUpdate):
    branch = get_branch_or_403(db, user, branch_id, for_write=True)
    fields = {f.key: f for f in _applicable_fields(db, branch)}
    stored = _stored(db, branch_id)
    errors, clean = {}, {}
    for key, value in data.values.items():
        if key not in fields:
            errors[key] = "поле не найдено, неактивно или не относится к этому типу отделения"
        elif value is None:
            clean[key] = None
        else:
            try:
                clean[key] = validate_value(fields[key].field_type, value)
            except ValueError as exc:
                errors[key] = str(exc)
    for key, field in fields.items():
        final = clean[key] if key in clean else (stored[field.id].value if field.id in stored else None)
        if field.is_required and final is None and key not in errors:
            errors[key] = "обязательное поле"
    if errors:
        raise HTTPException(422, {"fields": errors})  # ничего не сохраняем частично
    if user.role == UserRole.REGIONAL_MANAGER:  # только создание: заполненное не менять
        filled = [k for k, v in clean.items() if fields[k].id in stored and stored[fields[k].id].value != v]
        if filled:
            raise HTTPException(403, f"Нельзя изменять заполненные поля: {', '.join(filled)}")

    for key, value in clean.items():
        row = stored.get(fields[key].id)
        if value is None:
            if row:
                db.delete(row)
        elif row:
            row.value, row.updated_by_id = value, user.id
        else:
            db.add(CustomValue(field_id=fields[key].id, branch_id=branch_id, value=value,
                               updated_by_id=user.id))
    commit(db, "Значения изменили одновременно, повторите сохранение")
    return get_values(db, user, branch_id)
