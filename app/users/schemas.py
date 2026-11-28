from pydantic import BaseModel, EmailStr
from typing import Optional
from app.users.models import UserRole

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    role: UserRole
    region_id: Optional[int] = None
    branch_id: Optional[int] = None

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    role: Optional[UserRole] = None
    region_id: Optional[int] = None
    branch_id: Optional[int] = None
    is_active: Optional[bool] = None

class UserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    region_id: Optional[int]
    branch_id: Optional[int]
    is_active: bool
    class Config:
        from_attributes = True
