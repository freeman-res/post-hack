import enum

from sqlalchemy import (Boolean, Column, Date, DateTime, Enum as SAEnum, ForeignKey,
                        Integer, Numeric, String, Text, UniqueConstraint)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.branches.models import Branch  # noqa: F401  (нужно для внешних ключей)
from app.database.base import Base
from app.dictionaries.models import Periodicity, str_enum
from app.resources.models import Meter  # noqa: F401
from app.users.models import User  # noqa: F401


class EquipmentStatus(str, enum.Enum):
    ACTIVE = "active"
    REPAIR = "repair"
    RESERVE = "reserve"
    WRITTEN_OFF = "written_off"


class TaskStatus(str, enum.Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    CANCELLED = "cancelled"
    # просрочка НЕ статус: вычисляется по сроку и статусу


OPEN_STATUSES = (TaskStatus.PLANNED, TaskStatus.IN_PROGRESS)


class Contractor(Base):
    __tablename__ = "contractors"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    contact_person = Column(String(150))
    phone = Column(String(50))
    email = Column(String(150))
    is_archived = Column(Boolean, nullable=False, default=False)


class Equipment(Base):
    __tablename__ = "equipment"

    id = Column(Integer, primary_key=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    equipment_type_id = Column(Integer, ForeignKey("equipment_types.id"), nullable=False)
    name = Column(String(200), nullable=False)
    inventory_number = Column(String(100), unique=True)
    install_date = Column(Date)
    status = Column(str_enum(EquipmentStatus), nullable=False, default=EquipmentStatus.ACTIVE)
    responsible_person = Column(String(150))
    next_maintenance_date = Column(Date)
    is_archived = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    equipment_type = relationship("EquipmentType")


class MaintenanceTask(Base):
    __tablename__ = "maintenance_tasks"
    # один повтор на одну дату: защита от дублей периодических работ
    __table_args__ = (UniqueConstraint("parent_task_id", "planned_date", name="uq_task_repeat"),)

    id = Column(Integer, primary_key=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    work_type_id = Column(Integer, ForeignKey("work_types.id"), nullable=False)
    equipment_id = Column(Integer, ForeignKey("equipment.id"), index=True)
    meter_id = Column(Integer, ForeignKey("meters.id"))
    title = Column(String(250), nullable=False)
    description = Column(Text)
    planned_date = Column(Date, nullable=False, index=True)
    status = Column(str_enum(TaskStatus), nullable=False, default=TaskStatus.PLANNED, index=True)
    periodicity = Column(str_enum(Periodicity), nullable=False, default=Periodicity.ONCE)
    parent_task_id = Column(Integer, ForeignKey("maintenance_tasks.id"))
    responsible_user_id = Column(Integer, ForeignKey("users.id"))
    contractor_id = Column(Integer, ForeignKey("contractors.id"))
    planned_cost = Column(Numeric(12, 2))
    actual_cost = Column(Numeric(12, 2))
    completed_date = Column(Date)
    completed_by_id = Column(Integer, ForeignKey("users.id"))
    comment = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    branch = relationship("Branch")
    work_type = relationship("WorkType")
    equipment = relationship("Equipment")
    history = relationship("MaintenanceHistory", order_by="MaintenanceHistory.id",
                           cascade="all, delete-orphan")


class MaintenanceHistory(Base):
    __tablename__ = "maintenance_history"

    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("maintenance_tasks.id"), nullable=False, index=True)
    old_status = Column(str_enum(TaskStatus))
    new_status = Column(str_enum(TaskStatus), nullable=False)
    changed_by_id = Column(Integer, ForeignKey("users.id"))
    comment = Column(Text)
    changed_at = Column(DateTime(timezone=True), server_default=func.now())
