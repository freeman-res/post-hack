"""HTTP layer. The main backend supplies principal resolution and a data source."""

import os
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query as Param
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.users.models import User
from .source import load_analytics
from .service import Analytics, Forbidden, Query


router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def get_analytics(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Analytics:
    return load_analytics(db, user)


def get_query(
    date_from: date,
    date_to: date,
    region_id: int | None = None,
    branch_id: int | None = None,
    branch_type_id: int | None = None,
    resource_type_id: int | None = None,
    threshold_pct: Decimal = Param(default=Decimal(os.getenv("ANALYTICS_THRESHOLD_PCT", "30")), ge=0, le=1000),
) -> Query:
    if date_to < date_from:
        raise HTTPException(422, detail="date_to must be on or after date_from")
    return Query(date_from, date_to, region_id, branch_id, branch_type_id, resource_type_id, threshold_pct)


def execute(operation, analytics: Analytics, query: Query) -> dict:
    try:
        return operation(query)
    except Forbidden as exc:
        raise HTTPException(403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.get("/overview")
def overview(query: Query = Depends(get_query), analytics: Analytics = Depends(get_analytics)) -> dict:
    return execute(analytics.overview, analytics, query)


@router.get("/consumption")
def consumption(query: Query = Depends(get_query), analytics: Analytics = Depends(get_analytics)) -> dict:
    return execute(analytics.consumption, analytics, query)


@router.get("/compare")
def compare(query: Query = Depends(get_query), analytics: Analytics = Depends(get_analytics)) -> dict:
    return execute(analytics.compare, analytics, query)


@router.get("/anomalies")
def anomalies(include_all: bool = False, query: Query = Depends(get_query), analytics: Analytics = Depends(get_analytics)) -> dict:
    return execute(lambda q: analytics.anomalies(q, include_all=include_all), analytics, query)


@router.get("/recommendations")
def recommendations(query: Query = Depends(get_query), analytics: Analytics = Depends(get_analytics)) -> dict:
    return execute(analytics.recommendations, analytics, query)
