import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.branches.models import Branch
from app.dictionaries.models import EquipmentType, Periodicity, WorkType
from app.maintenance import schemas
from app.maintenance.access import branch_filter, get_branch_or_403
from app.maintenance.models import (OPEN_STATUSES, Contractor, Equipment, MaintenanceHistory,
                                    MaintenanceTask, TaskStatus)
from app.resources.models import Meter
from app.users.models import User, UserRole

MOSCOW = timezone(timedelta(hours=3))

# из какого статуса в какой можно перейти; done и cancelled — конечные
TRANSITIONS = {
    TaskStatus.PLANNED: {TaskStatus.IN_PROGRESS, TaskStatus.DONE, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {TaskStatus.PLANNED, TaskStatus.DONE, TaskStatus.CANCELLED},
    TaskStatus.DONE: set(),
    TaskStatus.CANCELLED: set(),
}


def today() -> date:
    return datetime.now(MOSCOW).date()


def is_overdue(planned_date: date, status: TaskStatus, on: Optional[date] = None) -> bool:
    return status in OPEN_STATUSES and planned_date < (on or today())


def next_date(current: date, periodicity: Periodicity) -> Optional[date]:
    if periodicity == Periodicity.DAILY:
        return current + timedelta(days=1)
    if periodicity == Periodicity.WEEKLY:
        return current + timedelta(weeks=1)
    if periodicity == Periodicity.MONTHLY:
        year, month = current.year + current.month // 12, current.month % 12 + 1
        return date(year, month, min(current.day, calendar.monthrange(year, month)[1]))
    return None


def commit(db: Session, message: str):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, message)


# ---------- проверки связей ----------
def _active_ref(db: Session, model, item_id: int, label: str):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(422, f"{label}: не найдено (id={item_id})")
    if item.is_archived:
        raise HTTPException(422, f"{label}: элемент в архиве")
    return item


def _check_task_refs(db: Session, branch_id: int, data: dict):
    """Проверяет только те ссылки, которые передали в запросе."""
    if data.get("work_type_id") is not None:
        _active_ref(db, WorkType, data["work_type_id"], "Вид работы")
    if data.get("contractor_id") is not None:
        _active_ref(db, Contractor, data["contractor_id"], "Подрядчик")
    if data.get("equipment_id") is not None:
        equipment = _active_ref(db, Equipment, data["equipment_id"], "Оборудование")
        if equipment.branch_id != branch_id:
            raise HTTPException(422, "Оборудование принадлежит другому отделению")
    if data.get("meter_id") is not None:
        meter = db.get(Meter, data["meter_id"])
        if meter is None or meter.branch_id != branch_id:
            raise HTTPException(422, "Счётчик не найден в этом отделении")
    if data.get("responsible_user_id") is not None:
        user = db.get(User, data["responsible_user_id"])
        if user is None or not user.is_active:
            raise HTTPException(422, "Ответственный не найден или не активен")
        if user.branch_id is not None and user.branch_id != branch_id:
            raise HTTPException(422, "Ответственный закреплён за другим отделением")
        # Пользователь без branch_id (например, regional_manager) допустим только
        # если его регион совпадает с регионом объекта. Иначе можно назначить
        # сотрудника из чужого региона на задачу, к которой он не имеет доступа.
        if user.branch_id is None and user.region_id is not None:
            branch = db.get(Branch, branch_id)
            if branch is None or branch.region_id != user.region_id:
                raise HTTPException(422, "Ответственный относится к другому региону")


# ---------- подрядчики ----------
def create_contractor(db: Session, data: schemas.ContractorCreate) -> Contractor:
    item = Contractor(**data.model_dump())
    db.add(item)
    db.commit()
    return item


def update_contractor(db: Session, item_id: int, data: schemas.ContractorUpdate) -> Contractor:
    item = db.get(Contractor, item_id)
    if item is None:
        raise HTTPException(404, "Подрядчик не найден")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(item, key, value)
    db.commit()
    return item


# ---------- оборудование ----------
def equipment_out(item: Equipment) -> dict:
    data = {c.name: getattr(item, c.name) for c in Equipment.__table__.columns}
    data["equipment_type_name"] = item.equipment_type.name
    return data


def list_equipment(db: Session, user: User, *, branch_id, equipment_type_id, status,
                   is_archived, skip, limit):
    query = (db.query(Equipment).join(Branch, Branch.id == Equipment.branch_id)
             .filter(branch_filter(user), Equipment.is_archived == is_archived))
    if user.role == UserRole.MAINTENANCE:
        assigned_equipment = (db.query(MaintenanceTask.equipment_id)
            .filter(MaintenanceTask.responsible_user_id == user.id,
                    MaintenanceTask.equipment_id.isnot(None)).subquery())
        query = query.filter(Equipment.id.in_(assigned_equipment))
    if branch_id is not None:
        query = query.filter(Equipment.branch_id == branch_id)
    if equipment_type_id is not None:
        query = query.filter(Equipment.equipment_type_id == equipment_type_id)
    if status is not None:
        query = query.filter(Equipment.status == status)
    total = query.count()
    rows = (query.options(joinedload(Equipment.equipment_type))
            .order_by(Equipment.id).offset(skip).limit(limit).all())
    return {"items": [equipment_out(r) for r in rows], "total": total}


def get_equipment(db: Session, user: User, equipment_id: int, for_write=False) -> Equipment:
    item = db.get(Equipment, equipment_id)
    if item is None:
        raise HTTPException(404, "Оборудование не найдено")
    get_branch_or_403(db, user, item.branch_id, for_write)
    if user.role == UserRole.MAINTENANCE:
        assigned = (db.query(MaintenanceTask.id).filter(
            MaintenanceTask.equipment_id == equipment_id,
            MaintenanceTask.responsible_user_id == user.id).first())
        if not assigned:
            raise HTTPException(403, "Оборудование не назначено вам")
    return item


def create_equipment(db: Session, user: User, data: schemas.EquipmentCreate):
    if user.role not in (UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.REGIONAL_MANAGER):
        raise HTTPException(403, "Недостаточно прав для создания оборудования")
    get_branch_or_403(db, user, data.branch_id, for_write=True)
    _active_ref(db, EquipmentType, data.equipment_type_id, "Тип оборудования")
    item = Equipment(**data.model_dump())
    db.add(item)
    commit(db, "Инвентарный номер уже используется")
    return equipment_out(item)


def update_equipment(db: Session, user: User, equipment_id: int, data: schemas.EquipmentUpdate):
    item = get_equipment(db, user, equipment_id, for_write=True)
    changes = data.model_dump(exclude_unset=True)
    if user.role == UserRole.REGIONAL_MANAGER:
        raise HTTPException(403, "Региональный менеджер может создавать, но не изменять оборудование")
    if user.role == UserRole.MAINTENANCE:
        assigned = (db.query(MaintenanceTask.id).filter(
            MaintenanceTask.equipment_id == equipment_id,
            MaintenanceTask.responsible_user_id == user.id).first())
        if not assigned:
            raise HTTPException(403, "Оборудование не назначено вам")
        if set(changes) - {"status"}:
            raise HTTPException(403, "Техник может менять только статус оборудования")
    elif user.role not in (UserRole.ADMIN, UserRole.BRANCH_HEAD):
        raise HTTPException(403, "Недостаточно прав для изменения оборудования")
    new_type = changes.get("equipment_type_id")
    if new_type is not None and new_type != item.equipment_type_id:
        _active_ref(db, EquipmentType, new_type, "Тип оборудования")
    for key, value in changes.items():
        setattr(item, key, value)
    commit(db, "Инвентарный номер уже используется")
    db.refresh(item)
    return equipment_out(item)


def equipment_history(db: Session, user: User, equipment_id: int):
    get_equipment(db, user, equipment_id)  # история доступна и после архивирования
    return (db.query(MaintenanceHistory)
            .join(MaintenanceTask, MaintenanceTask.id == MaintenanceHistory.task_id)
            .filter(MaintenanceTask.equipment_id == equipment_id)
            .order_by(MaintenanceHistory.id).all())


# ---------- работы ----------
def task_out(task: MaintenanceTask) -> dict:
    data = {c.name: getattr(task, c.name) for c in MaintenanceTask.__table__.columns}
    data["branch_name"] = task.branch.name
    data["work_type_name"] = task.work_type.name
    data["kind"] = task.work_type.code
    data["equipment_name"] = task.equipment.name if task.equipment is not None else None
    data["is_overdue"] = is_overdue(task.planned_date, task.status)
    return data


def _tasks_query(db: Session, user: User, *, branch_id=None, work_type_id=None, status=None,
                 responsible_user_id=None, equipment_id=None, date_from=None, date_to=None):
    query = (db.query(MaintenanceTask)
             .join(Branch, Branch.id == MaintenanceTask.branch_id)
             .filter(branch_filter(user)))
    equals = {"branch_id": branch_id, "work_type_id": work_type_id, "status": status,
              "responsible_user_id": responsible_user_id, "equipment_id": equipment_id}
    for column, value in equals.items():
        if value is not None:
            query = query.filter(getattr(MaintenanceTask, column) == value)
    if date_from is not None:
        query = query.filter(MaintenanceTask.planned_date >= date_from)
    if date_to is not None:
        query = query.filter(MaintenanceTask.planned_date <= date_to)
    return query


def _load(query):
    return (query.options(joinedload(MaintenanceTask.branch), joinedload(MaintenanceTask.work_type),
                     joinedload(MaintenanceTask.equipment))
            .order_by(MaintenanceTask.planned_date, MaintenanceTask.id))


def list_tasks(db: Session, user: User, *, skip, limit, **filters):
    query = _tasks_query(db, user, **filters)
    if user.role == UserRole.MAINTENANCE:
        query = query.filter(MaintenanceTask.responsible_user_id == user.id)
    total = query.count()
    return {"items": [task_out(t) for t in _load(query).offset(skip).limit(limit)], "total": total}


def get_calendar(db: Session, user: User, *, date_from: date, date_to: date, **filters):
    if date_to < date_from:
        raise HTTPException(422, "date_to раньше date_from")
    if (date_to - date_from).days > 366:
        raise HTTPException(422, "Период календаря не больше года")
    query = _tasks_query(db, user, date_from=date_from, date_to=date_to, **filters)
    if user.role == UserRole.MAINTENANCE:
        query = query.filter(MaintenanceTask.responsible_user_id == user.id)
    return {"date_from": date_from, "date_to": date_to, "items": [task_out(t) for t in _load(query)]}


def get_reminders(db: Session, user: User, *, branch_id, days: int, limit: int):
    now = today()
    base = _tasks_query(db, user, branch_id=branch_id).filter(MaintenanceTask.status.in_(OPEN_STATUSES))
    if user.role == UserRole.MAINTENANCE:
        base = base.filter(MaintenanceTask.responsible_user_id == user.id)
    overdue = base.filter(MaintenanceTask.planned_date < now)
    upcoming = base.filter(MaintenanceTask.planned_date >= now,
                           MaintenanceTask.planned_date <= now + timedelta(days=days))
    return {
        "today": now,
        "overdue": [task_out(t) for t in _load(overdue).limit(limit)],
        "upcoming": [task_out(t) for t in _load(upcoming).limit(limit)],
        "overdue_count": overdue.count(),
        "upcoming_count": upcoming.count(),
    }


def get_task(db: Session, user: User, task_id: int, for_write=False) -> MaintenanceTask:
    query = db.query(MaintenanceTask).filter(MaintenanceTask.id == task_id)
    if for_write:
        query = query.with_for_update()  # два одновременных «выполнить» не создадут два повтора
    task = query.first()
    if task is None:
        raise HTTPException(404, "Работа не найдена")
    get_branch_or_403(db, user, task.branch_id, for_write)
    if user.role == UserRole.MAINTENANCE and task.responsible_user_id != user.id:
        raise HTTPException(403, "Работа не назначена вам")
    return task


def _log(db, task, user, old_status, comment=None):
    db.add(MaintenanceHistory(task_id=task.id, old_status=old_status, new_status=task.status,
                              changed_by_id=user.id, comment=comment))


def create_task(db: Session, user: User, data: schemas.TaskCreate):
    if user.role not in (UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.REGIONAL_MANAGER):
        raise HTTPException(403, "Недостаточно прав для создания работы")
    get_branch_or_403(db, user, data.branch_id, for_write=True)
    values = data.model_dump()
    _check_task_refs(db, data.branch_id, values)
    if values["periodicity"] is None:
        values["periodicity"] = db.get(WorkType, data.work_type_id).default_periodicity
    task = MaintenanceTask(**values, status=TaskStatus.PLANNED)
    db.add(task)
    db.flush()
    _log(db, task, user, None, "Работа создана")
    db.commit()
    return task_out(task)


def _change_status(db, task, user, new_status: TaskStatus, comment=None, completed_date=None):
    old = task.status
    if new_status not in TRANSITIONS[old]:
        raise HTTPException(409, f"Нельзя перевести работу из '{old.value}' в '{new_status.value}'")
    task.status = new_status
    if new_status == TaskStatus.DONE:
        task.completed_date = completed_date or today()
        task.completed_by_id = user.id
    _log(db, task, user, old, comment)
    # следующий повтор создаётся один раз: из конечного статуса перехода больше нет
    following = next_date(task.planned_date, task.periodicity)
    if new_status == TaskStatus.DONE and following:
        copied = ("branch_id", "work_type_id", "equipment_id", "meter_id", "title", "description",
                  "periodicity", "responsible_user_id", "contractor_id", "planned_cost")
        repeat = MaintenanceTask(**{f: getattr(task, f) for f in copied}, planned_date=following,
                                 parent_task_id=task.id, status=TaskStatus.PLANNED)
        db.add(repeat)
        db.flush()
        _log(db, repeat, user, None, f"Повтор работы #{task.id}")


def update_task(db: Session, user: User, task_id: int, data: schemas.TaskUpdate):
    if user.role in (UserRole.EMPLOYEE, UserRole.REGIONAL_MANAGER):
        raise HTTPException(403, "Ваша роль не может редактировать существующие работы")
    task = get_task(db, user, task_id, for_write=True)
    changes = data.model_dump(exclude_unset=True)
    if user.role == UserRole.MAINTENANCE and set(changes) - {"status", "comment"}:
        raise HTTPException(403, "Техник может менять только статус и комментарий")
    new_status = changes.pop("status", None)
    if task.status not in OPEN_STATUSES and set(changes) - {"comment", "actual_cost"}:
        raise HTTPException(409, "У закрытой работы можно менять только комментарий и фактическую стоимость")
    # старые ссылки не перепроверяем: архивный вид работы не должен блокировать редактирование
    _check_task_refs(db, task.branch_id,
                     {k: v for k, v in changes.items() if v != getattr(task, k)})
    old_date = task.planned_date
    for key, value in changes.items():
        setattr(task, key, value)
    if new_status is not None and new_status != task.status:
        _change_status(db, task, user, new_status, changes.get("comment"))
    elif task.planned_date != old_date:
        _log(db, task, user, task.status, f"Срок перенесён: {old_date} → {task.planned_date}")
    commit(db, "Такой повтор уже существует")
    db.refresh(task)
    return task_out(task)


def complete_task(db: Session, user: User, task_id: int, data: schemas.TaskComplete):
    if user.role in (UserRole.EMPLOYEE, UserRole.REGIONAL_MANAGER):
        raise HTTPException(403, "Ваша роль не может выполнять работы")
    task = get_task(db, user, task_id, for_write=True)
    if data.completed_date and data.completed_date > today():
        raise HTTPException(422, "Дата выполнения не может быть в будущем")
    if data.actual_cost is not None:
        task.actual_cost = data.actual_cost
    if data.comment is not None:
        task.comment = data.comment
    _change_status(db, task, user, TaskStatus.DONE, data.comment, data.completed_date)
    commit(db, "Такой повтор уже существует")
    db.refresh(task)
    return task_out(task)


def start_task(db: Session, user: User, task_id: int):
    if user.role in (UserRole.EMPLOYEE, UserRole.REGIONAL_MANAGER):
        raise HTTPException(403, "Ваша роль не может менять статус работ")
    task = get_task(db, user, task_id, for_write=True)
    _change_status(db, task, user, TaskStatus.IN_PROGRESS)
    db.commit()
    db.refresh(task)
    return task_out(task)
