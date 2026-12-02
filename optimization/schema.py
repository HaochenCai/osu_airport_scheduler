"""Shared records for the airport operations ILP and the Excel interface."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


AIR_KINDS = frozenset({"air_dual", "air_solo"})
SIM_KINDS = frozenset({"sim"})
VALID_KINDS = AIR_KINDS | SIM_KINDS


@dataclass(frozen=True)
class Slot:
    slot_id: int
    day_id: str
    start_min: int
    end_min: int
    omega: float

    @property
    def start_label(self) -> str:
        return f"{self.start_min // 60:02d}:{self.start_min % 60:02d}"

    @property
    def end_label(self) -> str:
        return f"{self.end_min // 60:02d}:{self.end_min % 60:02d}"


@dataclass
class OperationType:
    operation_id: str
    name: str
    kind: str
    duration_slots: int
    weight: float
    requires_instructor: bool
    requires_aircraft: bool
    requires_simulator: bool


@dataclass
class ModelData:
    slot_minutes: int
    demand_mode: str
    time_limit_seconds: int
    solver_name: str
    slots: List[Slot]
    users: List[str]
    user_name: Dict[str, str]
    aircraft: List[str]
    aircraft_type: Dict[str, str]
    instructors: List[str]
    instructor_name: Dict[str, str]
    simulators: List[str]
    simulator_name: Dict[str, str]
    operations: List[OperationType]
    mu: Dict[str, float]
    alpha_user: Dict[str, int]
    beta_user: Dict[str, int]
    alpha_instructor: Dict[str, int]
    beta_instructor: Dict[str, int]
    demand: Dict[Tuple[str, str], int]
    instructor_capability: Dict[str, Set[str]]
    aircraft_capability: Dict[str, Set[str]]
    simulator_capability: Dict[str, Set[str]]
    user_available: Dict[Tuple[str, int], bool]
    instructor_available: Dict[Tuple[str, int], bool]
    aircraft_available: Dict[Tuple[str, int], bool]
    simulator_available: Dict[Tuple[str, int], bool]
    notes: List[str] = field(default_factory=list)

    @property
    def days(self) -> List[str]:
        seen = []
        for slot in self.slots:
            if slot.day_id not in seen:
                seen.append(slot.day_id)
        return seen

    def slots_on(self, day_id: str) -> List[Slot]:
        return [s for s in self.slots if s.day_id == day_id]

    def operation(self, operation_id: str) -> OperationType:
        for op in self.operations:
            if op.operation_id == operation_id:
                return op
        raise KeyError(operation_id)

    def next_slots(self, start: Slot, duration: int) -> Optional[List[Slot]]:
        if duration <= 0:
            return None
        by_id = {s.slot_id: s for s in self.slots}
        occupied = []
        current = start
        for _ in range(duration):
            occupied.append(current)
            if len(occupied) == duration:
                return occupied
            nxt = by_id.get(current.slot_id + 1)
            if (
                nxt is None
                or nxt.day_id != current.day_id
                or nxt.start_min != current.end_min
            ):
                return None
            current = nxt
        return None
