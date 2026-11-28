from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.resources.models import Meter, MeterStatus
from app.resources.schemas import MeterCreate, MeterUpdate, MeterResponse
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role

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
        query = query.filter(Meter.branch_id == branch_id)
    return query.offset(skip).limit(limit).all()

@router.post("", response_model=MeterResponse, status_code=201)
def create_meter(
    meter_data: MeterCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN, UserRole.BRANCH_HEAD]))
):
    existing = db.query(Meter).filter(Meter.serial_number == meter_data.serial_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Счётчик с таким серийным номером уже существует")
    
    new_meter = Meter(**meter_data.model_dump())
    db.add(new_meter)
    db.commit()
    db.refresh(new_meter)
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
    
    update_data = meter_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(meter, field, value)
    
    db.commit()
    db.refresh(meter)
    return meter