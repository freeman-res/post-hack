from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.resources.models import Tariff, ResourceType
from app.users.models import User, UserRole
from app.core.deps import get_current_user, require_role
from pydantic import BaseModel, Field, model_validator
from datetime import datetime
from typing import Optional

router = APIRouter(prefix="/api/tariffs", tags=["tariffs"])

class TariffCreate(BaseModel):
    resource_type_id: int
    price: float = Field(ge=0)
    valid_from: datetime
    valid_to: Optional[datetime] = None

    @model_validator(mode="after")
    def validate_period(self):
        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("valid_to не может быть раньше valid_from")
        return self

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
    resource = db.get(ResourceType, data.resource_type_id)
    if resource is None or resource.is_archived:
        raise HTTPException(status_code=422, detail="Тип ресурса не найден или архивирован")
    overlap = db.query(Tariff.id).filter(
        Tariff.resource_type_id == data.resource_type_id,
        Tariff.valid_from <= (data.valid_to if data.valid_to is not None else datetime.max),
        (Tariff.valid_to == None) | (Tariff.valid_to >= data.valid_from)
    ).first()
    if overlap:
        raise HTTPException(status_code=409, detail="Период тарифа пересекается с существующим")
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
