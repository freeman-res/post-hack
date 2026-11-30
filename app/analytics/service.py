"""Deterministic read-only calculations; no ORM or LLM dependency."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Iterable

from .models import Branch, Observation, Principal, Work


ZERO = Decimal("0")
HUNDRED = Decimal("100")


def number(value: Decimal | None, places: str = "0.01") -> str | None:
    return str(value.quantize(Decimal(places), rounding=ROUND_HALF_UP)) if value is not None else None


def change_pct(actual: Decimal | None, base: Decimal | None) -> str | None:
    if actual is None or base is None or base <= 0:
        return None
    return number((actual - base) / base * HUNDRED)


def season(month: int) -> str:
    if month in (12, 1, 2):
        return "winter"
    if month in (6, 7, 8):
        return "summer"
    return "shoulder"


@dataclass(frozen=True)
class Query:
    date_from: date
    date_to: date  # inclusive reporting date
    region_id: int | None = None
    branch_id: int | None = None
    branch_type_id: int | None = None
    resource_type_id: int | None = None
    threshold_pct: Decimal = Decimal("30")


class Forbidden(Exception):
    pass


class Analytics:
    def __init__(self, branches: Iterable[Branch], observations: Iterable[Observation], works: Iterable[Work], principal: Principal):
        self.branches = {b.id: b for b in branches}
        self.observations = list(observations)
        self.works = list(works)
        self.principal = principal

    def _accessible(self, branch: Branch) -> bool:
        p = self.principal
        if p.role == "admin":
            return True
        if p.role == "regional_manager":
            return p.region_id is not None and branch.region_id == p.region_id
        if p.role in ("employee", "branch_head"):
            return p.branch_id is not None and branch.id == p.branch_id
        if p.role == "maintenance":
            return branch.id in p.allowed_branch_ids
        return False

    def _branches(self, query: Query) -> dict[int, Branch]:
        if query.date_to < query.date_from:
            raise ValueError("date_to must be on or after date_from")
        if query.threshold_pct < 0:
            raise ValueError("threshold_pct must be non-negative")
        if query.branch_id is not None and (
            query.branch_id not in self.branches
            or not self._accessible(self.branches[query.branch_id])
        ):
            raise Forbidden("Branch is outside the user's access scope")
        if query.region_id is not None and not any(
            self._accessible(b) and b.region_id == query.region_id for b in self.branches.values()
        ):
            raise Forbidden("Region is outside the user's access scope")
        return {b.id: b for b in self.branches.values() if self._accessible(b)
                and (query.region_id is None or b.region_id == query.region_id)
                and (query.branch_id is None or b.id == query.branch_id)
                and (query.branch_type_id is None or b.branch_type_id == query.branch_type_id)}

    def _selected(self, query: Query) -> tuple[dict[int, Branch], list[Observation]]:
        branches = self._branches(query)
        rows = [o for o in self.observations if o.branch_id in branches
                and o.period_start >= query.date_from and o.period_end <= query.date_to + timedelta(days=1)
                and (query.resource_type_id is None or o.resource_type_id == query.resource_type_id)]
        return branches, rows

    def consumption(self, query: Query) -> dict:
        branches, rows = self._selected(query)
        result = []
        for o in sorted(rows, key=lambda x: (x.period_start, x.branch_id, x.resource_type_id)):
            b = branches[o.branch_id]
            usable = o.quality != "missing" and o.consumption is not None
            q = o.consumption if usable else None
            per_area = q / b.area_m2 if q is not None and b.area_m2 is not None and b.area_m2 > 0 else None
            per_visitor = q / Decimal(o.attendance) if q is not None and o.attendance is not None and o.attendance > 0 else None
            previous = next((p for p in self.observations if p.branch_id == o.branch_id
                             and p.resource_type_id == o.resource_type_id and p.unit == o.unit
                             and p.period_end == o.period_start and p.quality == "actual"), None)
            previous_year = next((p for p in self.observations if p.branch_id == o.branch_id
                                  and p.resource_type_id == o.resource_type_id and p.unit == o.unit
                                  and p.period_start.month == o.period_start.month
                                  and p.period_start.year == o.period_start.year - 1
                                  and (p.period_end - p.period_start).days == (o.period_end - o.period_start).days
                                  and p.quality == "actual"), None)
            result.append({"branch_id": b.id, "branch_name": b.name, "region_id": b.region_id,
                           "resource_type_id": o.resource_type_id, "unit": o.unit,
                           "period_start": o.period_start.isoformat(), "period_end": o.period_end.isoformat(),
                           "consumption": number(q), "cost_rub": number(o.cost_rub),
                           "per_m2": number(per_area, "0.0001"), "per_visitor": number(per_visitor, "0.0001"),
                           "attendance": o.attendance, "quality": o.quality,
                           "change_previous_pct": change_pct(q, previous.consumption if previous else None),
                           "change_year_pct": change_pct(q, previous_year.consumption if previous_year else None)})
        return {"items": result, "total": len(result)}

    def anomalies(self, query: Query, include_all: bool = False) -> dict:
        branches, rows = self._selected(query)
        peer_branches = {b.id: b for b in self.branches.values() if self._accessible(b)
                         and (query.region_id is None or b.region_id == query.region_id)}
        history = defaultdict(list)
        peer_history = defaultdict(list)
        for past in self.observations:
            branch = self.branches.get(past.branch_id)
            if branch is None or past.quality != "actual" or past.consumption is None:
                continue
            history[(past.branch_id, past.resource_type_id, past.unit)].append(past)
            if past.branch_id in peer_branches and branch.area_m2 is not None and branch.area_m2 > 0:
                peer_history[(branch.region_id, branch.branch_type_id, branch.opening_hours,
                              past.resource_type_id, past.unit, past.period_start, past.period_end)].append(
                    (past.branch_id, past.consumption / branch.area_m2))
        result = []
        for o in rows:
            b = branches[o.branch_id]
            if o.quality != "actual" or o.consumption is None or b.area_m2 is None or b.area_m2 <= 0:
                status, baseline, method, peer_base = "insufficient_data", None, None, None
            else:
                normalized = o.consumption / b.area_m2
                own = [p.consumption / b.area_m2 for p in history[(b.id, o.resource_type_id, o.unit)]
                       if p.period_end <= o.period_start
                       and (p.period_end - p.period_start).days == (o.period_end - o.period_start).days
                       and season(p.period_start.month) == season(o.period_start.month)]
                same_month = [p.consumption / b.area_m2 for p in history[(b.id, o.resource_type_id, o.unit)]
                              if p.period_end <= o.period_start
                              and p.period_start.month == o.period_start.month
                              and p.period_start.year < o.period_start.year]
                peers = [value for branch_id, value in peer_history[(
                    b.region_id, b.branch_type_id, b.opening_hours, o.resource_type_id,
                    o.unit, o.period_start, o.period_end)] if branch_id != b.id]
                own_base = (Decimal(median(same_month)) if same_month else
                            Decimal(median(own)) if len(own) >= 3 else None)
                peer_base = Decimal(median(peers)) if len(peers) >= 3 else None
                baseline = own_base if own_base is not None else peer_base
                method = ("own_same_month" if same_month else "own_seasonal_median" if own_base is not None
                          else "peer_median" if peer_base is not None else None)
                if baseline is None or baseline < 0:
                    status = "insufficient_data"
                elif baseline == 0:
                    status = "alert" if normalized > 0 else "normal"
                else:
                    status = ("alert" if (normalized - baseline) / baseline * HUNDRED >= query.threshold_pct
                              else "normal")
            if not include_all and status != "alert":
                continue
            actual = o.consumption / b.area_m2 if o.consumption is not None and b.area_m2 and b.area_m2 > 0 else None
            target = baseline * b.area_m2 if baseline is not None and b.area_m2 else None
            result.append({"branch_id": b.id, "branch_name": b.name, "resource_type_id": o.resource_type_id,
                           "unit": o.unit, "period_start": o.period_start.isoformat(), "period_end": o.period_end.isoformat(),
                           "status": status, "method": method, "attention": "high" if status == "alert" else "none",
                           "actual": number(o.consumption), "baseline": number(target),
                           "difference": number(o.consumption - target) if o.consumption is not None and target is not None else None,
                           "deviation_pct": change_pct(actual, baseline), "peer_baseline_per_m2": number(peer_base, "0.0001"),
                           "quality": o.quality})
        result.sort(key=lambda a: (a["period_start"], a["branch_id"], a["resource_type_id"]))
        return {"items": result, "total": len(result)}

    def recommendations(self, query: Query, alerts: list[dict] | None = None) -> dict:
        if alerts is None:
            alerts = self.anomalies(query)["items"]
        latest = {}
        for a in alerts:
            key = (a["branch_id"], a["resource_type_id"], a["unit"])
            if key not in latest or a["period_start"] > latest[key]["period_start"]:
                latest[key] = a
        result = []
        for a in latest.values():
            o = next(o for o in self.observations if o.branch_id == a["branch_id"]
                     and o.resource_type_id == a["resource_type_id"] and o.unit == a["unit"]
                     and o.period_start.isoformat() == a["period_start"])
            excess = max(ZERO, o.consumption - Decimal(a["baseline"])) if o.consumption is not None and a["baseline"] is not None else None
            saving = excess * o.tariff_rub_per_unit if excess is not None and o.tariff_rub_per_unit is not None else None
            related = [w for w in self.works if w.branch_id == a["branch_id"] and w.status not in ("done", "cancelled")]
            result.append({"branch_id": a["branch_id"], "resource_type_id": a["resource_type_id"],
                           "period_start": a["period_start"], "period_end": a["period_end"],
                           "possible_cause": "Повышенное потребление: причину необходимо проверить",
                           "action": "Проверить показания, режим работы и оборудование отделения",
                           "basis": {"actual": a["actual"], "target": a["baseline"], "unit": a["unit"],
                                     "comparison_method": a["method"], "related_open_work_ids": [w.id for w in related]},
                           "tariff_rub_per_unit": number(o.tariff_rub_per_unit, "0.0001"),
                           "potential_savings_rub": number(saving),
                           "assumption": "Оценка для указанного периода при достижении уровня сравнения; требуется проверка причины"})
        return {"items": result, "total": len(result)}

    def overview(self, query: Query, today: date | None = None,
                 recs: list[dict] | None = None, anomaly_count: int | None = None) -> dict:
        branches, rows = self._selected(query)
        costs = [o.cost_rub for o in rows if o.cost_rub is not None]
        if recs is None:
            recs = self.recommendations(query)["items"]
        if anomaly_count is None:
            anomaly_count = self.anomalies(query)["total"]
        savings = [Decimal(r["potential_savings_rub"]) for r in recs if r["potential_savings_rub"] is not None]
        as_of = today or date.today()
        overdue = sum(1 for w in self.works if w.branch_id in branches and w.due_date < as_of
                      and w.status not in ("done", "cancelled"))
        return {"branch_count": len(branches), "cost_rub": number(sum(costs, ZERO)) if costs else None,
                "cost_rows_missing": sum(o.cost_rub is None for o in rows),
                "anomaly_count": anomaly_count, "overdue_work_count": overdue,
                "potential_savings_rub": number(sum(savings, ZERO)) if savings else None,
                "savings_unestimated_count": sum(r["potential_savings_rub"] is None for r in recs)}

    def compare(self, query: Query) -> dict:
        branches, rows = self._selected(query)
        grouped = defaultdict(list)
        for o in rows:
            grouped[(o.branch_id, o.resource_type_id, o.unit)].append(o)
        result = []
        for (branch_id, resource_id, unit), values in sorted(grouped.items()):
            b = branches[branch_id]
            valid = [o.consumption for o in values if o.quality != "missing" and o.consumption is not None]
            costs = [o.cost_rub for o in values if o.cost_rub is not None]
            total = sum(valid, ZERO) if valid else None
            visitors = sum((o.attendance for o in values if o.attendance is not None), 0)
            full_attendance = all(o.attendance is not None for o in values)
            result.append({"branch_id": branch_id, "branch_name": b.name, "resource_type_id": resource_id,
                           "unit": unit, "consumption": number(total) if len(valid) == len(values) else None,
                           "cost_rub": number(sum(costs, ZERO)) if len(costs) == len(values) else None,
                           "per_m2": number(total / b.area_m2, "0.0001") if total is not None and len(valid) == len(values) and b.area_m2 and b.area_m2 > 0 else None,
                           "per_visitor": number(total / Decimal(visitors), "0.0001") if total is not None and len(valid) == len(values) and full_attendance and visitors > 0 else None,
                           "periods": len(values), "complete": len(valid) == len(values)})
        return {"items": result, "total": len(result)}
