from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.analytics.service import Query


class AgentRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    date_from: date
    date_to: date
    region_id: int | None = Field(default=None, gt=0)
    branch_id: int | None = Field(default=None, gt=0)
    branch_type_id: int | None = Field(default=None, gt=0)
    resource_type_id: int | None = Field(default=None, gt=0)
    threshold_pct: Decimal = Field(default=Decimal("30"), ge=0, le=1000)

    @model_validator(mode="after")
    def validate_period(self):
        if self.date_to < self.date_from:
            raise ValueError("date_to must be on or after date_from")
        if (self.date_to - self.date_from).days > 366:
            raise ValueError("Agent requests are limited to 366 days")
        return self

    def analytics_query(self) -> Query:
        return Query(
            self.date_from, self.date_to, self.region_id, self.branch_id,
            self.branch_type_id, self.resource_type_id, self.threshold_pct,
        )


class AgentAnswer(BaseModel):
    answer: str
    model: str
    source_counts: dict[str, int]
    truncated: dict[str, bool]
