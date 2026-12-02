"""Load the three-day smoke workbook and check the ILP schedule."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from excel_io import load_model_data, write_smoke_input, write_solution
from model import solve
from schema import AIR_KINDS


ROOT = Path(__file__).resolve().parent
SMOKE_INPUT = ROOT / "data" / "smoke_input.xlsx"
SMOKE_OUTPUT = ROOT / "data" / "output_smoke.xlsx"
EXPECTED_Q = 21.0


def _occupied(data, row):
    return [
        slot
        for slot in data.slots
        if slot.day_id == row["day_id"] and row["start"] <= slot.start_label and slot.end_label <= row["end"]
    ]


def check(data, result) -> None:
    assert result.status == "Optimal", result.status
    assert result.objective == EXPECTED_Q, result.objective
    counts = defaultdict(int)
    used = defaultdict(set)
    air_hours = defaultdict(int)
    daily = defaultdict(int)
    weekly = defaultdict(int)

    for row in result.assignments:
        occupied = _occupied(data, row)
        assert occupied, row
        if row["kind"] == "air_dual":
            assert len(occupied) == 2
            assert row["instructor_id"] and row["aircraft_id"] and not row["simulator_id"]
            assert row["instructor_id"] in data.instructor_capability
            assert row["operation_id"] in data.instructor_capability[row["instructor_id"]]
        elif row["kind"] == "air_solo":
            assert len(occupied) == 1
            assert row["aircraft_id"] and not row["instructor_id"] and not row["simulator_id"]
        elif row["kind"] == "sim":
            assert len(occupied) == 1
            assert row["instructor_id"] == "CFI1"
            assert row["simulator_id"] == "SIM1"
            assert not row["aircraft_id"]
        assert row["aircraft_id"] != "AC3"
        assert not (row["kind"] in AIR_KINDS and row["day_id"] == "D2" and row["start"] == "12:00")
        assert not (row["user_id"] == "U6" and row["day_id"] != "D1")
        assert not (row["instructor_id"] == "CFI2" and row["day_id"] == "D3")
        counts[(row["user_id"], row["operation_id"])] += 1
        if row["kind"] in AIR_KINDS:
            air_hours[row["aircraft_id"]] += len(occupied)
        for slot in occupied:
            assert not (
                row["aircraft_id"] == "AC1" and slot.day_id == "D1" and slot.start_label < "10:00"
            )
            if row["kind"] in AIR_KINDS:
                assert slot.omega > 0 or slot.start_label != row["start"]
            for field, value in (
                ("user", row["user_id"]),
                ("instructor", row["instructor_id"]),
                ("aircraft", row["aircraft_id"]),
                ("simulator", row["simulator_id"]),
            ):
                if not value:
                    continue
                assert slot.slot_id not in used[(field, value)], (field, value, slot.slot_id, row)
                used[(field, value)].add(slot.slot_id)
            daily[(row["user_id"], slot.day_id)] += 1
            weekly[("user", row["user_id"])] += 1
            if row["instructor_id"]:
                daily[("cfi", row["instructor_id"], slot.day_id)] += 1
                weekly[("cfi", row["instructor_id"])] += 1

    for (user_id, operation_id), count in counts.items():
        assert count <= data.demand[(user_id, operation_id)]
    assert counts[("U4", "sim")] == 0
    for user_id in data.users:
        assert weekly[("user", user_id)] <= data.beta_user[user_id]
        for day in data.days:
            assert daily[(user_id, day)] <= data.alpha_user[user_id]
    for instructor_id in data.instructors:
        assert weekly[("cfi", instructor_id)] <= data.beta_instructor[instructor_id]
        for day in data.days:
            assert daily[("cfi", instructor_id, day)] <= data.alpha_instructor[instructor_id]
    for aircraft_id in data.aircraft:
        rhs = data.mu[aircraft_id] * sum(
            slot.omega
            for slot in data.slots
            if data.aircraft_available.get((aircraft_id, slot.slot_id), False)
        )
        assert air_hours[aircraft_id] <= rhs + 1e-6


def _row_for(ws, entity_id: str) -> int:
    for row in range(1, ws.max_row + 1):
        if ws.cell(row, 1).value == entity_id:
            return row
    raise AssertionError(entity_id)


def check_gantt(data, result) -> None:
    gantt = load_workbook(SMOKE_OUTPUT)["gantt"]
    merges = {str(item) for item in gantt.merged_cells.ranges}
    assert gantt["C1"].value == "D1"
    assert "C1:J1" in merges
    duals = [row for row in result.assignments if row["kind"] == "air_dual"]
    assert duals
    for assignment in duals:
        indexes = [
            index
            for index, slot in enumerate(data.slots)
            if slot.day_id == assignment["day_id"]
            and assignment["start"] <= slot.start_label
            and slot.end_label <= assignment["end"]
        ]
        assert len(indexes) == 2
        excel_row = _row_for(gantt, assignment["aircraft_id"])
        first = 3 + indexes[0]
        last = 3 + indexes[1]
        assert gantt.cell(excel_row, first).value == f"{assignment['user_id']} dual"
        start = f"{get_column_letter(first)}{excel_row}"
        end = f"{get_column_letter(last)}{excel_row}"
        assert f"{start}:{end}" in merges
    assert _row_for(gantt, "CFI2")
    assert gantt.cell(_row_for(gantt, "SIM1"), 1).value == "SIM1"


def main() -> None:
    write_smoke_input(SMOKE_INPUT)
    data = load_model_data(SMOKE_INPUT)
    assert len(data.slots) == 24
    assert data.aircraft == ["AC1", "AC2"]
    assert data.mu["AC1"] == 0.5
    assert data.instructor_capability["CFI2"] == {"dual"}
    noon = next(slot for slot in data.slots if slot.day_id == "D2" and slot.start_label == "12:00")
    assert noon.omega == 0
    assert all(slot.omega == 0.5 for slot in data.slots if slot.day_id == "D3")
    assert data.aircraft_available[("AC1", 0)] is False
    assert data.user_available[("U6", 8)] is False
    assert data.instructor_available[("CFI2", 16)] is False

    result = solve(data)
    print(
        f"Status={result.status}  Q={result.objective}  "
        f"assignments={len(result.assignments)}  "
        f"vars={result.n_variables}  cons={result.n_constraints}"
    )
    for row in result.assignments:
        print(
            f"  {row['day_id']} {row['start']}-{row['end']}  {row['user_id']}  {row['kind']}"
            f"  instructor={row['instructor_id'] or '-'}  aircraft={row['aircraft_id'] or '-'}"
            f"  simulator={row['simulator_id'] or '-'}"
        )
    check(data, result)
    write_solution(SMOKE_OUTPUT, data, result.status, result.objective, result.assignments)
    check_gantt(data, result)
    print("smoke instance ok")


if __name__ == "__main__":
    main()
