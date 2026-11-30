from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_role
from app.database.session import get_db
from app.maintenance import schemas, service
from app.maintenance.access import EDITORS
from app.maintenance.models import Contractor, EquipmentStatus, TaskStatus
from app.users.models import User, UserRole

router = APIRouter(prefix="/api", tags=["maintenance"])
editor = require_role(EDITORS)
contractor_editor = require_role([UserRole.ADMIN])  # подрядчики общие для всех регионов
contractor_reader = require_role([UserRole.ADMIN, UserRole.REGIONAL_MANAGER,
                                UserRole.BRANCH_HEAD, UserRole.MAINTENANCE])


# ---------- подрядчики ----------
@router.get("/contractors", response_model=list[schemas.ContractorOut])
def list_contractors(include_archived: bool = False, db: Session = Depends(get_db),
                     user: User = Depends(contractor_reader)):
    query = db.query(Contractor)
    if not include_archived:
        query = query.filter(Contractor.is_archived.is_(False))
    return query.order_by(Contractor.name).all()


@router.post("/contractors", response_model=schemas.ContractorOut, status_code=201)
def create_contractor(data: schemas.ContractorCreate, db: Session = Depends(get_db),
                      user: User = Depends(contractor_editor)):
    return service.create_contractor(db, data)


@router.patch("/contractors/{item_id}", response_model=schemas.ContractorOut)
def update_contractor(item_id: int, data: schemas.ContractorUpdate, db: Session = Depends(get_db),
                      user: User = Depends(contractor_editor)):
    return service.update_contractor(db, item_id, data)


# ---------- оборудование ----------
@router.get("/equipment", response_model=schemas.EquipmentList)
def list_equipment(branch_id: Optional[int] = None, equipment_type_id: Optional[int] = None,
                   status: Optional[EquipmentStatus] = None, is_archived: bool = False,
                   skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_equipment(db, user, branch_id=branch_id, equipment_type_id=equipment_type_id,
                                  status=status, is_archived=is_archived, skip=skip, limit=limit)


@router.post("/equipment", response_model=schemas.EquipmentOut, status_code=201)
def create_equipment(data: schemas.EquipmentCreate, db: Session = Depends(get_db),
                     user: User = Depends(editor)):
    return service.create_equipment(db, user, data)


@router.get("/equipment/{equipment_id}", response_model=schemas.EquipmentOut)
def get_equipment(equipment_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    return service.equipment_out(service.get_equipment(db, user, equipment_id))


@router.patch("/equipment/{equipment_id}", response_model=schemas.EquipmentOut)
def update_equipment(equipment_id: int, data: schemas.EquipmentUpdate,
                     db: Session = Depends(get_db), user: User = Depends(editor)):
    return service.update_equipment(db, user, equipment_id, data)


@router.get("/equipment/{equipment_id}/history", response_model=list[schemas.HistoryOut])
def equipment_history(equipment_id: int, db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    return service.equipment_history(db, user, equipment_id)


# ---------- работы ----------
# ВАЖНО: /maintenance/calendar и /maintenance/overdue объявлены РАНЬШЕ /maintenance/{task_id}
@router.get("/maintenance/calendar", response_model=schemas.Calendar)
def calendar_view(date_from: date, date_to: date, branch_id: Optional[int] = None,
                  work_type_id: Optional[int] = None, status: Optional[TaskStatus] = None,
                  responsible_user_id: Optional[int] = None,
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.get_calendar(db, user, date_from=date_from, date_to=date_to, branch_id=branch_id,
                                work_type_id=work_type_id, status=status,
                                responsible_user_id=responsible_user_id)


@router.get("/maintenance/overdue", response_model=schemas.Reminders)
def overdue(branch_id: Optional[int] = None, days: int = Query(7, ge=0, le=90),
            limit: int = Query(100, ge=1, le=1000),
            db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.get_reminders(db, user, branch_id=branch_id, days=days, limit=limit)


@router.get("/maintenance", response_model=schemas.TaskList)
def list_tasks(branch_id: Optional[int] = None, work_type_id: Optional[int] = None,
               status: Optional[TaskStatus] = None, responsible_user_id: Optional[int] = None,
               equipment_id: Optional[int] = None, date_from: Optional[date] = None,
               date_to: Optional[date] = None,
               skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_tasks(db, user, skip=skip, limit=limit, branch_id=branch_id,
                              work_type_id=work_type_id, status=status,
                              responsible_user_id=responsible_user_id, equipment_id=equipment_id,
                              date_from=date_from, date_to=date_to)


@router.post("/maintenance", response_model=schemas.TaskOut, status_code=201)
def create_task(data: schemas.TaskCreate, db: Session = Depends(get_db),
                user: User = Depends(editor)):
    return service.create_task(db, user, data)


@router.get("/maintenance/{task_id}", response_model=schemas.TaskOut)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.task_out(service.get_task(db, user, task_id))


@router.patch("/maintenance/{task_id}", response_model=schemas.TaskOut)
def update_task(task_id: int, data: schemas.TaskUpdate, db: Session = Depends(get_db),
                user: User = Depends(editor)):
    return service.update_task(db, user, task_id, data)


@router.post("/maintenance/{task_id}/start", response_model=schemas.TaskOut)
def start_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.start_task(db, user, task_id)


@router.post("/maintenance/{task_id}/complete", response_model=schemas.TaskOut)
def complete_task(task_id: int, data: schemas.TaskComplete, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    return service.complete_task(db, user, task_id, data)


@router.get("/maintenance/{task_id}/history", response_model=list[schemas.HistoryOut])
def task_history(task_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    return service.get_task(db, user, task_id).history
