"""Pydantic request and response schemas for the DroneFleet AI API."""
from pydantic import BaseModel, ConfigDict, Field, field_validator

from algorithms.registry import get_route_algorithm


class OptimizationRunRequest(BaseModel):
    simulation_id: str | None = None
    max_nodes: int = Field(default=50000, gt=0)
    route_algorithm: str = Field(default="astar")

    @field_validator("route_algorithm")
    @classmethod
    def _validate_route_algorithm(cls, v: str) -> str:
        """Ensure the requested routing algorithm is known (422 otherwise)."""
        get_route_algorithm(v)  # raises a clear ValueError for unknown names
        return v


class SimulationControlRequest(BaseModel):
    simulation_id: str | None = None


class SimulationStartRequest(BaseModel):
    simulation_id: str | None = None
    speed: float = Field(default=2.0, gt=0)


class SimulationStepRequest(BaseModel):
    simulation_id: str | None = None
    minutes: float = Field(gt=0)


class BlockEdgeRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_node: str = Field(alias="from", min_length=1)
    to_node: str = Field(alias="to", min_length=1)
    simulation_id: str | None = None


class DroneOut(BaseModel):
    drone_id: str
    battery: float
    status: str
    current_position: list[float]
    assigned_order: str | None = None
    remaining_route: list[str] = Field(default_factory=list)
    progress: float = 0.0


class OrderOut(BaseModel):
    order_id: str
    description: str
    destination: str
    weight_kg: float
    priority: str
    release_time: int
    deadline: int
    status: str
    assigned_drone_id: str | None = None
    unassigned_reason: str | None = None


class AssignmentOut(BaseModel):
    order_id: str
    drone_id: str
    route: list[str]
    return_route: list[str]
    distance: float
    estimated_time: float
    estimated_energy: float
    departure_time: float
    arrival_time: float


class UnassignedOrderOut(BaseModel):
    order_id: str
    reason: str


class OptimizationResultOut(BaseModel):
    simulation_id: str
    assignments: list[AssignmentOut]
    unassigned_orders: list[UnassignedOrderOut]
    algorithm: str
    execution_time_ms: float
    expanded_nodes: int
    search_completed: bool
    route_algorithm: str = "astar"


class AnalyticsOut(BaseModel):
    simulation_id: str
    total_orders: int
    assigned: int
    unassigned: int
    completed_deliveries: int
    late_deliveries: int
    planned_distance_km: float
    actual_distance_km: float
    planned_energy_pct: float
    actual_energy_pct: float
    average_delivery_time: float | None
    assignment_success_rate: float
    csp_execution_time_ms: float
    expanded_nodes: int
    search_completed: bool
    constraint_violations: int
    violation_details: list[str]
