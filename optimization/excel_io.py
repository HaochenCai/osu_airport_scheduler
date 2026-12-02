"""Excel read/write interface for the operations ILP.

Sheet names and column headers are the data contract. Fill these sheets later;
empty optional sheets use the defaults documented in `_README`.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from schema import (
    AIR_KINDS,
    VALID_KINDS,
    ModelData,
    OperationType,
    Slot,
)


INPUT_COLUMNS = {
    "config": ("key", "value", "note"),
    "calendar": ("day_id", "day_name", "open_start", "open_end"),
    "aircraft": ("aircraft_id", "aircraft_type", "mu", "in_service"),
    "instructors": ("instructor_id", "name", "daily_slot_limit", "weekly_slot_limit"),
    "simulators": ("simulator_id", "name", "in_service"),
    "users": ("user_id", "name", "daily_slot_limit", "weekly_slot_limit"),
    "operation_types": (
        "operation_id",
        "name",
        "kind",
        "duration_slots",
        "weight",
        "requires_instructor",
        "requires_aircraft",
        "requires_simulator",
    ),
    "aircraft_capability": ("aircraft_id", "operation_id"),
    "instructor_capability": ("instructor_id", "operation_id"),
    "simulator_capability": ("simulator_id", "operation_id"),
    "demand": ("user_id", "operation_id", "max_count"),
    "weather": ("day_id", "start", "omega"),
    "planned_maintenance": ("aircraft_id", "day_id", "start", "end"),
    "availability_user": ("user_id", "day_id", "start", "end", "available"),
    "availability_instructor": ("instructor_id", "day_id", "start", "end", "available"),
    "availability_aircraft": ("aircraft_id", "day_id", "start", "end", "available"),
    "availability_simulator": ("simulator_id", "day_id", "start", "end", "available"),
}

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True)
NOTE_FILL = PatternFill("solid", fgColor="FFF2CC")
GANTT_FILLS = {
    "air_dual": PatternFill("solid", fgColor="2E75B6"),
    "air_solo": PatternFill("solid", fgColor="548235"),
    "sim": PatternFill("solid", fgColor="C65911"),
}
GANTT_FONT = Font(color="FFFFFF", bold=True, size=9)
GANTT_GRID = Border(
    left=Side(style="thin", color="D0D7E2"),
    right=Side(style="thin", color="D0D7E2"),
    top=Side(style="thin", color="D0D7E2"),
    bottom=Side(style="thin", color="D0D7E2"),
)


def _as_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _as_float(value: Any, default: float) -> float:
    if value is None or value == "":
        return default
    return float(value)


def _as_int(value: Any, default: int) -> int:
    if value is None or value == "":
        return default
    return int(value)


def _as_bool01(value: Any, default: bool) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n"}:
        return False
    return bool(int(value))


def _as_minutes(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.hour * 60 + value.minute
    if isinstance(value, dt.time):
        return value.hour * 60 + value.minute
    text = str(value).strip()
    if ":" not in text:
        raise ValueError(f"Time must be HH:MM, got {value!r}")
    hour, minute = text.split(":", 1)
    return int(hour) * 60 + int(minute)


def _header_map(ws: Worksheet) -> Dict[str, int]:
    headers = {}
    for cell in ws[1]:
        key = _as_str(cell.value)
        if key:
            headers[key] = cell.column
    return headers


def _iter_rows(ws: Worksheet) -> Iterable[Dict[str, Any]]:
    headers = _header_map(ws)
    if not headers:
        return
    for excel_row in ws.iter_rows(min_row=2, values_only=False):
        raw = {name: ws.cell(excel_row[0].row, col).value for name, col in headers.items()}
        if all(v is None or _as_str(v) == "" for v in raw.values()):
            continue
        yield raw


def _require_sheets(wb, required: Sequence[str]) -> None:
    missing = [name for name in required if name not in wb.sheetnames]
    if missing:
        raise ValueError(f"Excel is missing required sheets: {missing}")


def _config_map(ws: Worksheet) -> Dict[str, Any]:
    values: Dict[str, Any] = {}
    for row in _iter_rows(ws):
        key = _as_str(row.get("key"))
        if key:
            values[key] = row.get("value")
    return values


def _expand_windows(
    rows: Iterable[Dict[str, Any]],
    slots: List[Slot],
    id_field: str,
) -> Dict[Tuple[str, int], bool]:
    """If no rows, every (id, slot) stays unmarked so the caller can default to True."""
    marked: Dict[Tuple[str, int], bool] = {}
    by_day = defaultdict(list)
    for slot in slots:
        by_day[slot.day_id].append(slot)

    any_row = False
    for row in rows:
        any_row = True
        entity_id = _as_str(row[id_field])
        day_id = _as_str(row["day_id"])
        start = _as_minutes(row.get("start"))
        end = _as_minutes(row.get("end"))
        available = _as_bool01(row.get("available"), True)
        for slot in by_day.get(day_id, []):
            if start is not None and slot.end_min <= start:
                continue
            if end is not None and slot.start_min >= end:
                continue
            marked[(entity_id, slot.slot_id)] = available
    if not any_row:
        return {}
    return marked


def _lookup_available(
    marked: Dict[Tuple[str, int], bool],
    entity_id: str,
    slot_id: int,
    default: bool = True,
) -> bool:
    if not marked:
        return default
    if (entity_id, slot_id) in marked:
        return marked[(entity_id, slot_id)]
    return False


def load_model_data(path: Path) -> ModelData:
    return model_data_from_workbook(load_workbook(path, data_only=True))


def model_data_from_workbook(wb) -> ModelData:
    _require_sheets(
        wb,
        (
            "config",
            "calendar",
            "aircraft",
            "instructors",
            "simulators",
            "users",
            "operation_types",
        ),
    )
    notes: List[str] = []
    cfg = _config_map(wb["config"])
    slot_minutes = _as_int(cfg.get("slot_minutes"), 60)
    default_omega = _as_float(cfg.get("default_omega"), 1.0)
    default_mu = _as_float(cfg.get("default_mu"), 1.0)
    demand_mode = _as_str(cfg.get("demand_mode")) or "sheet"
    if demand_mode not in {"sheet", "unconstrained"}:
        raise ValueError("config.demand_mode must be 'sheet' or 'unconstrained'")
    time_limit_seconds = _as_int(cfg.get("time_limit_seconds"), 120)
    solver_name = _as_str(cfg.get("solver_name")) or "PULP_CBC_CMD"

    weather_by_day: Dict[str, float] = {}
    weather_by_slot_start: Dict[Tuple[str, int], float] = {}
    if "weather" in wb.sheetnames:
        for row in _iter_rows(wb["weather"]):
            day_id = _as_str(row.get("day_id"))
            start = _as_minutes(row.get("start"))
            omega = _as_float(row.get("omega"), default_omega)
            if start is None:
                weather_by_day[day_id] = omega
            else:
                weather_by_slot_start[(day_id, start)] = omega

    slots: List[Slot] = []
    slot_id = 0
    for row in _iter_rows(wb["calendar"]):
        day_id = _as_str(row["day_id"])
        open_start = _as_minutes(row["open_start"])
        open_end = _as_minutes(row["open_end"])
        if open_start is None or open_end is None or open_end <= open_start:
            raise ValueError(f"Invalid calendar window for day {day_id}")
        start = open_start
        while start + slot_minutes <= open_end:
            omega = weather_by_slot_start.get(
                (day_id, start),
                weather_by_day.get(day_id, default_omega),
            )
            slots.append(
                Slot(
                    slot_id=slot_id,
                    day_id=day_id,
                    start_min=start,
                    end_min=start + slot_minutes,
                    omega=float(omega),
                )
            )
            slot_id += 1
            start += slot_minutes
    if not slots:
        notes.append("calendar produced zero slots; objective will be 0.")

    aircraft, aircraft_type, mu = [], {}, {}
    for row in _iter_rows(wb["aircraft"]):
        if not _as_bool01(row.get("in_service"), True):
            continue
        aid = _as_str(row["aircraft_id"])
        aircraft.append(aid)
        aircraft_type[aid] = _as_str(row.get("aircraft_type")) or aid
        mu[aid] = _as_float(row.get("mu"), default_mu)

    instructors, instructor_name = [], {}
    alpha_instructor, beta_instructor = {}, {}
    n_slots = max(len(slots), 1)
    n_days = max(len({s.day_id for s in slots}), 1)
    for row in _iter_rows(wb["instructors"]):
        iid = _as_str(row["instructor_id"])
        instructors.append(iid)
        instructor_name[iid] = _as_str(row.get("name")) or iid
        alpha_instructor[iid] = _as_int(row.get("daily_slot_limit"), n_slots)
        beta_instructor[iid] = _as_int(row.get("weekly_slot_limit"), n_slots)

    simulators, simulator_name = [], {}
    for row in _iter_rows(wb["simulators"]):
        if not _as_bool01(row.get("in_service"), True):
            continue
        sid = _as_str(row["simulator_id"])
        simulators.append(sid)
        simulator_name[sid] = _as_str(row.get("name")) or sid

    users, user_name = [], {}
    alpha_user, beta_user = {}, {}
    for row in _iter_rows(wb["users"]):
        uid = _as_str(row["user_id"])
        users.append(uid)
        user_name[uid] = _as_str(row.get("name")) or uid
        alpha_user[uid] = _as_int(row.get("daily_slot_limit"), n_slots)
        beta_user[uid] = _as_int(row.get("weekly_slot_limit"), n_slots)

    operations: List[OperationType] = []
    for row in _iter_rows(wb["operation_types"]):
        kind = _as_str(row["kind"]).lower()
        if kind not in VALID_KINDS:
            raise ValueError(f"operation kind must be one of {sorted(VALID_KINDS)}, got {kind}")
        requires_instructor = _as_bool01(row.get("requires_instructor"), kind != "air_solo")
        requires_aircraft = _as_bool01(row.get("requires_aircraft"), kind in AIR_KINDS)
        requires_simulator = _as_bool01(row.get("requires_simulator"), kind == "sim")
        operations.append(
            OperationType(
                operation_id=_as_str(row["operation_id"]),
                name=_as_str(row.get("name")) or _as_str(row["operation_id"]),
                kind=kind,
                duration_slots=_as_int(row.get("duration_slots"), 1),
                weight=_as_float(row.get("weight"), 1.0),
                requires_instructor=requires_instructor,
                requires_aircraft=requires_aircraft,
                requires_simulator=requires_simulator,
            )
        )

    def _capability(sheet_name: str, id_field: str, universe: List[str]) -> Dict[str, Set[str]]:
        cap: Dict[str, Set[str]] = {eid: set() for eid in universe}
        if sheet_name not in wb.sheetnames:
            for eid in universe:
                cap[eid] = {op.operation_id for op in operations}
            return cap
        rows = list(_iter_rows(wb[sheet_name]))
        if not rows:
            for eid in universe:
                cap[eid] = {op.operation_id for op in operations}
            notes.append(f"{sheet_name} is empty; every resource can do every operation type.")
            return cap
        for row in rows:
            cap.setdefault(_as_str(row[id_field]), set()).add(_as_str(row["operation_id"]))
        return cap

    instructor_capability = _capability("instructor_capability", "instructor_id", instructors)
    aircraft_capability = _capability("aircraft_capability", "aircraft_id", aircraft)
    simulator_capability = _capability("simulator_capability", "simulator_id", simulators)

    demand: Dict[Tuple[str, str], int] = {}
    demand_rows = list(_iter_rows(wb["demand"])) if "demand" in wb.sheetnames else []
    if demand_mode == "unconstrained":
        for uid in users:
            for op in operations:
                demand[(uid, op.operation_id)] = n_slots
        if demand_rows:
            notes.append("demand_mode=unconstrained; demand sheet is ignored.")
    else:
        for row in demand_rows:
            demand[(_as_str(row["user_id"]), _as_str(row["operation_id"]))] = _as_int(
                row.get("max_count"), 0
            )
        if users and operations and not demand:
            notes.append("demand sheet is empty; objective will be 0 unless demand_mode=unconstrained.")

    mx_rows = list(_iter_rows(wb["planned_maintenance"])) if "planned_maintenance" in wb.sheetnames else []
    aircraft_mx: Dict[Tuple[str, int], bool] = {}
    by_day = defaultdict(list)
    for slot in slots:
        by_day[slot.day_id].append(slot)
    for row in mx_rows:
        aid = _as_str(row["aircraft_id"])
        day_id = _as_str(row["day_id"])
        start = _as_minutes(row.get("start"))
        end = _as_minutes(row.get("end"))
        for slot in by_day.get(day_id, []):
            if start is not None and slot.end_min <= start:
                continue
            if end is not None and slot.start_min >= end:
                continue
            aircraft_mx[(aid, slot.slot_id)] = True

    user_windows = (
        _expand_windows(_iter_rows(wb["availability_user"]), slots, "user_id")
        if "availability_user" in wb.sheetnames
        else {}
    )
    instructor_windows = (
        _expand_windows(_iter_rows(wb["availability_instructor"]), slots, "instructor_id")
        if "availability_instructor" in wb.sheetnames
        else {}
    )
    aircraft_windows = (
        _expand_windows(_iter_rows(wb["availability_aircraft"]), slots, "aircraft_id")
        if "availability_aircraft" in wb.sheetnames
        else {}
    )
    simulator_windows = (
        _expand_windows(_iter_rows(wb["availability_simulator"]), slots, "simulator_id")
        if "availability_simulator" in wb.sheetnames
        else {}
    )

    user_available = {
        (uid, slot.slot_id): _lookup_available(user_windows, uid, slot.slot_id)
        for uid in users
        for slot in slots
    }
    instructor_available = {
        (iid, slot.slot_id): _lookup_available(instructor_windows, iid, slot.slot_id)
        for iid in instructors
        for slot in slots
    }
    aircraft_available = {}
    for aid in aircraft:
        for slot in slots:
            if aircraft_mx.get((aid, slot.slot_id)):
                aircraft_available[(aid, slot.slot_id)] = False
            else:
                aircraft_available[(aid, slot.slot_id)] = _lookup_available(
                    aircraft_windows, aid, slot.slot_id
                )
    simulator_available = {
        (sid, slot.slot_id): _lookup_available(simulator_windows, sid, slot.slot_id)
        for sid in simulators
        for slot in slots
    }

    if not users:
        notes.append("users sheet is empty; no demand entities exist.")
    if not aircraft and any(op.requires_aircraft for op in operations):
        notes.append("no in-service aircraft; air operations cannot be scheduled.")
    if not instructors and any(op.requires_instructor for op in operations):
        notes.append("no instructors; dual/sim operations cannot be scheduled.")
    if not simulators and any(op.requires_simulator for op in operations):
        notes.append("no in-service simulators; sim operations cannot be scheduled.")

    return ModelData(
        slot_minutes=slot_minutes,
        demand_mode=demand_mode,
        time_limit_seconds=time_limit_seconds,
        solver_name=solver_name,
        slots=slots,
        users=users,
        user_name=user_name,
        aircraft=aircraft,
        aircraft_type=aircraft_type,
        instructors=instructors,
        instructor_name=instructor_name,
        simulators=simulators,
        simulator_name=simulator_name,
        operations=operations,
        mu=mu,
        alpha_user=alpha_user,
        beta_user=beta_user,
        alpha_instructor=alpha_instructor,
        beta_instructor=beta_instructor,
        demand=demand,
        instructor_capability=instructor_capability,
        aircraft_capability=aircraft_capability,
        simulator_capability=simulator_capability,
        user_available=user_available,
        instructor_available=instructor_available,
        aircraft_available=aircraft_available,
        simulator_available=simulator_available,
        notes=notes,
    )


def _style_header(ws: Worksheet) -> None:
    for cell in ws[1]:
        if cell.value:
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center")


def _autosize(ws: Worksheet, min_width: int = 14, max_width: int = 42) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        width = min_width
        for cell in col:
            if cell.value is not None:
                width = max(width, min(max_width, len(str(cell.value)) + 2))
        ws.column_dimensions[letter].width = width


def _write_sheet(wb: Workbook, name: str, headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> Worksheet:
    ws = wb.create_sheet(name)
    ws.append(list(headers))
    for row in rows:
        ws.append(list(row))
    _style_header(ws)
    _autosize(ws)
    return ws


def workbook_from_tables(tables: Dict[str, List[Dict[str, Any]]]) -> Workbook:
    """Build the Excel data contract from the UI's sheet rows."""
    wb = Workbook()
    wb.remove(wb.active)
    for name, columns in INPUT_COLUMNS.items():
        rows = []
        for record in tables.get(name, []):
            if not any(_as_str(record.get(column)) for column in columns):
                continue
            rows.append(tuple(record.get(column, "") for column in columns))
        _write_sheet(wb, name, columns, rows)
    return wb


def write_input_template(path: Path) -> Path:
    """Create an empty-but-typed workbook. No operational data is filled."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    readme = wb.create_sheet("_README")
    readme["A1"] = "OSU Airport operations ILP — Excel data interface"
    readme["A1"].font = Font(bold=True, size=14)
    lines = [
        "Leave data rows blank until OSU Airport exports are ready. Headers must stay unchanged.",
        "Required sheets: config, calendar, aircraft, instructors, simulators, users, operation_types.",
        "Optional sheets: capability, demand, weather, planned_maintenance, availability_*.",
        "config.demand_mode = sheet | unconstrained. Use unconstrained to compute a resource-only upper bound.",
        "config.default_omega / default_mu are weather and unplanned-maintenance parameters (not decision variables).",
        "weather.omega is per day (leave start blank) or per day+start. omega=0 blocks air starts in that slot.",
        "kind must be air_dual, air_solo, or sim.",
        "Times use HH:MM. Slot grid is generated from calendar.open_start/open_end and config.slot_minutes.",
        "Empty capability sheets mean every resource can perform every operation type.",
        "Empty availability sheets mean available during all calendar open slots, except planned_maintenance.",
        "This model maximizes completed operations. It does not encode syllabus progress.",
    ]
    for i, line in enumerate(lines, start=3):
        readme[f"A{i}"] = line
        readme[f"A{i}"].fill = NOTE_FILL
    readme.column_dimensions["A"].width = 120

    _write_sheet(
        wb,
        "config",
        ("key", "value", "note"),
        (
            ("slot_minutes", 60, "Length of one slot in minutes"),
            ("default_omega", 1.0, "Default flyable fraction for air slots; 1 = ideal weather"),
            ("default_mu", 1.0, "Default aircraft availability after unplanned MX; 1 = none"),
            ("demand_mode", "unconstrained", "sheet or unconstrained"),
            ("time_limit_seconds", 120, "Solver time limit"),
            ("solver_name", "PULP_CBC_CMD", "PuLP solver name"),
        ),
    )
    _write_sheet(
        wb,
        "calendar",
        ("day_id", "day_name", "open_start", "open_end"),
        (),
    )
    _write_sheet(
        wb,
        "aircraft",
        ("aircraft_id", "aircraft_type", "mu", "in_service"),
        (),
    )
    _write_sheet(
        wb,
        "instructors",
        ("instructor_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        (),
    )
    _write_sheet(
        wb,
        "simulators",
        ("simulator_id", "name", "in_service"),
        (),
    )
    _write_sheet(
        wb,
        "users",
        ("user_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        (),
    )
    _write_sheet(
        wb,
        "operation_types",
        (
            "operation_id",
            "name",
            "kind",
            "duration_slots",
            "weight",
            "requires_instructor",
            "requires_aircraft",
            "requires_simulator",
        ),
        (),
    )
    _write_sheet(wb, "aircraft_capability", ("aircraft_id", "operation_id"), ())
    _write_sheet(wb, "instructor_capability", ("instructor_id", "operation_id"), ())
    _write_sheet(wb, "simulator_capability", ("simulator_id", "operation_id"), ())
    _write_sheet(wb, "demand", ("user_id", "operation_id", "max_count"), ())
    _write_sheet(wb, "weather", ("day_id", "start", "omega"), ())
    _write_sheet(wb, "planned_maintenance", ("aircraft_id", "day_id", "start", "end"), ())
    _write_sheet(wb, "availability_user", ("user_id", "day_id", "start", "end", "available"), ())
    _write_sheet(
        wb,
        "availability_instructor",
        ("instructor_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_aircraft",
        ("aircraft_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_simulator",
        ("simulator_id", "day_id", "start", "end", "available"),
        (),
    )
    wb.save(path)
    return path


def write_smoke_input(path: Path) -> Path:
    """Three-day instance: two aircraft, two instructors, six users, a 2-hour dual.

    D2 12:00 is not flyable. D3 is half flyable. AC1 is in maintenance on D1
    morning and has mu = 0.5. AC3 is out of service. CFI2 cannot teach sim and
    is off on D3. U6 can book on D1 only.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    readme = wb.create_sheet("_README")
    readme["A1"] = "Smoke instance — three days, 24 slots"
    readme["A1"].font = Font(bold=True, size=14)
    lines = [
        "D1–D3, 08:00–16:00, 60-minute slots (24 slots).",
        "dual occupies 2 slots. solo and sim occupy 1.",
        "AC1 mu=0.5 and is in planned maintenance D1 08:00–10:00. AC2 mu=0.75. AC3 is out of service.",
        "D2 12:00 has omega=0, so no air operation may start then. D3 has omega=0.5.",
        "CFI1 can teach dual and sim. CFI2 can teach dual only, and is unavailable on D3.",
        "U6 is available on D1 only, with a daily cap of 2 slots.",
    ]
    for i, line in enumerate(lines, start=3):
        readme[f"A{i}"] = line
        readme[f"A{i}"].fill = NOTE_FILL
    readme.column_dimensions["A"].width = 110

    days = ("D1", "D2", "D3")
    _write_sheet(
        wb,
        "config",
        ("key", "value", "note"),
        (
            ("slot_minutes", 60, "Length of one slot in minutes"),
            ("default_omega", 1.0, "Used where weather has no row"),
            ("default_mu", 1.0, "Used where aircraft.mu is blank"),
            ("demand_mode", "sheet", "Honor the demand sheet"),
            ("time_limit_seconds", 60, "Solver time limit"),
            ("solver_name", "PULP_CBC_CMD", "PuLP solver name"),
        ),
    )
    _write_sheet(
        wb,
        "calendar",
        ("day_id", "day_name", "open_start", "open_end"),
        tuple((day, f"Day {index}", "08:00", "16:00") for index, day in enumerate(days, start=1)),
    )
    _write_sheet(
        wb,
        "aircraft",
        ("aircraft_id", "aircraft_type", "mu", "in_service"),
        (
            ("AC1", "C172", 0.5, 1),
            ("AC2", "PA-28", 0.75, 1),
            ("AC3", "C172", 1.0, 0),
        ),
    )
    _write_sheet(
        wb,
        "instructors",
        ("instructor_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        (
            ("CFI1", "Instructor 1", 6, 14),
            ("CFI2", "Instructor 2", 4, 8),
        ),
    )
    _write_sheet(
        wb,
        "simulators",
        ("simulator_id", "name", "in_service"),
        (("SIM1", "Frasca", 1),),
    )
    _write_sheet(
        wb,
        "users",
        ("user_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        tuple(
            (f"U{index}", f"User {index}", 2 if index == 6 else 4, 2 if index == 6 else 8)
            for index in range(1, 7)
        ),
    )
    _write_sheet(
        wb,
        "operation_types",
        (
            "operation_id",
            "name",
            "kind",
            "duration_slots",
            "weight",
            "requires_instructor",
            "requires_aircraft",
            "requires_simulator",
        ),
        (
            ("dual", "Dual flight", "air_dual", 2, 1, 1, 1, 0),
            ("solo", "Solo flight", "air_solo", 1, 1, 0, 1, 0),
            ("sim", "Simulator", "sim", 1, 1, 1, 0, 1),
        ),
    )
    _write_sheet(
        wb,
        "aircraft_capability",
        ("aircraft_id", "operation_id"),
        (
            ("AC1", "dual"),
            ("AC1", "solo"),
            ("AC2", "dual"),
            ("AC2", "solo"),
        ),
    )
    _write_sheet(
        wb,
        "instructor_capability",
        ("instructor_id", "operation_id"),
        (
            ("CFI1", "dual"),
            ("CFI1", "sim"),
            ("CFI2", "dual"),
        ),
    )
    _write_sheet(
        wb,
        "simulator_capability",
        ("simulator_id", "operation_id"),
        (("SIM1", "sim"),),
    )
    _write_sheet(
        wb,
        "demand",
        ("user_id", "operation_id", "max_count"),
        (
            ("U1", "dual", 2),
            ("U1", "solo", 1),
            ("U1", "sim", 1),
            ("U2", "dual", 2),
            ("U2", "solo", 1),
            ("U2", "sim", 1),
            ("U3", "dual", 1),
            ("U3", "solo", 2),
            ("U3", "sim", 1),
            ("U4", "dual", 1),
            ("U4", "solo", 2),
            ("U5", "dual", 1),
            ("U5", "solo", 1),
            ("U5", "sim", 2),
            ("U6", "dual", 1),
            ("U6", "solo", 1),
            ("U6", "sim", 1),
        ),
    )
    _write_sheet(
        wb,
        "weather",
        ("day_id", "start", "omega"),
        (
            ("D2", "12:00", 0),
            ("D3", "", 0.5),
        ),
    )
    _write_sheet(
        wb,
        "planned_maintenance",
        ("aircraft_id", "day_id", "start", "end"),
        (("AC1", "D1", "08:00", "10:00"),),
    )
    user_availability = []
    for index in range(1, 7):
        for day in days:
            available = 0 if index == 6 and day != "D1" else 1
            user_availability.append((f"U{index}", day, "08:00", "16:00", available))
    instructor_availability = []
    for instructor_id in ("CFI1", "CFI2"):
        for day in days:
            available = 0 if instructor_id == "CFI2" and day == "D3" else 1
            instructor_availability.append((instructor_id, day, "08:00", "16:00", available))
    _write_sheet(
        wb,
        "availability_user",
        ("user_id", "day_id", "start", "end", "available"),
        tuple(user_availability),
    )
    _write_sheet(
        wb,
        "availability_instructor",
        ("instructor_id", "day_id", "start", "end", "available"),
        tuple(instructor_availability),
    )
    _write_sheet(
        wb,
        "availability_aircraft",
        ("aircraft_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_simulator",
        ("simulator_id", "day_id", "start", "end", "available"),
        (),
    )
    wb.save(path)
    return path


def write_add_user_input(path: Path) -> Path:
    """Small example plus U7, who can be scheduled, and U8, who is a name only."""
    write_smoke_input(path)
    wb = load_workbook(path)
    wb["users"].append(("U7", "User 7", 4, 8))
    wb["users"].append(("U8", "User 8", 4, 8))
    wb["demand"].append(("U7", "dual", 1))
    wb["demand"].append(("U7", "solo", 1))
    wb["demand"].append(("U7", "sim", 1))
    for day in ("D1", "D2", "D3"):
        wb["availability_user"].append(("U7", day, "08:00", "16:00", 1))
    wb["_README"]["A1"] = "Small example plus U7 and U8"
    wb["_README"]["A9"] = "U7 has demand and availability. U8 is a name only, so U8 cannot be scheduled."
    wb.save(path)
    return path


def write_clear_weather_input(path: Path) -> Path:
    """Small example with the D2 12:00 weather block removed."""
    write_smoke_input(path)
    wb = load_workbook(path)
    weather = wb["weather"]
    for row in range(weather.max_row, 1, -1):
        if _as_str(weather.cell(row, 1).value) == "D2" and _as_str(weather.cell(row, 2).value) == "12:00":
            weather.delete_rows(row)
    wb["_README"]["A1"] = "Small example with D2 12:00 flyable"
    wb["_README"]["A9"] = "The only change from the small example is that D2 12:00 can start an air operation. The objective stays 21."
    wb.save(path)
    return path


def write_demo_input(path: Path) -> Path:
    """One-week example for the input screen.

    Five weekdays, four aircraft, four instructors, two simulators, and twelve
    users. Every listed person has demand and an availability row, so adding
    them to the roster is not required to make them schedulable.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    days = (
        ("D1", "Monday"),
        ("D2", "Tuesday"),
        ("D3", "Wednesday"),
        ("D4", "Thursday"),
        ("D5", "Friday"),
    )
    day_ids = tuple(day_id for day_id, _name in days)

    readme = wb.create_sheet("_README")
    readme["A1"] = "Demo instance — five weekdays, 40 slots"
    readme["A1"].font = Font(bold=True, size=14)
    lines = [
        "Monday–Friday, 08:00–16:00, 60-minute slots.",
        "Four in-service aircraft, four instructors, two simulators, twelve users.",
        "AC5 is out of service. AC1 is in maintenance Monday 08:00–10:00. AC3 is in maintenance Thursday afternoon.",
        "Wednesday 13:00 is not flyable. Friday has omega = 0.7.",
        "CFI4 teaches dual only and is off on Friday. U12 can book Monday and Tuesday only.",
        "Every user and instructor listed here has availability rows, so none are silently unavailable.",
    ]
    for i, line in enumerate(lines, start=3):
        readme[f"A{i}"] = line
        readme[f"A{i}"].fill = NOTE_FILL
    readme.column_dimensions["A"].width = 120

    _write_sheet(
        wb,
        "config",
        ("key", "value", "note"),
        (
            ("slot_minutes", 60, "Length of one slot in minutes"),
            ("default_omega", 1.0, "Used where weather has no row"),
            ("default_mu", 1.0, "Used where aircraft.mu is blank"),
            ("demand_mode", "sheet", "Honor the demand sheet"),
            ("time_limit_seconds", 120, "Solver time limit"),
            ("solver_name", "PULP_CBC_CMD", "PuLP solver name"),
        ),
    )
    _write_sheet(
        wb,
        "calendar",
        ("day_id", "day_name", "open_start", "open_end"),
        tuple((day_id, name, "08:00", "16:00") for day_id, name in days),
    )
    _write_sheet(
        wb,
        "aircraft",
        ("aircraft_id", "aircraft_type", "mu", "in_service"),
        (
            ("AC1", "C172", 0.85, 1),
            ("AC2", "C172", 0.90, 1),
            ("AC3", "PA-28", 1.0, 1),
            ("AC4", "C172", 0.80, 1),
            ("AC5", "PA-28", 1.0, 0),
        ),
    )
    _write_sheet(
        wb,
        "instructors",
        ("instructor_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        (
            ("CFI1", "Instructor 1", 6, 24),
            ("CFI2", "Instructor 2", 6, 24),
            ("CFI3", "Instructor 3", 5, 20),
            ("CFI4", "Instructor 4", 4, 16),
        ),
    )
    _write_sheet(
        wb,
        "simulators",
        ("simulator_id", "name", "in_service"),
        (
            ("SIM1", "Frasca", 1),
            ("SIM2", "Redbird", 1),
        ),
    )
    _write_sheet(
        wb,
        "users",
        ("user_id", "name", "daily_slot_limit", "weekly_slot_limit"),
        tuple((f"U{index}", f"User {index}", 4, 10) for index in range(1, 13)),
    )
    _write_sheet(
        wb,
        "operation_types",
        (
            "operation_id",
            "name",
            "kind",
            "duration_slots",
            "weight",
            "requires_instructor",
            "requires_aircraft",
            "requires_simulator",
        ),
        (
            ("dual", "Dual flight", "air_dual", 2, 1, 1, 1, 0),
            ("solo", "Solo flight", "air_solo", 1, 1, 0, 1, 0),
            ("sim", "Simulator", "sim", 1, 1, 1, 0, 1),
        ),
    )
    _write_sheet(
        wb,
        "aircraft_capability",
        ("aircraft_id", "operation_id"),
        tuple((f"AC{index}", operation_id) for index in range(1, 5) for operation_id in ("dual", "solo")),
    )
    _write_sheet(
        wb,
        "instructor_capability",
        ("instructor_id", "operation_id"),
        (
            ("CFI1", "dual"),
            ("CFI1", "sim"),
            ("CFI2", "dual"),
            ("CFI2", "sim"),
            ("CFI3", "dual"),
            ("CFI3", "sim"),
            ("CFI4", "dual"),
        ),
    )
    _write_sheet(
        wb,
        "simulator_capability",
        ("simulator_id", "operation_id"),
        (
            ("SIM1", "sim"),
            ("SIM2", "sim"),
        ),
    )
    demand = []
    for index in range(1, 9):
        demand.extend(
            (
                (f"U{index}", "dual", 1),
                (f"U{index}", "solo", 1),
                (f"U{index}", "sim", 1),
            )
        )
    demand.extend(
        (
            ("U9", "solo", 2),
            ("U10", "solo", 2),
            ("U11", "dual", 1),
            ("U11", "sim", 1),
            ("U12", "dual", 1),
            ("U12", "sim", 1),
        )
    )
    _write_sheet(wb, "demand", ("user_id", "operation_id", "max_count"), tuple(demand))
    _write_sheet(
        wb,
        "weather",
        ("day_id", "start", "omega"),
        (
            ("D3", "13:00", 0),
            ("D5", "", 0.7),
        ),
    )
    _write_sheet(
        wb,
        "planned_maintenance",
        ("aircraft_id", "day_id", "start", "end"),
        (
            ("AC1", "D1", "08:00", "10:00"),
            ("AC3", "D4", "12:00", "16:00"),
        ),
    )
    user_availability = []
    for index in range(1, 13):
        for day_id in day_ids:
            available = 0 if index == 12 and day_id not in {"D1", "D2"} else 1
            user_availability.append((f"U{index}", day_id, "08:00", "16:00", available))
    instructor_availability = []
    for instructor_id in ("CFI1", "CFI2", "CFI3", "CFI4"):
        for day_id in day_ids:
            available = 0 if instructor_id == "CFI4" and day_id == "D5" else 1
            instructor_availability.append((instructor_id, day_id, "08:00", "16:00", available))
    _write_sheet(
        wb,
        "availability_user",
        ("user_id", "day_id", "start", "end", "available"),
        tuple(user_availability),
    )
    _write_sheet(
        wb,
        "availability_instructor",
        ("instructor_id", "day_id", "start", "end", "available"),
        tuple(instructor_availability),
    )
    _write_sheet(
        wb,
        "availability_aircraft",
        ("aircraft_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_simulator",
        ("simulator_id", "day_id", "start", "end", "available"),
        (),
    )
    wb.save(path)
    return path


def write_airport_input(path: Path) -> Path:
    """OSU Airport roster and dispatch hours. Staff fill instructors, users, and demand."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)

    readme = wb.create_sheet("_README")
    readme["A1"] = "OSU Airport — current fleet and dispatch hours"
    readme["A1"].font = Font(bold=True, size=14)
    lines = [
        "Monday–Thursday 07:00–24:00, Friday–Saturday 07:00–21:00, Sunday 08:30–17:00.",
        "Every booking is 2 hours, so dual, solo, and sim each last 2 slots.",
        "All 23 aircraft stay on the roster. Eight tails are in planned maintenance all week.",
        "N140SU and N350SU are day-only: unavailable Monday–Thursday 21:00–24:00.",
        "Instructors, users, demand, and weather are blank for staff to fill.",
        "mu is blank and uses default_mu. TAA and Part 61 limits are not in this model.",
    ]
    for i, line in enumerate(lines, start=3):
        readme[f"A{i}"] = line
        readme[f"A{i}"].fill = NOTE_FILL
    readme.column_dimensions["A"].width = 110

    days = (
        ("D1", "Monday", "07:00", "24:00"),
        ("D2", "Tuesday", "07:00", "24:00"),
        ("D3", "Wednesday", "07:00", "24:00"),
        ("D4", "Thursday", "07:00", "24:00"),
        ("D5", "Friday", "07:00", "21:00"),
        ("D6", "Saturday", "07:00", "21:00"),
        ("D7", "Sunday", "08:30", "17:00"),
    )
    aircraft = (
        ("N54628", "C172P"),
        ("N65784", "C172P"),
        ("N50SU", "C172R"),
        ("N70SU", "C172R"),
        ("N90SU", "C172S"),
        ("N20SU", "C172S"),
        ("N30SU", "C172S"),
        ("N100SU", "C172S"),
        ("N140SU", "C172S"),
        ("N150SU", "C172S"),
        ("N9096Z", "C172S"),
        ("N578CA", "C172S"),
        ("N717TH", "C172S"),
        ("N180SU", "C172S"),
        ("N210SU", "C172S"),
        ("N122WE", "C172S"),
        ("N125WE", "C172S"),
        ("N260SU", "C172S"),
        ("N280SU", "C172S"),
        ("N350SU", "C172S"),
        ("N840SU", "C172S"),
        ("N947VA", "C172S"),
        ("N927SU", "PA44"),
    )
    down = ("N54628", "N65784", "N30SU", "N9096Z", "N717TH", "N122WE", "N260SU", "N927SU")
    day_only = ("N140SU", "N350SU")
    maintenance = [(aid, day_id, open_start, open_end) for aid in down for day_id, _, open_start, open_end in days]
    maintenance += [
        (aid, day_id, "21:00", "24:00")
        for aid in day_only
        for day_id, _, _, _ in days[:4]
    ]

    _write_sheet(
        wb,
        "config",
        ("key", "value", "note"),
        (
            ("slot_minutes", 60, "Length of one slot in minutes"),
            ("default_omega", 1.0, "Used where weather has no row"),
            ("default_mu", 1.0, "Used where aircraft.mu is blank"),
            ("demand_mode", "sheet", "Honor the demand sheet"),
            ("time_limit_seconds", 120, "Solver time limit"),
            ("solver_name", "PULP_CBC_CMD", "PuLP solver name"),
        ),
    )
    _write_sheet(wb, "calendar", ("day_id", "day_name", "open_start", "open_end"), days)
    _write_sheet(
        wb,
        "aircraft",
        ("aircraft_id", "aircraft_type", "mu", "in_service"),
        tuple((aid, aircraft_type, None, 1) for aid, aircraft_type in aircraft),
    )
    _write_sheet(wb, "instructors", ("instructor_id", "name", "daily_slot_limit", "weekly_slot_limit"), ())
    _write_sheet(
        wb,
        "simulators",
        ("simulator_id", "name", "in_service"),
        (
            ("14344", "Frasca RTD SE", 1),
            ("14925", "Frasca RTD ME", 1),
        ),
    )
    _write_sheet(wb, "users", ("user_id", "name", "daily_slot_limit", "weekly_slot_limit"), ())
    _write_sheet(
        wb,
        "operation_types",
        (
            "operation_id",
            "name",
            "kind",
            "duration_slots",
            "weight",
            "requires_instructor",
            "requires_aircraft",
            "requires_simulator",
        ),
        (
            ("dual", "Dual flight", "air_dual", 2, 1, 1, 1, 0),
            ("solo", "Solo flight", "air_solo", 2, 1, 0, 1, 0),
            ("sim", "Simulator", "sim", 2, 1, 1, 0, 1),
        ),
    )
    _write_sheet(
        wb,
        "aircraft_capability",
        ("aircraft_id", "operation_id"),
        tuple((aid, op) for aid, _ in aircraft for op in ("dual", "solo")),
    )
    _write_sheet(wb, "instructor_capability", ("instructor_id", "operation_id"), ())
    _write_sheet(
        wb,
        "simulator_capability",
        ("simulator_id", "operation_id"),
        (("14344", "sim"), ("14925", "sim")),
    )
    _write_sheet(wb, "demand", ("user_id", "operation_id", "max_count"), ())
    _write_sheet(wb, "weather", ("day_id", "start", "omega"), ())
    _write_sheet(
        wb,
        "planned_maintenance",
        ("aircraft_id", "day_id", "start", "end"),
        tuple(maintenance),
    )
    _write_sheet(wb, "availability_user", ("user_id", "day_id", "start", "end", "available"), ())
    _write_sheet(
        wb,
        "availability_instructor",
        ("instructor_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_aircraft",
        ("aircraft_id", "day_id", "start", "end", "available"),
        (),
    )
    _write_sheet(
        wb,
        "availability_simulator",
        ("simulator_id", "day_id", "start", "end", "available"),
        (),
    )
    wb.save(path)
    return path


def _occupied_slot_indexes(data: ModelData, row: Dict[str, Any]) -> List[int]:
    start = str(row["start"])
    end = str(row["end"])
    day_id = row["day_id"]
    return [
        index
        for index, slot in enumerate(data.slots)
        if slot.day_id == day_id and start <= slot.start_label and slot.end_label <= end
    ]


def _paint_gantt_bar(ws: Worksheet, excel_row: int, slot_indexes: List[int], text: str, kind: str) -> None:
    if not slot_indexes:
        return
    runs: List[List[int]] = [[slot_indexes[0]]]
    for index in slot_indexes[1:]:
        if index == runs[-1][-1] + 1:
            runs[-1].append(index)
        else:
            runs.append([index])
    for run in runs:
        first = 3 + run[0]
        last = 3 + run[-1]
        if last > first:
            ws.merge_cells(start_row=excel_row, start_column=first, end_row=excel_row, end_column=last)
        cell = ws.cell(excel_row, first, text)
        cell.fill = GANTT_FILLS.get(kind, PatternFill("solid", fgColor="7F7F7F"))
        cell.font = GANTT_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = GANTT_GRID


def _write_gantt(wb: Workbook, data: ModelData, assignments: List[Dict[str, Any]]) -> None:
    """Resource-and-user Gantt. Columns are the model's time slots."""
    ws = wb.create_sheet("gantt")
    ws.sheet_properties.tabColor = "1F4E79"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "C3"
    ws.cell(1, 1, "Resource").fill = HEADER_FILL
    ws.cell(1, 1).font = HEADER_FONT
    ws.cell(2, 1, "").fill = HEADER_FILL
    ws.cell(1, 2, "Name").fill = HEADER_FILL
    ws.cell(1, 2).font = HEADER_FONT
    ws.cell(2, 2, "").fill = HEADER_FILL

    day_start: Optional[int] = None
    current_day = None
    for index, slot in enumerate(data.slots):
        column = 3 + index
        if slot.day_id != current_day:
            if current_day is not None and day_start is not None and column - 1 > day_start:
                ws.merge_cells(start_row=1, start_column=day_start, end_row=1, end_column=column - 1)
            current_day = slot.day_id
            day_start = column
        header = ws.cell(1, column, slot.day_id if column == day_start else None)
        header.fill = HEADER_FILL
        header.font = HEADER_FONT
        header.alignment = Alignment(horizontal="center")
        tick = ws.cell(2, column, slot.start_label)
        tick.fill = HEADER_FILL
        tick.font = HEADER_FONT
        tick.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(column)].width = 16
    if current_day is not None and day_start is not None and data.slots:
        last_column = 2 + len(data.slots)
        if last_column > day_start:
            ws.merge_cells(start_row=1, start_column=day_start, end_row=1, end_column=last_column)

    sections = [
        ("Aircraft", [(aid, data.aircraft_type.get(aid, "")) for aid in data.aircraft]),
        ("Instructors", [(iid, data.instructor_name.get(iid, "")) for iid in data.instructors]),
        ("Simulators", [(sid, data.simulator_name.get(sid, "")) for sid in data.simulators]),
        ("Users", [(uid, data.user_name.get(uid, "")) for uid in data.users]),
    ]
    row_of: Dict[Tuple[str, str], int] = {}
    excel_row = 3
    last_column = max(2, 2 + len(data.slots))
    for title, members in sections:
        for column in range(1, last_column + 1):
            cell = ws.cell(excel_row, column, title if column == 1 else None)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
        excel_row += 1
        for entity_id, entity_name in members:
            ws.cell(excel_row, 1, entity_id).font = Font(bold=True, size=10)
            ws.cell(excel_row, 2, entity_name).font = Font(size=10)
            for column in range(3, last_column + 1):
                ws.cell(excel_row, column).border = GANTT_GRID
                ws.cell(excel_row, column).alignment = Alignment(horizontal="center", vertical="center")
            row_of[(title, entity_id)] = excel_row
            ws.row_dimensions[excel_row].height = 22
            excel_row += 1

    for assignment in assignments:
        indexes = _occupied_slot_indexes(data, assignment)
        kind = assignment["kind"]
        user_id = assignment["user_id"]
        operation_id = assignment["operation_id"]
        resource_label = f"{user_id} {operation_id}"
        if assignment.get("aircraft_id"):
            _paint_gantt_bar(ws, row_of[("Aircraft", assignment["aircraft_id"])], indexes, resource_label, kind)
        if assignment.get("instructor_id"):
            _paint_gantt_bar(ws, row_of[("Instructors", assignment["instructor_id"])], indexes, resource_label, kind)
        if assignment.get("simulator_id"):
            _paint_gantt_bar(ws, row_of[("Simulators", assignment["simulator_id"])], indexes, resource_label, kind)
        user_bits = [operation_id]
        for key in ("aircraft_id", "instructor_id", "simulator_id"):
            if assignment.get(key):
                user_bits.append(assignment[key])
        _paint_gantt_bar(ws, row_of[("Users", user_id)], indexes, " ".join(user_bits), kind)

    legend_row = excel_row + 1
    ws.cell(legend_row, 1, "Legend").font = Font(bold=True)
    for offset, (kind, label) in enumerate((("air_dual", "Dual"), ("air_solo", "Solo"), ("sim", "Simulator"))):
        cell = ws.cell(legend_row, 3 + offset, label)
        cell.fill = GANTT_FILLS[kind]
        cell.font = GANTT_FONT
        cell.alignment = Alignment(horizontal="center")
    ws.column_dimensions["A"].width = 18
    ws.column_dimensions["B"].width = 16
    ws.auto_filter.ref = None
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    if not data.slots:
        ws.cell(3, 1, "No time slots in this solve.")


def write_solution(
    path: Path,
    data: ModelData,
    status: str,
    objective: Optional[float],
    assignments: List[Dict[str, Any]],
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    _write_sheet(
        wb,
        "summary",
        ("metric", "value"),
        (
            ("status", status),
            ("objective_Q", "" if objective is None else objective),
            ("n_assignments", len(assignments)),
            ("n_slots", len(data.slots)),
            ("n_users", len(data.users)),
            ("n_aircraft", len(data.aircraft)),
            ("n_instructors", len(data.instructors)),
            ("n_simulators", len(data.simulators)),
            ("demand_mode", data.demand_mode),
            ("notes", " | ".join(data.notes)),
        ),
    )
    _write_sheet(
        wb,
        "schedule",
        (
            "user_id",
            "user_name",
            "operation_id",
            "operation_name",
            "kind",
            "day_id",
            "start",
            "end",
            "instructor_id",
            "aircraft_id",
            "simulator_id",
            "weight",
        ),
        [
            (
                row["user_id"],
                data.user_name.get(row["user_id"], row["user_id"]),
                row["operation_id"],
                row["operation_name"],
                row["kind"],
                row["day_id"],
                row["start"],
                row["end"],
                row.get("instructor_id", ""),
                row.get("aircraft_id", ""),
                row.get("simulator_id", ""),
                row["weight"],
            )
            for row in assignments
        ],
    )
    _write_gantt(wb, data, assignments)
    wb.save(path)
    return path
