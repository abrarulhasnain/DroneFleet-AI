"""Shared objective and feasibility evaluation for Hill Climbing and Genetic Algorithm."""
from dataclasses import dataclass

from algorithms.csp import Assignment, trip_sort_key
from simulation.battery import BatteryConfig, charging_minutes, travel_minutes
from simulation.drone import Drone
from simulation.feasibility import check_feasibility
from simulation.order import Order

# Named objective weights (shared by Hill Climbing and Genetic Algorithm).
DISTANCE_WEIGHT = 1.0
DEADLINE_PENALTY_WEIGHT = 10.0
IMBALANCE_WEIGHT = 5.0
UNASSIGNED_PENALTY = 500.0
VIOLATION_PENALTY = 1000.0


@dataclass
class EvaluationResult:
    """Cost breakdown and feasibility status for a complete order assignment."""

    cost: float
    feasible: bool
    total_distance: float
    deadline_penalty: float
    workload_imbalance: float
    violation_count: int
    assigned_count: int
    unassigned_count: int
    assignments: list[Assignment]


def evaluate_assignment(
    assignment_map: dict[str, str],
    problem: dict,
) -> EvaluationResult:
    """Evaluate an order_id -> drone_id (or 'unassigned') mapping.

    Reuses the CSP problem's precomputed routes, eligible drones, start_time,
    and BatteryConfig so Hill Climbing and the Genetic Algorithm score
    solutions identically.
    """
    orders: list[Order] = problem["orders"]
    eligible_drones: list[Drone] = problem["eligible_drones"]
    drone_map: dict[str, Drone] = problem["drone_map"]
    routes_by_dest = problem["routes_by_dest"]
    start_time: float = problem["start_time"]
    cfg: BatteryConfig = problem["config"]

    orders_by_drone: dict[str, list[Order]] = {d.drone_id: [] for d in eligible_drones}
    unassigned_count = 0
    violation_count = 0

    for order in orders:
        target = assignment_map.get(order.order_id, "unassigned")
        if target == "unassigned" or target is None:
            unassigned_count += 1
        elif target not in drone_map:
            violation_count += 1
            unassigned_count += 1
        else:
            orders_by_drone[target].append(order)

    total_distance = 0.0
    deadline_penalty = 0.0
    assignments: list[Assignment] = []

    for drone_id, assigned_orders in orders_by_drone.items():
        drone = drone_map[drone_id]
        ordered_trips = sorted(assigned_orders, key=trip_sort_key)
        free_time = float(start_time)

        for trip_index, order in enumerate(ordered_trips):
            outbound_res, return_res = routes_by_dest[order.destination]
            if not outbound_res.found or not return_res.found:
                violation_count += 1
                continue

            outbound_km = outbound_res.cost
            return_km = return_res.cost
            total_distance += outbound_km + return_km

            if trip_index == 0:
                initial_check = check_feasibility(
                    drone, order, outbound_km, return_km, start_time=free_time, config=cfg
                )
                if drone.battery - initial_check.energy_needed + 1e-9 >= cfg.safety_reserve:
                    sim_drone = drone
                    trip_check = initial_check
                else:
                    pre_charge = charging_minutes(drone.battery, 100.0, config=cfg)
                    sim_drone = drone.model_copy(update={"battery": 100.0})
                    trip_check = check_feasibility(
                        sim_drone,
                        order,
                        outbound_km,
                        return_km,
                        start_time=free_time + pre_charge,
                        config=cfg,
                    )
            else:
                sim_drone = drone.model_copy(update={"battery": 100.0})
                trip_check = check_feasibility(
                    sim_drone, order, outbound_km, return_km, start_time=free_time, config=cfg
                )

            if not trip_check.feasible:
                violation_count += len(trip_check.reasons)

            if trip_check.arrival_time > order.deadline:
                deadline_penalty += trip_check.arrival_time - order.deadline

            outbound_mins = travel_minutes(outbound_km, drone.speed_kmh)
            return_mins = travel_minutes(return_km, drone.speed_kmh)
            return_arrival = trip_check.arrival_time + return_mins
            remaining_battery = max(0.0, sim_drone.battery - trip_check.energy_needed)
            recharge_mins = charging_minutes(remaining_battery, 100.0, config=cfg)
            free_time = return_arrival + recharge_mins

            assignments.append(
                Assignment(
                    order_id=order.order_id,
                    drone_id=drone_id,
                    route=list(outbound_res.route),
                    return_route=list(return_res.route),
                    distance=outbound_km + return_km,
                    estimated_time=outbound_mins + return_mins,
                    estimated_energy=trip_check.energy_needed,
                    departure_time=trip_check.departure_time,
                    arrival_time=trip_check.arrival_time,
                )
            )

    counts = [len(lst) for lst in orders_by_drone.values()]
    workload_imbalance = float(max(counts) - min(counts)) if counts else 0.0

    cost = (
        DISTANCE_WEIGHT * total_distance
        + DEADLINE_PENALTY_WEIGHT * deadline_penalty
        + IMBALANCE_WEIGHT * workload_imbalance
        + UNASSIGNED_PENALTY * unassigned_count
        + VIOLATION_PENALTY * violation_count
    )

    return EvaluationResult(
        cost=round(cost, 4),
        feasible=(violation_count == 0),
        total_distance=round(total_distance, 4),
        deadline_penalty=round(deadline_penalty, 4),
        workload_imbalance=round(workload_imbalance, 4),
        violation_count=violation_count,
        assigned_count=len(assignments),
        unassigned_count=unassigned_count,
        assignments=assignments,
    )
