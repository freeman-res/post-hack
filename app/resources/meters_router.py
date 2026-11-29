from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.resources.models import Meter, MeterStatus, ResourceType
from app.resources.schemas import MeterCreate, MeterUpdate, MeterResponse
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role, check_branch_access, filter_by_branch_scope
from app.core.audit import log_audit

router = APIRouter(prefix="/api/meters", tags=["meters"])

@router.get("", response_model=list[MeterResponse])
def get_meters(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    branch_id: int = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(Meter)
    if branch_id:
        # явный фильтр по отделению — проверяем область доступа (403 для чужих)
        check_branch_access(current_user, branch_id, db)
        query = query.filter(Meter.branch_id == branch_id)
    # область по роли: admin — все, РМ — регион, остальные — своё отделение
    query = filter_by_branch_scope(query, current_user, Meter)
    return query.order_by(Meter.id).offset(skip).limit(limit).all()

@router.post("", response_model=MeterResponse, status_code=201)
def create_meter(
    meter_data: MeterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD, UserRole.REGIONAL_MANAGER]))
):
    # создать счётчик можно только в отделении своей области (maintenance — запрещено)
    check_branch_access(current_user, meter_data.branch_id, db, require_write=True)
    resource_type = db.get(ResourceType, meter_data.resource_type_id)
    if resource_type is None or resource_type.is_archived:
        raise HTTPException(status_code=422, detail="Resource type missing or archived")

    existing = db.query(Meter).filter(Meter.serial_number == meter_data.serial_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Счётчик с таким серийным номером уже существует")
    
    new_meter = Meter(**meter_data.model_dump())
    db.add(new_meter)
    db.commit()
    db.refresh(new_meter)
    log_audit(db, user_id=current_user.id, entity_type="meter", entity_id=new_meter.id,
              action="create", details={"serial_number": new_meter.serial_number, "branch_id": new_meter.branch_id})
    return new_meter

@router.patch("/{meter_id}", response_model=MeterResponse)
def update_meter(
    meter_id: int,
    meter_data: MeterUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD]))
):
    meter = db.query(Meter).filter(Meter.id == meter_id).first()
    if not meter:
        raise HTTPException(status_code=404, detail="Счётчик не найден")
    # редактирование — в пределах области доступа, maintenance только читает
    check_branch_access(current_user, meter.branch_id, db, require_write=True)
    
    update_data = meter_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(meter, field, value)
    
    db.commit()
    db.refresh(meter)
    log_audit(db, user_id=current_user.id, entity_type="meter", entity_id=meter.id,
              action="update", details=update_data)
    return meter
