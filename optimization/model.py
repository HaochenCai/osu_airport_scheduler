"""Linear 0-1 ILP for OSU Airport operations throughput.

All weather / unplanned-maintenance effects enter as parameters.
Resource matching uses linking equalities, never products of variables.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pulp

from schema import AIR_KINDS, ModelData, Slot


Feasible = Tuple[str, str, int]  # user, operation, start slot_id


@dataclass
class SolveResult:
    status: str
    objective: Optional[float]
    assignments: List[Dict]
    n_variables: int
    n_constraints: int


def _capable_instructors(data: ModelData, operation_id: str) -> List[str]:
    return [
        iid
        for iid in data.instructors
        if operation_id in data.instructor_capability.get(iid, set())
    ]


def _capable_aircraft(data: ModelData, operation_id: str) -> List[str]:
    return [
        aid
        for aid in data.aircraft
        if operation_id in data.aircraft_capability.get(aid, set())
    ]


def _capable_simulators(data: ModelData, operation_id: str) -> List[str]:
    return [
        sid
        for sid in data.simulators
        if operation_id in data.simulator_capability.get(sid, set())
    ]


def feasible_starts(data: ModelData) -> Dict[Feasible, List[Slot]]:
    feasible: Dict[Feasible, List[Slot]] = {}
    for user_id in data.users:
        for op in data.operations:
            if data.demand.get((user_id, op.operation_id), 0) <= 0:
                continue
            if op.requires_instructor and not _capable_instructors(data, op.operation_id):
                continue
            if op.requires_aircraft and not _capable_aircraft(data, op.operation_id):
                continue
            if op.requires_simulator and not _capable_simulators(data, op.operation_id):
                continue
            for start in data.slots:
                if op.kind in AIR_KINDS and start.omega <= 0:
                    continue
                occupied = data.next_slots(start, op.duration_slots)
                if occupied is None:
                    continue
                if any(not data.user_available.get((user_id, s.slot_id), False) for s in occupied):
                    continue
                feasible[(user_id, op.operation_id, start.slot_id)] = occupied
    return feasible


def build_problem(data: ModelData):
    starts = feasible_starts(data)
    problem = pulp.LpProblem("osu_airport_operations_ilp", pulp.LpMaximize)

    x = pulp.LpVariable.dicts("start", starts.keys(), lowBound=0, upBound=1, cat=pulp.LpBinary)

    yI: Dict[Tuple[str, str, int, str], pulp.LpVariable] = {}
    yF: Dict[Tuple[str, str, int, str], pulp.LpVariable] = {}
    yS: Dict[Tuple[str, str, int, str], pulp.LpVariable] = {}

    for user_id, operation_id, t in starts:
        op = data.operation(operation_id)
        occupied = starts[(user_id, operation_id, t)]
        if op.requires_instructor:
            for iid in _capable_instructors(data, operation_id):
                if all(data.instructor_available.get((iid, s.slot_id), False) for s in occupied):
                    yI[(user_id, operation_id, t, iid)] = pulp.LpVariable(
                        f"yI_{user_id}_{operation_id}_{t}_{iid}", cat=pulp.LpBinary
                    )
        if op.requires_aircraft:
            for aid in _capable_aircraft(data, operation_id):
                if all(data.aircraft_available.get((aid, s.slot_id), False) for s in occupied):
                    yF[(user_id, operation_id, t, aid)] = pulp.LpVariable(
                        f"yF_{user_id}_{operation_id}_{t}_{aid}", cat=pulp.LpBinary
                    )
        if op.requires_simulator:
            for sid in _capable_simulators(data, operation_id):
                if all(data.simulator_available.get((sid, s.slot_id), False) for s in occupied):
                    yS[(user_id, operation_id, t, sid)] = pulp.LpVariable(
                        f"yS_{user_id}_{operation_id}_{t}_{sid}", cat=pulp.LpBinary
                    )

    # Objective: weighted completed operations.
    problem += pulp.lpSum(
        data.operation(operation_id).weight * x[(user_id, operation_id, t)]
        for user_id, operation_id, t in starts
    ), "Q_weighted_operations"

    # C1 demand caps
    for user_id in data.users:
        for op in data.operations:
            keys = [key for key in starts if key[0] == user_id and key[1] == op.operation_id]
            if keys:
                problem += (
                    pulp.lpSum(x[key] for key in keys) <= data.demand.get((user_id, op.operation_id), 0),
                    f"C1_demand_{user_id}_{op.operation_id}",
                )

    # C2–C4 resource linking (linear equalities)
    for key in starts:
        user_id, operation_id, t = key
        op = data.operation(operation_id)
        if op.requires_instructor:
            problem += (
                pulp.lpSum(
                    yI[k]
                    for k in yI
                    if k[0] == user_id and k[1] == operation_id and k[2] == t
                )
                == x[key],
                f"C2_instructor_{user_id}_{operation_id}_{t}",
            )
        if op.requires_aircraft:
            problem += (
                pulp.lpSum(
                    yF[k]
                    for k in yF
                    if k[0] == user_id and k[1] == operation_id and k[2] == t
                )
                == x[key],
                f"C3_aircraft_{user_id}_{operation_id}_{t}",
            )
        if op.requires_simulator:
            problem += (
                pulp.lpSum(
                    yS[k]
                    for k in yS
                    if k[0] == user_id and k[1] == operation_id and k[2] == t
                )
                == x[key],
                f"C4_simulator_{user_id}_{operation_id}_{t}",
            )

    def _occupies(key: Feasible, tau: int) -> bool:
        return any(s.slot_id == tau for s in starts[key])

    # C5 user occupancy
    for user_id in data.users:
        for slot in data.slots:
            covering = [key for key in starts if key[0] == user_id and _occupies(key, slot.slot_id)]
            if covering:
                problem += (
                    pulp.lpSum(x[key] for key in covering) <= 1,
                    f"C5_user_{user_id}_{slot.slot_id}",
                )

    # C6 instructor occupancy
    for iid in data.instructors:
        for slot in data.slots:
            covering = [k for k in yI if k[3] == iid and _occupies(k[:3], slot.slot_id)]
            if covering:
                problem += (
                    pulp.lpSum(yI[k] for k in covering) <= 1,
                    f"C6_instructor_{iid}_{slot.slot_id}",
                )

    # C7 aircraft occupancy
    for aid in data.aircraft:
        for slot in data.slots:
            covering = [k for k in yF if k[3] == aid and _occupies(k[:3], slot.slot_id)]
            if covering:
                problem += (
                    pulp.lpSum(yF[k] for k in covering) <= 1,
                    f"C7_aircraft_{aid}_{slot.slot_id}",
                )

    # C8 simulator occupancy
    for sid in data.simulators:
        for slot in data.slots:
            covering = [k for k in yS if k[3] == sid and _occupies(k[:3], slot.slot_id)]
            if covering:
                problem += (
                    pulp.lpSum(yS[k] for k in covering) <= 1,
                    f"C8_simulator_{sid}_{slot.slot_id}",
                )

    # C9–C10 instructor duty
    slots_by_day = {day: data.slots_on(day) for day in data.days}
    for iid in data.instructors:
        for day, day_slots in slots_by_day.items():
            terms = []
            for k, var in yI.items():
                if k[3] != iid:
                    continue
                occupied = starts[k[:3]]
                terms.append(sum(1 for s in occupied if s.day_id == day) * var)
            if terms:
                problem += (
                    pulp.lpSum(terms) <= data.alpha_instructor[iid],
                    f"C9_instructor_day_{iid}_{day}",
                )
        week_terms = []
        for k, var in yI.items():
            if k[3] != iid:
                continue
            week_terms.append(len(starts[k[:3]]) * var)
        if week_terms:
            problem += (
                pulp.lpSum(week_terms) <= data.beta_instructor[iid],
                f"C10_instructor_week_{iid}",
            )

    # C11–C12 user duty
    for user_id in data.users:
        for day, day_slots in slots_by_day.items():
            terms = []
            for key, var in x.items():
                if key[0] != user_id:
                    continue
                occupied = starts[key]
                terms.append(sum(1 for s in occupied if s.day_id == day) * var)
            if terms:
                problem += (
                    pulp.lpSum(terms) <= data.alpha_user[user_id],
                    f"C11_user_day_{user_id}_{day}",
                )
        week_terms = []
        for key, var in x.items():
            if key[0] != user_id:
                continue
            week_terms.append(len(starts[key]) * var)
        if week_terms:
            problem += (
                pulp.lpSum(week_terms) <= data.beta_user[user_id],
                f"C12_user_week_{user_id}",
            )

    # C13 aircraft air-hour budget: parameter * omega, still linear
    for aid in data.aircraft:
        lhs = []
        for k, var in yF.items():
            if k[3] != aid:
                continue
            op = data.operation(k[1])
            if op.kind in AIR_KINDS:
                lhs.append(op.duration_slots * var)
        rhs = data.mu.get(aid, 1.0) * sum(
            slot.omega
            for slot in data.slots
            if data.aircraft_available.get((aid, slot.slot_id), False)
        )
        if lhs:
            problem += pulp.lpSum(lhs) <= rhs, f"C13_air_budget_{aid}"

    return problem, starts, x, yI, yF, yS


def solve(data: ModelData) -> SolveResult:
    problem, starts, x, yI, yF, yS = build_problem(data)
    solver = pulp.getSolver(data.solver_name, timeLimit=data.time_limit_seconds, msg=False)
    status_code = problem.solve(solver)
    status = pulp.LpStatus.get(status_code, str(status_code))
    raw_obj = pulp.value(problem.objective)
    objective = 0.0 if raw_obj is None else float(raw_obj)

    assignments: List[Dict] = []
    if status in {"Optimal", "Not Solved"} or objective:
        for key, var in x.items():
            if pulp.value(var) is None or pulp.value(var) < 0.5:
                continue
            user_id, operation_id, t = key
            op = data.operation(operation_id)
            occupied = starts[key]
            instructor_id = next(
                (k[3] for k, v in yI.items() if k[:3] == key and pulp.value(v) is not None and pulp.value(v) >= 0.5),
                "",
            )
            aircraft_id = next(
                (k[3] for k, v in yF.items() if k[:3] == key and pulp.value(v) is not None and pulp.value(v) >= 0.5),
                "",
            )
            simulator_id = next(
                (k[3] for k, v in yS.items() if k[:3] == key and pulp.value(v) is not None and pulp.value(v) >= 0.5),
                "",
            )
            assignments.append(
                {
                    "user_id": user_id,
                    "operation_id": operation_id,
                    "operation_name": op.name,
                    "kind": op.kind,
                    "day_id": occupied[0].day_id,
                    "start": occupied[0].start_label,
                    "end": occupied[-1].end_label,
                    "instructor_id": instructor_id,
                    "aircraft_id": aircraft_id,
                    "simulator_id": simulator_id,
                    "weight": op.weight,
                }
            )
        assignments.sort(key=lambda row: (row["day_id"], row["start"], row["user_id"]))

    return SolveResult(
        status=status,
        objective=objective,
        assignments=assignments,
        n_variables=len(problem.variables()),
        n_constraints=len(problem.constraints),
    )
