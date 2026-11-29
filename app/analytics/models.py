"""Read-only analytics contract. Owners of source tables retain their models."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal


Quality = Literal["actual", "estimated", "missing"]


@dataclass(frozen=True)
class Principal:
    user_id: int
    role: str
    region_id: int | None = None
    branch_id: int | None = None
    allowed_branch_ids: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Branch:
    id: int
    name: str
    region_id: int
    branch_type_id: int
    area_m2: Decimal | None
    opening_hours: str | None = None


@dataclass(frozen=True)
class Observation:
    branch_id: int
    resource_type_id: int
    unit: str
    period_start: date
    period_end: date  # exclusive
    consumption: Decimal | None
    cost_rub: Decimal | None
    tariff_rub_per_unit: Decimal | None
    attendance: int | None
    quality: Quality = "actual"


@dataclass(frozen=True)
class Work:
    id: int
    branch_id: int
    due_date: date
    status: str
    kind: str
    equipment_name: str | None = None
