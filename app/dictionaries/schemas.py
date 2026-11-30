from enum import Enum
from typing import Any, ClassVar, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.dictionaries.models import FieldType, Periodicity
from app.maintenance.schemas import Input, Patch


class Kind(str, Enum):
    BRANCH_TYPES = "branch_types"
    RESOURCE_TYPES = "resource_types"
    EQUIPMENT_TYPES = "equipment_types"
    WORK_TYPES = "work_types"


class ItemCreate(Input):
    name: str = Field(min_length=1, max_length=150)
    unit: Optional[str] = Field(None, min_length=1, max_length=30)  # только resource_types
    description: Optional[str] = None                   # equipment_types, work_types
    default_periodicity: Optional[Periodicity] = None   # только work_types


class ItemUpdate(Patch):
    NOT_NULL: ClassVar[tuple] = ("name", "unit", "default_periodicity", "is_archived")
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    unit: Optional[str] = Field(None, min_length=1, max_length=30)
    description: Optional[str] = None
    default_periodicity: Optional[Periodicity] = None
    is_archived: Optional[bool] = None


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    is_archived: bool
    unit: Optional[str] = None
    description: Optional[str] = None
    default_periodicity: Optional[Periodicity] = None
    code: Optional[str] = None


class FieldCreate(Input):
    name: str = Field(min_length=1, max_length=150)
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")
    field_type: FieldType
    branch_type_id: Optional[int] = None
    is_required: bool = False
    is_active: bool = True


class FieldUpdate(Patch):
    NOT_NULL: ClassVar[tuple] = ("name", "field_type", "is_required", "is_active", "is_archived")
    name: Optional[str] = Field(None, min_length=1, max_length=150)
    field_type: Optional[FieldType] = None
    branch_type_id: Optional[int] = None
    is_required: Optional[bool] = None
    is_active: Optional[bool] = None
    is_archived: Optional[bool] = None


class FieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    key: str
    field_type: FieldType
    branch_type_id: Optional[int]
    is_required: bool
    is_active: bool
    is_archived: bool


class ValuesUpdate(Input):
    values: dict[str, Any]  # {"ключ_поля": значение}; null очищает значение


class ValueOut(BaseModel):
    field_id: int
    key: str
    name: str
    field_type: FieldType
    is_required: bool
    value: Any = None
