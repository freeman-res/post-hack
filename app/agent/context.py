"""Bounded facts for the model; every calculation uses the caller's access scope."""

from decimal import Decimal, InvalidOperation

from app.analytics.service import Analytics, Query

MAX_ITEMS = 20


def _highest(items: list[dict], key: str) -> list[dict]:
    def score(item: dict) -> Decimal:
        try:
            return Decimal(str(item.get(key) or "0"))
        except InvalidOperation:
            return Decimal("0")

    return sorted(items, key=score, reverse=True)[:MAX_ITEMS]


def build_context(analytics: Analytics, query: Query) -> dict:
    """Never load ORM objects or execute model-provided SQL here."""
    anomalies = analytics.anomalies(query)["items"]
    recommendations = analytics.recommendations(query, alerts=anomalies)["items"]
    overview = analytics.overview(
        query, recs=recommendations, anomaly_count=len(anomalies),
    )
    comparison = analytics.compare(query)["items"]
    consumption = analytics.consumption(query)["items"]
    return {
        "period": {"date_from": query.date_from.isoformat(), "date_to": query.date_to.isoformat()},
        "filters": {
            "region_id": query.region_id, "branch_id": query.branch_id,
            "branch_type_id": query.branch_type_id,
            "resource_type_id": query.resource_type_id,
        },
        "overview": overview,
        "anomalies": _highest(anomalies, "deviation_pct"),
        "recommendations": _highest(recommendations, "potential_savings_rub"),
        "comparison": comparison[:MAX_ITEMS],
        "consumption": consumption[-MAX_ITEMS:],
        "source_counts": {
            "anomalies": len(anomalies), "recommendations": len(recommendations),
            "comparison": len(comparison), "consumption": len(consumption),
        },
        "truncated": {
            "anomalies": len(anomalies) > MAX_ITEMS,
            "recommendations": len(recommendations) > MAX_ITEMS,
            "comparison": len(comparison) > MAX_ITEMS,
            "consumption": len(consumption) > MAX_ITEMS,
        },
        "data_note": (
            "All records are synthetic demo data. Missing values mean insufficient data; "
            "recommendation savings are estimates, not measured outcomes. "
            "Lists may contain only a bounded sample; use source_counts for totals."
        ),
    }
