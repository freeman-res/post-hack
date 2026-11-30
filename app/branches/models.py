from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.base import Base
from app.branches.photo_models import BranchPhoto
class Region(Base):
    __tablename__ = "regions"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    users = relationship("User", back_populates="region")
    branches = relationship("Branch", back_populates="region")

class BranchType(Base):
    __tablename__ = "branch_types"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    is_archived = Column(Boolean, default=False, nullable=False)

class Branch(Base):
    __tablename__ = "branches"
    __table_args__ = (
        # Площадь отделения, если указана, должна быть положительной (NULL допустим — поле nullable)
        CheckConstraint("area > 0", name="ck_branch_area_positive"),
    )
    id = Column(Integer, primary_key=True, index=True)
    index = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    region_id = Column(Integer, ForeignKey("regions.id"), nullable=False)
    city = Column(String, nullable=False)
    address = Column(String, nullable=False)
    area = Column(Float, nullable=True)
    floors = Column(Integer, nullable=True)
    branch_type_id = Column(Integer, ForeignKey("branch_types.id"), nullable=True)
    work_hours = Column(String, nullable=True)
    responsible_person = Column(String, nullable=True)
    photo_url = Column(String, nullable=True)
    is_archived = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    photos = relationship("BranchPhoto", back_populates="branch", cascade="all, delete-orphan")
    region = relationship("Region", back_populates="branches")
    branch_type = relationship("BranchType")
    users = relationship("User", back_populates="branch")
    meters = relationship("Meter", back_populates="branch")
    attendance = relationship("Attendance", back_populates="branch")
