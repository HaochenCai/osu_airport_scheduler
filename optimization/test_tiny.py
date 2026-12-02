"""In-memory smoke test. Does not use airport data."""

from __future__ import annotations

from schema import ModelData, OperationType, Slot
from model import solve


def tiny_data() -> ModelData:
    slots = [
        Slot(0, "D1", 8 * 60, 9 * 60, 1.0),
        Slot(1, "D1", 9 * 60, 10 * 60, 1.0),
        Slot(2, "D1", 10 * 60, 11 * 60, 1.0),
        Slot(3, "D1", 11 * 60, 12 * 60, 1.0),
    ]
    ops = [
        OperationType("dual", "Dual flight", "air_dual", 1, 1.0, True, True, False),
        OperationType("sim", "Sim", "sim", 1, 1.0, True, False, True),
    ]
    users = ["U1", "U2"]
    aircraft = ["AC1"]
    instructors = ["CFI1"]
    simulators = ["SIM1"]
    all_ops = {"dual", "sim"}
    true_avail = {}
    for entity in users + aircraft + instructors + simulators:
        for slot in slots:
            key = (entity, slot.slot_id)
            if entity in users:
                true_avail.setdefault("user", {})[key] = True
            elif entity in instructors:
                true_avail.setdefault("instructor", {})[key] = True
            elif entity in aircraft:
                true_avail.setdefault("aircraft", {})[key] = True
            else:
                true_avail.setdefault("simulator", {})[key] = True
    return ModelData(
        slot_minutes=60,
        demand_mode="unconstrained",
        time_limit_seconds=30,
        solver_name="PULP_CBC_CMD",
        slots=slots,
        users=users,
        user_name={"U1": "U1", "U2": "U2"},
        aircraft=aircraft,
        aircraft_type={"AC1": "C172"},
        instructors=instructors,
        instructor_name={"CFI1": "CFI1"},
        simulators=simulators,
        simulator_name={"SIM1": "FRASCA"},
        operations=ops,
        mu={"AC1": 1.0},
        alpha_user={u: 4 for u in users},
        beta_user={u: 4 for u in users},
        alpha_instructor={"CFI1": 4},
        beta_instructor={"CFI1": 4},
        demand={(u, op.operation_id): 4 for u in users for op in ops},
        instructor_capability={"CFI1": set(all_ops)},
        aircraft_capability={"AC1": {"dual"}},
        simulator_capability={"SIM1": {"sim"}},
        user_available=true_avail["user"],
        instructor_available=true_avail["instructor"],
        aircraft_available=true_avail["aircraft"],
        simulator_available=true_avail["simulator"],
    )


if __name__ == "__main__":
    result = solve(tiny_data())
    print(result.status, result.objective, len(result.assignments))
    assert result.status == "Optimal"
    # 1 instructor, 4 slots: at most 4 operations.
    assert result.objective == 4
    print("tiny instance ok")
