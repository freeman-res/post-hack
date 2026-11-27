import enum
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from app.database.base import Base

class UserRole(str, enum.Enum):
    EMPLOYEE = "employee"
    BRANCH_HEAD = "branch_head"
    MAINTENANCE = "maintenance"
    REGIONAL_MANAGER = "regional_manager"
    ADMIN = "admin"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(SQLEnum(UserRole), nullable=False, default=UserRole.EMPLOYEE)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    region_id = Column(Integer, ForeignKey("regions.id"), nullable=True)
    is_active = Column(Boolean, default=True)

    branch = relationship("Branch", back_populates="users")
    region = relationship("Region", back_populates="users")
