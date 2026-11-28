import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Enum as SAEnum
from sqlalchemy.orm import relationship
from app.database.base import Base

#Справочник ресурсов 
class ResourceType(Base):
    __tablename__ = "resource_types"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    unit = Column(String, nullable=False)  

# Статусы счётчиков 
class MeterStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    NEEDS_REPLACEMENT = "needs_replacement"

# Счётчики 
class Meter(Base):
    __tablename__ = "meters"

    id = Column(Integer, primary_key=True, index=True)
    serial_number = Column(String, unique=True, nullable=False, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    resource_type_id = Column(Integer, ForeignKey("resource_types.id"), nullable=False)
    install_date = Column(DateTime, nullable=False)
    verification_date = Column(DateTime, nullable=True)
    next_verification_date = Column(DateTime, nullable=True)
    status = Column(String, default="active", nullable=False)
    initial_reading = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    branch = relationship("Branch")
    resource_type = relationship("ResourceType")
    readings = relationship("MeterReading", cascade="all, delete-orphan")

# Показания счётчиков 
class MeterReading(Base):
    __tablename__ = "meter_readings"

    id = Column(Integer, primary_key=True, index=True)
    meter_id = Column(Integer, ForeignKey("meters.id"), nullable=False)
    reading_date = Column(DateTime, nullable=False)
    value = Column(Integer, nullable=False)  # Накопительное показание
    created_at = Column(DateTime, default=datetime.utcnow)

    meter = relationship("Meter", back_populates="readings")

# --- Тарифы ---
class Tariff(Base):
    __tablename__ = "tariffs"

    id = Column(Integer, primary_key=True, index=True)
    resource_type_id = Column(Integer, ForeignKey("resource_types.id"), nullable=False)
    price = Column(Float, nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_to = Column(DateTime, nullable=True)  # NULL = бессрочно

    resource_type = relationship("ResourceType")

# Посещаемость 
class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    visitors_count = Column(Integer, nullable=False)

    branch = relationship("Branch")