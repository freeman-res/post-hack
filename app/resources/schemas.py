from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from app.resources.models import MeterStatus

class MeterCreate(BaseModel):
    serial_number: str
    branch_id: int
    resource_type_id: int
    install_date: datetime
    verification_date: Optional[datetime] = None
    next_verification_date: Optional[datetime] = None
    status: MeterStatus = MeterStatus.ACTIVE
    initial_reading: float = 0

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
    consumption: float  # <-- БЫЛО int, СТАЛО float
    cost: Optional[float] = None
    created_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True