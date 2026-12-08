"""Drone data model. All values are simulated."""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class DroneStatus(str, Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    DELIVERING = "delivering"
    RETURNING = "returning"
    CHARGING = "charging"
    UNAVAILABLE = "unavailable"


class Drone(BaseModel):
    # Re-check the rules whenever a field changes
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    drone_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    current_position: tuple[float, float]       # (x, y) on the simulated map
    battery: float = Field(ge=0, le=100)        # percent
    max_payload_kg: float = Field(gt=0)
    speed_kmh: float = Field(gt=0)
    status: DroneStatus = DroneStatus.AVAILABLE
    current_mission_id: str | None = None

    def can_carry(self, weight_kg: float) -> bool:
        return weight_kg <= self.max_payload_kg