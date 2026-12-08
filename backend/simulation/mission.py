"""Mission model: one drone, one order, one round trip."""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class MissionState(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    DISPATCHING = "dispatching"
    DELIVERING = "delivering"
    RETURNING = "returning"
    COMPLETED = "completed"
    FAILED = "failed"


# Which state may follow which
ALLOWED_TRANSITIONS = {
    MissionState.PENDING: {MissionState.ASSIGNED, MissionState.FAILED},
    MissionState.ASSIGNED: {MissionState.DISPATCHING, MissionState.FAILED},
    MissionState.DISPATCHING: {MissionState.DELIVERING, MissionState.FAILED},
    MissionState.DELIVERING: {MissionState.RETURNING, MissionState.FAILED},
    MissionState.RETURNING: {MissionState.COMPLETED, MissionState.FAILED},
    MissionState.COMPLETED: set(),
    MissionState.FAILED: set(),
}


class Mission(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    mission_id: str = Field(min_length=1)
    order_id: str = Field(min_length=1)
    drone_id: str = Field(min_length=1)
    state: MissionState = MissionState.PENDING
    failure_reason: str | None = None

    def move_to(self, new_state: MissionState, reason: str | None = None) -> None:
        if new_state not in ALLOWED_TRANSITIONS[self.state]:
            raise ValueError(f"cannot go from {self.state.value} to {new_state.value}")
        if new_state == MissionState.FAILED:
            if not reason:
                raise ValueError("a failed mission needs a reason")
            self.failure_reason = reason
        self.state = new_state