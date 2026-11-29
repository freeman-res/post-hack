from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from app.resources.models import MeterStatus

class MeterCreate(BaseModel):
    serial_number: str = Field(min_length=1, max_length=100)
    branch_id: int
    resource_type_id: int
    install_date: datetime
    verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    status: MeterStatus = MeterStatus.ACTIVE
    # дробные начальные показания сохраняем как есть (float/Decimal -> float без округления)
    initial_reading: float = Field(default=0, ge=0)

class MeterUpdate(BaseModel):
    serial_number: Optional[str] = None
    verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    status: Optional[MeterStatus] = None

class MeterResponse(BaseModel):
    id: int
    serial_number: str
    branch_id: int
    resource_type_id: int
    install_date: datetime
    verification_date: Optional[datetime]
    next_verification_date: Optional[datetime]
    status: MeterStatus
    initial_reading: float 
    created_at: datetime

    class Config:
        from_attributes = True
class ReadingResponse(BaseModel):
    id: int
    meter_id: int
    reading_date: datetime
    value: float
    # consumption=None => первое показание принято за базу (ТЗ п. 5)
    consumption: Optional[float] = None
    # cost=None при отсутствии тарифа; tariff_missing — явный признак (не 0.0)
    cost: Optional[float] = None
    tariff_missing: bool = False
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True
