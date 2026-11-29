from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.resources.models import Tariff
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

router = APIRouter(prefix="/api/tariffs", tags=["tariffs"])

class TariffCreate(BaseModel):
    resource_type_id: int
    price: float
    valid_from: datetime
    valid_to: Optional[datetime] = None

class TariffResponse(BaseModel):
    id: int
    resource_type_id: int
    price: float
    valid_from: datetime
    valid_to: Optional[datetime]
    class Config:
        from_attributes = True

@router.post("", response_model=TariffResponse, status_code=201)
def create_tariff(
    data: TariffCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN]))
):
    new_tariff = Tariff(**data.model_dump())
    db.add(new_tariff)
    db.commit()
    db.refresh(new_tariff)
    return new_tariff

@router.get("", response_model=list[TariffResponse])
def get_tariffs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),  # тарифы закрыты от анонимных запросов
):
    return db.query(Tariff).all()
