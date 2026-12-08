"""Mission feasibility checks combining drone, order, battery, and deadline rules."""
from dataclasses import dataclass

from simulation.battery import BatteryConfig, round_trip_energy, travel_minutes
from simulation.drone import Drone, DroneStatus
from simulation.order import Order

RESERVE_TOLERANCE = 1e-9


@dataclass
class FeasibilityResult:
    """Outcome of checking whether a drone can serve an order."""

    feasible: bool
    reasons: list[str]
    energy_needed: float
    departure_time: float
    arrival_time: float


def check_feasibility(
    drone: Drone,
    order: Order,
    outbound_km: float,
    return_km: float,
    start_time: float,
    config: BatteryConfig | None = None,
) -> FeasibilityResult:
    """Check all feasibility rules and collect every failure reason."""
    cfg = config or BatteryConfig()
    energy_needed = round_trip_energy(outbound_km, return_km, order.weight_kg, config=cfg)

    # Wait until release_time if the drone is ready earlier.
    departure_time = max(float(start_time), float(order.release_time))
    arrival_time = departure_time + travel_minutes(outbound_km, drone.speed_kmh)

    reasons: list[str] = []

    if drone.status != DroneStatus.AVAILABLE:
        reasons.append(f"drone is {drone.status.value}, not available")

    if drone.current_mission_id is not None:
        reasons.append(f"drone already has active mission {drone.current_mission_id}")

    if not drone.can_carry(order.weight_kg):
        reasons.append(
            f"order weight {order.weight_kg} kg exceeds max payload {drone.max_payload_kg} kg"
        )

    remaining_battery = drone.battery - energy_needed
    if remaining_battery + RESERVE_TOLERANCE < cfg.safety_reserve:
        reasons.append(
            f"insufficient battery: {remaining_battery:.2f}% remaining is below {cfg.safety_reserve:.2f}% reserve"
        )

    if arrival_time > order.deadline:
        reasons.append(
            f"arrival time {arrival_time:.2f} exceeds deadline {order.deadline}"
        )

    return FeasibilityResult(
        feasible=(len(reasons) == 0),
        reasons=reasons,
        energy_needed=energy_needed,
        departure_time=departure_time,
        arrival_time=arrival_time,
    )
