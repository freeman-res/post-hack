import enum

from sqlalchemy import (JSON, Boolean, Column, DateTime, Enum as SAEnum, ForeignKey,
                        Integer, String, Text, UniqueConstraint)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import func

from app.branches.models import BranchType  # noqa: F401  (нужно для внешних ключей)
from app.database.base import Base


def str_enum(cls):
    """Enum, который хранится как VARCHAR со значениями ('planned'), без типа ENUM в PostgreSQL."""
    return SAEnum(cls, native_enum=False, length=20,
                  values_callable=lambda e: [item.value for item in e])


class Periodicity(str, enum.Enum):
    ONCE = "once"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class FieldType(str, enum.Enum):
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    BOOLEAN = "boolean"


class EquipmentType(Base):
    __tablename__ = "equipment_types"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False, unique=True)
    description = Column(Text)
    is_archived = Column(Boolean, nullable=False, default=False)


class WorkType(Base):
    __tablename__ = "work_types"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False, unique=True)
    code = Column(String(80), nullable=False, unique=True)
    description = Column(Text)
    default_periodicity = Column(str_enum(Periodicity), nullable=False, default=Periodicity.ONCE)
    is_archived = Column(Boolean, nullable=False, default=False)


class CustomField(Base):
    __tablename__ = "custom_fields"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    key = Column(String(63), nullable=False, unique=True)
    field_type = Column(str_enum(FieldType), nullable=False)
    branch_type_id = Column(Integer, ForeignKey("branch_types.id"))  # NULL = все отделения
    is_required = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    is_archived = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CustomValue(Base):
    __tablename__ = "custom_values"
    __table_args__ = (UniqueConstraint("field_id", "branch_id", name="uq_custom_value"),)

    id = Column(Integer, primary_key=True)
    field_id = Column(Integer, ForeignKey("custom_fields.id"), nullable=False)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False, index=True)
    value = Column(JSON().with_variant(JSONB, "postgresql"), nullable=False)
    updated_by_id = Column(Integer, ForeignKey("users.id"))
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
