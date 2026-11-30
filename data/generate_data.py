"""Генератор синтетических данных «Почта.Энерго». Все данные вымышленные.

  python data/generate_data.py            # только файлы в data/demo/
  python data/generate_data.py --load     # файлы + загрузка в БД из DATABASE_URL

Фиксированный seed и фиксированная дата отсчёта: результат всегда одинаковый.
ID начинаются с 1000. Повторная загрузка не меняет и не удаляет существующие записи.
"""
import argparse
import json
import math
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 2026
AS_OF = date(2026, 11, 28)
START_ID = 1000
BRANCHES, TASKS, MONTHS, USERS = 120, 500, 24, 20
DEMO_PASSWORD = "password123"

REGIONS = [("Москва", "Москва"), ("Санкт-Петербург", "Санкт-Петербург"),
           ("Нижегородская область", "Нижний Новгород"), ("Свердловская область", "Екатеринбург"),
           ("Новосибирская область", "Новосибирск")]
BRANCH_TYPES = ["Головное отделение", "Городское отделение", "Сельское отделение", "Пункт выдачи"]
RESOURCES = [("Электроэнергия", "кВт·ч", 6.8), ("Тепло", "Гкал", 2600.0),
             ("Холодная вода", "м³", 55.0), ("Горячая вода", "м³", 240.0), ("Газ", "м³", 8.5)]
EQUIPMENT_TYPES = ["Котёл", "Кондиционер", "Насос", "Электрощит", "Вентиляция"]
WORK_TYPES = [("Уборка", "weekly"), ("Техническое обслуживание", "monthly"),
              ("Поверка приборов учёта", "once"), ("Ремонт", "once")]


def month_start(offset: int) -> date:
    """Первое число месяца; offset=0 — за MONTHS месяцев до AS_OF."""
    total = AS_OF.year * 12 + AS_OF.month - 1 - MONTHS + offset
    return date(total // 12, total % 12 + 1, 1)


def consumption(rng, resource: str, area: float, visitors: int, month: int) -> float:
    winter = max(0.0, math.cos((month - 1) / 12 * 2 * math.pi))  # 1 в январе, 0 весной-осенью
    noise = rng.uniform(0.93, 1.07)
    if resource == "Электроэнергия":
        return area * 7 * (1 + 0.25 * winter) * noise + visitors * 0.08
    if resource == "Тепло":
        if month in (6, 7, 8):
            return 0.0  # отопительный сезон окончен
        return area * (0.006 + 0.019 * winter) * noise
    if resource == "Холодная вода":
        return (4 + visitors * 0.006) * noise
    if resource == "Горячая вода":
        return (2 + visitors * 0.003) * noise
    return area * (0.2 + 1.2 * winter) * noise  # газ


def generate() -> dict:
    rng = random.Random(SEED)
    ids = {}

    def add(table, **row):
        ids[table] = ids.get(table, START_ID - 1) + 1
        row = {"id": ids[table], **row}
        data.setdefault(table, []).append(row)
        return row

    data: dict = {}
    for name, _ in REGIONS:
        add("regions", name=name)
    for name in BRANCH_TYPES:
        add("branch_types", name=name)
    for name, unit, _ in RESOURCES:
        add("resource_types", name=name, unit=unit)
    for (name, _, price), res in zip(RESOURCES, data["resource_types"]):
        add("tariffs", resource_type_id=res["id"], price=price, valid_from="2024-01-01", valid_to=None)
    for name in EQUIPMENT_TYPES:
        add("equipment_types", name=name, description=None)
    work_codes = ["cleaning", "maintenance", "meter_verification", "repair"]
    for (name, periodicity), code in zip(WORK_TYPES, work_codes):
        add("work_types", name=name, code=code, description=None, default_periodicity=periodicity)
    for i in range(8):
        add("contractors", name=f"ООО «Демо-Сервис {i + 1}»", contact_person=f"Контакт {i + 1}",
            phone=f"+7 000 000-00-{i + 1:02d}", email=f"service{i + 1}@example.com")

    for i in range(BRANCHES):
        region_no = i % len(REGIONS)
        type_no = rng.choices(range(4), weights=[1, 5, 3, 2])[0]
        low, high = [(300, 600), (120, 300), (60, 150), (30, 80)][type_no]
        add("branches", index=f"{900000 + i}", name=f"Демо-отделение {i + 1}",
            region_id=data["regions"][region_no]["id"], city=REGIONS[region_no][1],
            address=f"ул. Вымышленная, д. {i + 1}", area=float(rng.randint(low, high)),
            floors=rng.randint(1, 2), branch_type_id=data["branch_types"][type_no]["id"],
            work_hours="09:00–18:00", responsible_person=f"Сотрудник {i + 1}")
    branches = data["branches"]

    # пользователи: 1 админ, 5 региональных, 5 руководителей, 5 сотрудников, 4 техника
    roles = ["admin"] + ["regional_manager"] * 5 + ["branch_head"] * 5 + ["employee"] * 5 + ["maintenance"] * 4
    for i, role in enumerate(roles[:USERS]):
        region_id = branch_id = None
        if role == "regional_manager":
            region_id = data["regions"][i - 1]["id"]
        elif role != "admin":
            branch = branches[(i - 6) % 5]
            region_id, branch_id = branch["region_id"], branch["id"]
        add("users", email=f"demo{START_ID + i}@post.ru", role=role,
            region_id=region_id, branch_id=branch_id)

    visitors = {}
    for b in branches:
        base = int(b["area"] * rng.uniform(5, 9))
        for m in range(MONTHS):
            when = month_start(m)
            count = int(base * (1.3 if when.month == 12 else 1.0) * rng.uniform(0.9, 1.1))
            visitors[b["id"], m] = count
            add("attendance", branch_id=b["id"], year=when.year, month=when.month, visitors_count=count)

    # счётчики: электричество, тепло, холодная вода везде; горячая вода и газ — не везде
    for n, b in enumerate(branches):
        for r, res in enumerate(data["resource_types"]):
            if (r == 3 and n % 2) or (r == 4 and n % 4):
                continue
            verified = AS_OF - timedelta(days=rng.randint(30, 1000))
            add("meters", serial_number=f"DEMO-{b['id']}-{r + 1}", branch_id=b["id"],
                resource_type_id=res["id"], install_date="2023-01-15",
                verification_date=verified.isoformat(),
                next_verification_date=(verified + timedelta(days=1460)).isoformat(),
                status="active", initial_reading=rng.randint(100, 5000))
    meters = data["meters"]
    resource_name = {r["id"]: r["name"] for r in data["resource_types"]}
    of_resource = lambda name: [m for m in meters if resource_name[m["resource_type_id"]] == name]

    # ---------- аномалии расхода и пропуски ----------
    anomalies, spikes, gaps = [], {}, set()

    def mark(category, kind, months, meter, description):
        anomalies.append({"id": len(anomalies) + 1, "category": category, "type": kind,
                          "branch_id": meter["branch_id"], "meter_id": meter["id"],
                          "months": [month_start(m).strftime("%Y-%m") for m in months],
                          "description": description})

    for meter in rng.sample(of_resource("Холодная вода"), 7):
        months = list(range(rng.randint(14, 20), MONTHS))[:3]
        for m in months:
            spikes[meter["id"], m] = ("mul", rng.uniform(3.5, 5.0))
        mark("consumption", "water_leak", months, meter, "Утечка воды: расход в 3,5–5 раз выше обычного")
    for meter in rng.sample(of_resource("Электроэнергия"), 7):
        first = rng.randint(14, 18)
        months = list(range(first, MONTHS))
        for step, m in enumerate(months):
            spikes[meter["id"], m] = ("mul", 1.6 + 0.1 * step)
        mark("consumption", "electricity_growth", months, meter, "Устойчивый рост электропотребления")
    summers = [m for m in range(MONTHS) if month_start(m).month in (6, 7, 8)]
    for meter in rng.sample(of_resource("Тепло"), 6):
        m = rng.choice(summers)
        spikes[meter["id"], m] = ("set", next(b for b in branches if b["id"] == meter["branch_id"])["area"] * 0.012)
        mark("consumption", "summer_heating", [m], meter, "Расход тепла летом")
    free = [m for m in meters if not any(k[0] == m["id"] for k in spikes)]
    for meter in rng.sample(free, 6):
        m = rng.randint(3, MONTHS - 3)
        gaps.add((meter["id"], m))
        mark("data_gap", "missing_reading", [m], meter,
             "Нет показания на конец месяца (это пропуск данных, а не перерасход)")

    # накопительные показания: значение на 1-е число, month_start(0) — стартовое
    areas = {b["id"]: b["area"] for b in branches}
    for meter in meters:
        total = float(meter["initial_reading"])
        add("meter_readings", meter_id=meter["id"], reading_date=month_start(0).isoformat(), value=round(total, 3))
        for m in range(MONTHS):
            used = consumption(rng, resource_name[meter["resource_type_id"]], areas[meter["branch_id"]],
                               visitors[meter["branch_id"], m], month_start(m).month)
            mode, amount = spikes.get((meter["id"], m), ("mul", 1.0))
            total += amount if mode == "set" else used * amount
            if (meter["id"], m) not in gaps:
                # округляется накопленный итог, поэтому ошибка не копится
                add("meter_readings", meter_id=meter["id"],
                    reading_date=month_start(m + 1).isoformat(), value=round(total, 3))

    # ---------- оборудование и работы ----------
    for b in branches:
        for k in range(rng.randint(1, 4)):
            type_no = rng.randrange(len(EQUIPMENT_TYPES))
            installed = AS_OF - timedelta(days=rng.randint(200, 2500))
            add("equipment", branch_id=b["id"], equipment_type_id=data["equipment_types"][type_no]["id"],
                name=f"{EQUIPMENT_TYPES[type_no]} №{k + 1}", inventory_number=f"DEMO-{b['id']}-{k + 1}",
                install_date=installed.isoformat(),
                status=rng.choices(["active", "repair", "reserve"], weights=[8, 1, 1])[0],
                responsible_person=b["responsible_person"],
                next_maintenance_date=(AS_OF + timedelta(days=rng.randint(1, 90))).isoformat())

    technicians = {u["branch_id"]: u["id"] for u in data["users"] if u["role"] == "maintenance"}
    admin_id = data["users"][0]["id"]
    overdue_numbers = set(range(10))  # ровно 10 просроченных работ
    for i in range(TASKS):
        b = rng.choice(branches)
        type_no = rng.randrange(len(WORK_TYPES))
        if i in overdue_numbers:
            planned = AS_OF - timedelta(days=rng.randint(3, 45))
            status = rng.choice(["planned", "in_progress"])
        elif i < 100:
            planned = AS_OF + timedelta(days=rng.randint(7, 60))
            status = "planned"
        else:
            planned = AS_OF - timedelta(days=rng.randint(10, 700))
            status = rng.choices(["done", "cancelled"], weights=[9, 1])[0]
        own_equipment = [e for e in data["equipment"] if e["branch_id"] == b["id"]]
        own_meters = [m for m in meters if m["branch_id"] == b["id"]]
        completed = min(planned + timedelta(days=rng.randint(0, 5)), AS_OF) if status == "done" else None
        cost = float(rng.randrange(1000, 30000, 500))
        task = add("maintenance_tasks", branch_id=b["id"], work_type_id=data["work_types"][type_no]["id"],
                   equipment_id=rng.choice(own_equipment)["id"] if type_no in (1, 3) else None,
                   meter_id=rng.choice(own_meters)["id"] if type_no == 2 else None,
                   title=f"{WORK_TYPES[type_no][0]}: {b['name']}", description=None,
                   planned_date=planned.isoformat(), status=status, periodicity="once",
                   responsible_user_id=technicians.get(b["id"]),
                   contractor_id=rng.choice(data["contractors"])["id"] if type_no else None,
                   planned_cost=cost,
                   actual_cost=round(cost * rng.uniform(0.9, 1.2), 2) if completed else None,
                   completed_date=completed.isoformat() if completed else None,
                   completed_by_id=(technicians.get(b["id"]) or admin_id) if completed else None,
                   comment=None)
        add("maintenance_history", task_id=task["id"], old_status=None, new_status="planned",
            changed_by_id=admin_id, comment="Работа создана")
        if status != "planned":
            add("maintenance_history", task_id=task["id"], old_status="planned", new_status=status,
                changed_by_id=task["completed_by_id"] or admin_id, comment=None)
        if i in overdue_numbers:
            anomalies.append({"id": len(anomalies) + 1, "category": "overdue", "type": "overdue_task",
                              "branch_id": b["id"], "task_id": task["id"],
                              "planned_date": planned.isoformat(),
                              "description": "Просроченная работа (не аномалия расхода)"})

    data["anomalies"] = anomalies
    return data


def write_files(data: dict, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for table, rows in data.items():
        # JSON, а не CSV: *.csv и *.xlsx в .gitignore
        lines = ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
        (out / f"{table}.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")


def load(data: dict, db) -> dict:
    """Добавляет отсутствующие записи одной транзакцией. Возвращает число добавленных по таблицам."""
    from sqlalchemy import Date, DateTime, func, select, text
    from datetime import datetime

    sys.path.insert(0, str(ROOT))
    from app.branches.models import Branch, BranchType, Region
    from app.core.security import get_password_hash
    from app.dictionaries.models import EquipmentType, WorkType
    from app.maintenance.models import Contractor, Equipment, MaintenanceHistory, MaintenanceTask
    from app.resources.models import Attendance, Meter, MeterReading, ResourceType, Tariff
    from app.users.models import User

    order = [("regions", Region), ("branch_types", BranchType), ("resource_types", ResourceType),
             ("tariffs", Tariff), ("equipment_types", EquipmentType), ("work_types", WorkType),
             ("contractors", Contractor), ("branches", Branch), ("users", User),
             ("attendance", Attendance), ("meters", Meter), ("meter_readings", MeterReading),
             ("equipment", Equipment), ("maintenance_tasks", MaintenanceTask),
             ("maintenance_history", MaintenanceHistory)]
    by_name = {"regions", "branch_types", "resource_types", "equipment_types", "work_types"}
    references = {"region_id": "regions", "branch_type_id": "branch_types",
                  "resource_type_id": "resource_types", "equipment_type_id": "equipment_types",
                  "work_type_id": "work_types"}
    remap = {name: {} for name in by_name}
    added = {}
    password_hash = get_password_hash(DEMO_PASSWORD)
    priced = {row[0] for row in db.execute(select(Tariff.resource_type_id))}

    # Если ID из демо уже занят реальной записью, не пропускаем молча:
    # иначе последующие FK могли бы привязаться к чужому объекту.
    identity_fields = {
        "regions": ("name",), "branch_types": ("name",), "resource_types": ("name",),
        "equipment_types": ("name",), "work_types": ("name", "code"),
        "contractors": ("name",), "branches": ("index",), "users": ("email",),
        "attendance": ("branch_id", "year", "month"),
        "meters": ("serial_number",), "meter_readings": ("meter_id", "reading_date"),
        "equipment": ("inventory_number",),
        "maintenance_tasks": ("branch_id", "work_type_id", "planned_date"),
        "maintenance_history": ("task_id", "old_status", "new_status"),
        "tariffs": ("resource_type_id", "valid_from"),
    }

    def identity_matches(existing_row, generated_row, model, fields):
        for field in fields:
            value = generated_row.get(field)
            column_type = model.__table__.columns[field].type
            if isinstance(value, str) and isinstance(column_type, DateTime):
                value = datetime.fromisoformat(value)
            elif isinstance(value, str) and isinstance(column_type, Date):
                value = date.fromisoformat(value)
            if getattr(existing_row, field) != value:
                return False
        return True


    try:
        for table, model in order:
            existing = {row[0] for row in db.execute(select(model.id))}
            names = ({n: i for i, n in db.execute(select(model.id, model.name))} if table in by_name else {})
            new_rows = []
            for source in data[table]:
                row = dict(source)
                for column, target in references.items():
                    if row.get(column) is not None:
                        row[column] = remap[target].get(row[column], row[column])
                if table in by_name and row["name"] in names:  # общий справочник: берём существующий
                    remap[table][source["id"]] = names[row["name"]]
                    continue
                if row["id"] in existing:
                    current = db.get(model, row["id"])
                    fields = identity_fields.get(table, ("id",))
                    if identity_matches(current, row, model, fields):
                        continue  # идемпотентный повтор: запись могла быть изменена после загрузки
                    raise ValueError(
                        f"Конфликт ID демо-данных: таблица {table}, id={row['id']} уже занят другой записью. "
                        "Загрузку отменяем, чтобы не связать FK с чужими объектами."
                    )
                if table == "tariffs" and row["resource_type_id"] in priced:
                    continue
                for column in model.__table__.columns:
                    value = row.get(column.name)
                    if isinstance(value, str) and isinstance(column.type, DateTime):
                        row[column.name] = datetime.fromisoformat(value)
                    elif isinstance(value, str) and isinstance(column.type, Date):
                        row[column.name] = date.fromisoformat(value)
                if table == "users":
                    row["hashed_password"] = password_hash
                new_rows.append(model(**row))
            db.add_all(new_rows)
            db.flush()
            added[table] = len(new_rows)

        if db.get_bind().dialect.name == "postgresql":
            # мы задали id вручную: сдвигаем счётчики, иначе следующая вставка из API упадёт
            for _, model in order:
                name = model.__tablename__
                top = db.execute(select(func.max(model.id))).scalar()
                if top:
                    db.execute(text("SELECT setval(pg_get_serial_sequence(:t, 'id'), :v)"),
                               {"t": name, "v": top})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return added


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--load", action="store_true", help="загрузить в БД (после alembic upgrade head)")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "demo")
    args = parser.parse_args()
    data = generate()
    write_files(data, args.out)
    print("Сгенерировано:", {table: len(rows) for table, rows in data.items()})
    if args.load:
        sys.path.insert(0, str(ROOT))
        from app.database.session import SessionLocal
        with SessionLocal() as db:
            print("Добавлено в БД:", load(data, db))


if __name__ == "__main__":
    main()
