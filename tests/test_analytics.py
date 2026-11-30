from datetime import date
from decimal import Decimal as D

import pytest

from app.analytics.models import Branch, Observation, Principal, Work
from app.analytics.service import Analytics, Forbidden, Query


def row(branch_id, year, month, amount, cost=None, attendance=100, quality="actual"):
    start = date(year, month, 1)
    end = date(year + (month == 12), month % 12 + 1, 1)
    return Observation(branch_id, 1, "kWh", start, end,
                       D(str(amount)) if amount is not None else None,
                       D(str(cost)) if cost is not None else None,
                       D("8") if cost is not None else None, attendance, quality)


@pytest.fixture
def dataset():
    branches = [Branch(1, "Центр", 1, 1, D("100"), "9-18"),
                Branch(2, "Сосед", 1, 1, D("100"), "9-18"),
                Branch(3, "Чужое", 2, 1, D("100"), "9-18")]
    observations = [row(1, 2025, 1, 900, 7200), row(1, 2025, 12, 900, 7200),
                    row(1, 2026, 1, 900, 7200), row(1, 2026, 12, 1200, 9600),
                    row(2, 2026, 12, 900, 7200), row(3, 2026, 12, 900, 7200)]
    works = [Work(1, 1, date(2026, 11, 20), "planned", "inspection"),
             Work(2, 3, date(2026, 11, 20), "planned", "inspection")]
    return branches, observations, works


def test_anomaly_savings_and_scope(dataset):
    a = Analytics(*dataset, Principal(10, "regional_manager", region_id=1))
    query = Query(date(2026, 12, 1), date(2026, 12, 31))
    alert = a.anomalies(query)["items"]
    assert len(alert) == 1
    assert alert[0]["baseline"] == "900.00"
    assert alert[0]["deviation_pct"] == "33.33"
    recommendation = a.recommendations(query)["items"][0]
    assert recommendation["potential_savings_rub"] == "2400.00"
    assert a.overview(query, today=date(2026, 12, 31))["overdue_work_count"] == 1


def test_unauthorized_region_and_branch_rejected(dataset):
    a = Analytics(*dataset, Principal(11, "employee", branch_id=1))
    query = Query(date(2026, 12, 1), date(2026, 12, 31))
    assert a.consumption(query)["total"] == 1
    with pytest.raises(Forbidden):
        a.consumption(Query(query.date_from, query.date_to, branch_id=2))
    with pytest.raises(Forbidden):
        a.overview(Query(query.date_from, query.date_to, region_id=2))


def test_missing_and_zero_denominators_are_null():
    branch = Branch(1, "Без данных", 1, 1, D("0"))
    observations = [row(1, 2026, 9, 10, attendance=0),
                    row(1, 2026, 10, None, attendance=None, quality="missing")]
    a = Analytics([branch], observations, [], Principal(1, "admin"))
    query = Query(date(2026, 9, 1), date(2026, 10, 31))
    items = a.consumption(query)["items"]
    assert all(r["per_m2"] is None and r["per_visitor"] is None for r in items)
    assert items[1]["consumption"] is None
    assert a.compare(query)["items"][0]["consumption"] is None
    assert a.anomalies(query, include_all=True)["total"] == 2


def test_previous_period_change_and_cost_completeness():
    b = Branch(1, "А", 1, 1, D("100"))
    a = Analytics([b], [row(1, 2026, 9, 100, 800), row(1, 2026, 10, 130)], [], Principal(1, "admin"))
    q = Query(date(2026, 10, 1), date(2026, 10, 31))
    assert a.consumption(q)["items"][0]["change_previous_pct"] == "30.00"
    assert a.overview(q)["cost_rub"] is None
    assert a.overview(q)["cost_rows_missing"] == 1


def test_peer_comparison_requires_similar_branches():
    branches = [Branch(i, str(i), 1, 1, D("100"), "9-18") for i in range(1, 5)]
    rows = [row(1, 2026, 10, 1300, 10400)] + [row(i, 2026, 10, 900, 7200) for i in range(2, 5)]
    a = Analytics(branches, rows, [], Principal(1, "admin"))
    q = Query(date(2026, 10, 1), date(2026, 10, 31))
    assert a.anomalies(q)["items"][0]["method"] == "peer_median"
    assert a.recommendations(q)["items"][0]["potential_savings_rub"] == "3200.00"
    assert a.anomalies(Query(q.date_from, q.date_to, branch_id=1))["total"] == 1


def test_missing_tariff_does_not_invent_savings(dataset):
    branches, observations, works = dataset
    current = observations[3]
    observations[3] = Observation(current.branch_id, current.resource_type_id, current.unit,
                                  current.period_start, current.period_end, current.consumption,
                                  None, None, current.attendance)
    a = Analytics(branches, observations, works, Principal(1, "admin"))
    q = Query(date(2026, 12, 1), date(2026, 12, 31))
    assert a.recommendations(q)["items"][0]["potential_savings_rub"] is None
    assert a.overview(q)["savings_unestimated_count"] == 1


def test_peer_baseline_cannot_use_other_region():
    branches = [Branch(1, "А", 1, 1, D("100"), "9-18")]
    branches += [Branch(i, str(i), 2, 1, D("100"), "9-18") for i in range(2, 5)]
    rows = [row(1, 2026, 10, 1300, 10400)] + [row(i, 2026, 10, 900, 7200) for i in range(2, 5)]
    a = Analytics(branches, rows, [], Principal(1, "admin"))
    q = Query(date(2026, 10, 1), date(2026, 10, 31))
    assert a.anomalies(q)["total"] == 0


def test_same_calendar_month_prevents_seasonal_false_alert():
    branch = Branch(1, "Demo", 1, 1, D("100"), "9-18")
    observations = [row(1, 2025, 3, 100), row(1, 2025, 4, 20),
                    row(1, 2025, 5, 10), row(1, 2026, 3, 105)]
    a = Analytics([branch], observations, [], Principal(1, "admin"))
    q = Query(date(2026, 3, 1), date(2026, 3, 31))
    result = a.anomalies(q, include_all=True)["items"][0]
    assert result["method"] == "own_same_month"
    assert result["baseline"] == "100.00"
    assert result["status"] == "normal"


def test_summer_heating_above_zero_baseline_is_alert():
    branch = Branch(1, "Demo", 1, 1, D("100"), "9-18")
    a = Analytics([branch], [row(1, 2025, 7, 0), row(1, 2026, 7, 5)], [],
                  Principal(1, "admin"))
    alert = a.anomalies(Query(date(2026, 7, 1), date(2026, 7, 31)))["items"][0]
    assert alert["baseline"] == "0.00"
    assert alert["difference"] == "5.00"
    assert alert["deviation_pct"] is None
