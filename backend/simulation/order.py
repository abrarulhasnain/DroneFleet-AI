"""Delivery order model. All data is synthetic."""
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Priority(str, Enum):
    NORMAL = "normal"
    URGENT = "urgent"
    CRITICAL = "critical"


class OrderStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    UNASSIGNED = "unassigned"
    FAILED = "failed"


class Order(BaseModel):
    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    order_id: str = Field(min_length=1)
    description: str = Field(min_length=1)    # e.g. "First-aid kits"
    destination: str = Field(min_length=1)    # map node ID
    weight_kg: float = Field(gt=0)
    priority: Priority = Priority.NORMAL
    release_time: int = Field(ge=0)           # simulated minutes
    deadline: int = Field(gt=0)               # simulated minutes
    status: OrderStatus = OrderStatus.PENDING
    assigned_drone_id: str | None = None
    unassigned_reason: str | None = None

    @model_validator(mode="after")
    def deadline_after_release(self):
        if self.deadline <= self.release_time:
            raise ValueError("deadline must be later than release_time")
        return self