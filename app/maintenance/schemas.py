from datetime import date, datetime
from typing import ClassVar, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.dictionaries.models import Periodicity
from app.maintenance.models import EquipmentStatus, TaskStatus


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Patch(Input):
    """Частичное обновление: поле можно не передавать, но обязательное нельзя обнулить."""
    NOT_NULL: ClassVar[tuple] = ()

    @model_validator(mode="after")
    def _no_null(self):
        bad = [f for f in self.model_fields_set if f in type(self).NOT_NULL and getattr(self, f) is None]
        if bad:
            raise ValueError(f"Поля не могут быть пустыми: {', '.join(bad)}")
        return self


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- подрядчики ----------
class ContractorCreate(Input):
    name: str = Field(min_length=1, max_length=200)
    contact_person: Optional[str] = Field(None, max_length=150)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=150)


class ContractorUpdate(Patch):
    NOT_NULL: ClassVar[tuple] = ("name", "is_archived")
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    contact_person: Optional[str] = Field(None, max_length=150)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=150)
    is_archived: Optional[bool] = None


class ContractorOut(Output):
    id: int
    name: str
    contact_person: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    is_archived: bool


# ---------- оборудование ----------
class EquipmentCreate(Input):
    branch_id: int
    equipment_type_id: int
    name: str = Field(min_length=1, max_length=200)
    inventory_number: Optional[str] = Field(None, min_length=1, max_length=100)
    install_date: Optional[date] = None
    status: EquipmentStatus = EquipmentStatus.ACTIVE
    responsible_person: Optional[str] = Field(None, max_length=150)
    next_maintenance_date: Optional[date] = None


class EquipmentUpdate(Patch):
    NOT_NULL: ClassVar[tuple] = ("equipment_type_id", "name", "status", "is_archived")
    equipment_type_id: Optional[int] = None
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    inventory_number: Optional[str] = Field(None, min_length=1, max_length=100)
    install_date: Optional[date] = None
    status: Optional[EquipmentStatus] = None
    responsible_person: Optional[str] = Field(None, max_length=150)
    next_maintenance_date: Optional[date] = None
    is_archived: Optional[bool] = None


class EquipmentOut(Output):
    id: int
    branch_id: int
    equipment_type_id: int
    equipment_type_name: str
    name: str
    inventory_number: Optional[str]
    install_date: Optional[date]
    status: EquipmentStatus
    responsible_person: Optional[str]
    next_maintenance_date: Optional[date]
    is_archived: bool


class EquipmentList(BaseModel):
    items: list[EquipmentOut]
    total: int


# ---------- работы ----------
class TaskCreate(Input):
    branch_id: int
    work_type_id: int
    title: str = Field(min_length=1, max_length=250)
    planned_date: date
    description: Optional[str] = None
    equipment_id: Optional[int] = None
    meter_id: Optional[int] = None
    periodicity: Optional[Periodicity] = None  # не указана — берётся из вида работы
    responsible_user_id: Optional[int] = None
    contractor_id: Optional[int] = None
    planned_cost: Optional[float] = Field(None, ge=0)
    comment: Optional[str] = None


class TaskUpdate(Patch):
    NOT_NULL: ClassVar[tuple] = ("work_type_id", "title", "planned_date", "status", "periodicity")
    work_type_id: Optional[int] = None
    title: Optional[str] = Field(None, min_length=1, max_length=250)
    planned_date: Optional[date] = None
    description: Optional[str] = None
    equipment_id: Optional[int] = None
    meter_id: Optional[int] = None
    status: Optional[TaskStatus] = None
    periodicity: Optional[Periodicity] = None
    responsible_user_id: Optional[int] = None
    contractor_id: Optional[int] = None
    planned_cost: Optional[float] = Field(None, ge=0)
    actual_cost: Optional[float] = Field(None, ge=0)
    comment: Optional[str] = None


class TaskComplete(Input):
    completed_date: Optional[date] = None  # по умолчанию сегодня
    actual_cost: Optional[float] = Field(None, ge=0)
    comment: Optional[str] = None


class HistoryOut(Output):
    id: int
    task_id: int
    old_status: Optional[TaskStatus]
    new_status: TaskStatus
    changed_by_id: Optional[int]
    comment: Optional[str]
    changed_at: datetime


class TaskOut(Output):
    id: int
    branch_id: int
    branch_name: str
    work_type_id: int
    work_type_name: str
    kind: str  # стабильный код work_type для аналитики
    equipment_name: Optional[str] = None
    equipment_id: Optional[int]
    meter_id: Optional[int]
    title: str
    description: Optional[str]
    planned_date: date
    status: TaskStatus
    is_overdue: bool
    periodicity: Periodicity
    parent_task_id: Optional[int]
    responsible_user_id: Optional[int]
    contractor_id: Optional[int]
    planned_cost: Optional[float]
    actual_cost: Optional[float]
    completed_date: Optional[date]
    completed_by_id: Optional[int]
    comment: Optional[str]


class TaskList(BaseModel):
    items: list[TaskOut]
    total: int


class Calendar(BaseModel):
    date_from: date
    date_to: date
    items: list[TaskOut]


class Reminders(BaseModel):
    today: date
    overdue: list[TaskOut]
    upcoming: list[TaskOut]
    overdue_count: int
    upcoming_count: int
