import enum
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database.base import Base

class UserRole(str, enum.Enum):
    ADMIN = "admin"
    REGIONAL_MANAGER = "regional_manager"
    BRANCH_HEAD = "branch_head"
    EMPLOYEE = "employee"
    MAINTENANCE = "maintenance"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="employee", nullable=False)  # <-- ВАЖНО: обычная строка, не Enum!
    
    region_id = Column(Integer, ForeignKey("regions.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    
    is_active = Column(Boolean, default=True, nullable=False)

    region = relationship("Region", foreign_keys=[region_id], back_populates="users")
    branch = relationship("Branch", foreign_keys=[branch_id])