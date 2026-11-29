import enum
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Float, Numeric, Boolean, ForeignKey, DateTime,
    Enum as SAEnum, UniqueConstraint, CheckConstraint,
)
from sqlalchemy.orm import relationship
from app.database.base import Base

#Справочник ресурсов 
from sqlalchemy import Boolean
class ResourceType(Base):
    __tablename__ = "resource_types"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    unit = Column(String, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)  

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
    # Денежные/измерительные величины храним в Numeric(12, 4) — без потерь точности float
    initial_reading = Column(Numeric(12, 4), default=0, nullable=False)
   
    created_at = Column(DateTime, default=datetime.utcnow)

    branch = relationship("Branch")
    resource_type = relationship("ResourceType")
    readings = relationship("MeterReading", cascade="all, delete-orphan")

# Показания счётчиков 
class MeterReading(Base):
    __tablename__ = "meter_readings"
    __table_args__ = (
        # Одно показание на счётчик за конкретную дату снятия
        UniqueConstraint("meter_id", "reading_date", name="uq_meter_reading_date"),
        # Показание не может быть отрицательным
        CheckConstraint("value >= 0", name="ck_reading_value_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    meter_id = Column(Integer, ForeignKey("meters.id"), nullable=False)
    reading_date = Column(DateTime, nullable=False)
    value = Column(Numeric(12, 4), nullable=False)
    # Автор внесения показания (ТЗ п. 5: "автор, дата внесения, источник")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    # Источник показания: manual | import | api
    source = Column(String, default="manual", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    meter = relationship("Meter", back_populates="readings")
    author = relationship("User", foreign_keys=[created_by])

# --- Тарифы ---
class Tariff(Base):
    __tablename__ = "tariffs"
    __table_args__ = (
        # Период действия тарифа должен быть корректным (valid_to = NULL — бессрочно)
        CheckConstraint(
            "valid_to IS NULL OR valid_to >= valid_from",
            name="ck_tariff_dates_valid",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    resource_type_id = Column(Integer, ForeignKey("resource_types.id"), nullable=False)
    price = Column(Numeric(12, 4), nullable=False)
    valid_from = Column(DateTime, nullable=False)
    valid_to = Column(DateTime, nullable=True)  # NULL = бессрочно

    resource_type = relationship("ResourceType")

# Посещаемость 
class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        # Одна запись на отделение за месяц
        UniqueConstraint("branch_id", "year", "month", name="uq_attendance_branch_period"),
        # Количество посетителей не может быть отрицательным
        CheckConstraint("visitors_count >= 0", name="ck_attendance_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    visitors_count = Column(Integer, nullable=True)

    branch = relationship("Branch")
