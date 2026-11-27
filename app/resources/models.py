import enum
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.base import Base

class ResourceUnit(str, enum.Enum):
    KWH = "кВт·ч"
    GCAL = "Гкал"
    M3 = "м³"

class ResourceType(Base):
    __tablename__ = "resource_types"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    unit = Column(SQLEnum(ResourceUnit), nullable=False)

class Meter(Base):
    __tablename__ = "meters"
    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    resource_type_id = Column(Integer, ForeignKey("resource_types.id"), nullable=False)
    serial_number = Column(String, nullable=False, unique=True)
    install_date = Column(DateTime(timezone=True), nullable=True)
    verification_date = Column(DateTime(timezone=True), nullable=True)
    status = Column(String, default="active")

    branch = relationship("Branch", back_populates="meters")
    resource_type = relationship("ResourceType")
    readings = relationship("MeterReading", back_populates="meter", cascade="all, delete-orphan")

class MeterReading(Base):
    __tablename__ = "meter_readings"
    id = Column(Integer, primary_key=True, index=True)
    meter_id = Column(Integer, ForeignKey("meters.id"), nullable=False)
    value = Column(Float, nullable=False)
    reading_date = Column(DateTime(timezone=True), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    source = Column(String, default="manual")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    meter = relationship("Meter", back_populates="readings")
    author = relationship("User")

class Tariff(Base):
    __tablename__ = "tariffs"
    id = Column(Integer, primary_key=True, index=True)
    resource_type_id = Column(Integer, ForeignKey("resource_types.id"), nullable=False)
    price = Column(Float, nullable=False)
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_to = Column(DateTime(timezone=True), nullable=True)

class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    visitor_count = Column(Integer, nullable=True)

    branch = relationship("Branch", back_populates="attendance")
