"""CSP formulation (variables, domains, constraints) for drone delivery scheduling."""
from dataclasses import asdict, dataclass

from algorithms.graph import RouteResult
from algorithms.registry import get_route_algorithm
from simulation.battery import BatteryConfig, charging_minutes, travel_minutes
from simulation.drone import Drone, DroneStatus
from simulation.feasibility import check_feasibility
from simulation.order import Order, Priority

PRIORITY_RANK = {
    Priority.CRITICAL: 0,
    Priority.URGENT: 1,
    Priority.NORMAL: 2,
}


@dataclass
class Assignment:
    """One scheduled round-trip mission assignment."""

    order_id: str
    drone_id: str
    route: list[str]
    return_route: list[str]
    distance: float          # round-trip km
    estimated_time: float    # round-trip flight minutes
    estimated_energy: float  # round-trip % battery
    departure_time: float
    arrival_time: float


@dataclass
class UnassignedOrder:
    """An order left unassigned along with the reason."""

    order_id: str
    reason: str


@dataclass
class CSPResult:
    """Full output of the CSP + Backtracking + A* solver."""

    assignments: list[Assignment]
    unassigned_orders: list[UnassignedOrder]
    algorithm: str
    execution_time_ms: float
    expanded_nodes: int
    search_completed: bool

    def to_dict(self) -> dict:
        """Convert the result to plain Python dicts (JSON-ready)."""
        return {
            "assignments": [asdict(a) for a in self.assignments],
            "unassigned_orders": [asdict(u) for u in self.unassigned_orders],
            "algorithm": self.algorithm,
            "execution_time_ms": self.execution_time_ms,
            "expanded_nodes": self.expanded_nodes,
            "search_completed": self.search_completed,
        }


def compute_order_routes(
    map_data: dict,
    orders: list[Order],
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
    route_algorithm: str = "astar",
) -> dict[str, tuple[RouteResult, RouteResult]]:
    """Compute outbound and return routes once per unique order destination.

    ``route_algorithm`` selects the routing function (bfs, dfs, iddfs, ucs, astar).
    Defaults to A* so existing behaviour is unchanged.
    """
    route_fn = get_route_algorithm(route_algorithm)
    routes_by_dest: dict[str, tuple[RouteResult, RouteResult]] = {}
    for order in orders:
        dest = order.destination
        if dest not in routes_by_dest:
            outbound = route_fn(
                map_data, "DEPOT", dest, extra_blocked_edges=extra_blocked_edges
            )
            returning = route_fn(
                map_data, dest, "DEPOT", extra_blocked_edges=extra_blocked_edges
            )
            routes_by_dest[dest] = (outbound, returning)
    return routes_by_dest


def trip_sort_key(order: Order) -> tuple[int, int, str]:
    """Scheduling heuristic: sort a drone's trips by (deadline, priority, order_id)."""
    return (order.deadline, PRIORITY_RANK[order.priority], order.order_id)


def schedule_drone_trips(
    drone: Drone,
    assigned_orders: list[Order],
    routes_by_dest: dict[str, tuple[RouteResult, RouteResult]],
    start_time: float = 0.0,
    config: BatteryConfig | None = None,
) -> list[Assignment] | None:
    """Simulate a drone's assigned trips sequentially and verify all constraints.

    Scheduling heuristic: trips for a single drone are ordered by
    (deadline, priority, order_id) so earlier deadlines run first without
    searching every trip permutation.
    """
    if drone.status != DroneStatus.AVAILABLE or drone.current_mission_id is not None:
        return None

    cfg = config or BatteryConfig()
    ordered_trips = sorted(assigned_orders, key=trip_sort_key)
    free_time = float(start_time)
    schedule: list[Assignment] = []

    for trip_index, order in enumerate(ordered_trips):
        outbound_res, return_res = routes_by_dest[order.destination]
        if not outbound_res.found or not return_res.found:
            return None

        outbound_km = outbound_res.cost
        return_km = return_res.cost

        if trip_index == 0:
            initial_check = check_feasibility(
                drone, order, outbound_km, return_km, start_time=free_time, config=cfg
            )
            # First trip uses initial battery, charging to 100% first only if needed.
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
            # After each completed trip, the drone has recharged to 100% at DEPOT.
            sim_drone = drone.model_copy(update={"battery": 100.0})
            trip_check = check_feasibility(
                sim_drone, order, outbound_km, return_km, start_time=free_time, config=cfg
            )

        if not trip_check.feasible:
            return None

        outbound_mins = travel_minutes(outbound_km, drone.speed_kmh)
        return_mins = travel_minutes(return_km, drone.speed_kmh)
        return_arrival = trip_check.arrival_time + return_mins

        remaining_battery = sim_drone.battery - trip_check.energy_needed
        recharge_mins = charging_minutes(remaining_battery, 100.0, config=cfg)
        free_time = return_arrival + recharge_mins

        schedule.append(
            Assignment(
                order_id=order.order_id,
                drone_id=drone.drone_id,
                route=list(outbound_res.route),
                return_route=list(return_res.route),
                distance=outbound_km + return_km,
                estimated_time=outbound_mins + return_mins,
                estimated_energy=trip_check.energy_needed,
                departure_time=trip_check.departure_time,
                arrival_time=trip_check.arrival_time,
            )
        )

    return schedule


def explain_standalone_failure(
    order: Order,
    eligible_drones: list[Drone],
    routes_by_dest: dict[str, tuple[RouteResult, RouteResult]],
    start_time: float = 0.0,
    config: BatteryConfig | None = None,
) -> str:
    """Return a clear reason why no single drone can serve this order."""
    outbound_res, return_res = routes_by_dest[order.destination]
    if not outbound_res.found or not return_res.found:
        return f"unreachable: no valid route to {order.destination}"

    if not eligible_drones:
        return "no available drones without an active mission"

    cfg = config or BatteryConfig()
    outbound_km = outbound_res.cost
    return_km = return_res.cost

    carry_drones = [d for d in eligible_drones if d.can_carry(order.weight_kg)]
    if not carry_drones:
        return f"too heavy: {order.weight_kg} kg exceeds every available drone payload"

    battery_failures = 0
    deadline_failures = 0
    for drone in carry_drones:
        # Check if even a 100% charged drone at start_time has enough battery vs deadline.
        full_drone = drone.model_copy(update={"battery": 100.0})
        full_check = check_feasibility(
            full_drone, order, outbound_km, return_km, start_time=start_time, config=cfg
        )
        has_battery_issue = any("battery" in r for r in full_check.reasons)
        has_deadline_issue = any("deadline" in r for r in full_check.reasons)

        if has_battery_issue:
            battery_failures += 1
        elif has_deadline_issue:
            deadline_failures += 1
        else:
            # 100% works, so pre-charging from drone.battery pushed arrival past deadline.
            battery_failures += 1

    if deadline_failures == len(carry_drones):
        return f"deadline alone impossible: cannot reach {order.destination} by t={order.deadline}"
    if battery_failures == len(carry_drones):
        return "battery: insufficient battery capacity (including 20% safety reserve)"
    return "battery or deadline constraint cannot be met by any available drone"


def explain_conflict_failure(feasible_drones: list[str], hit_limit: bool) -> str:
    """Return a clear reason why a standalone-feasible order was left unassigned."""
    if hit_limit:
        return "not assigned within the search limit"
    if len(feasible_drones) == 1:
        drone_text = f"drone {feasible_drones[0]} could serve it"
    else:
        drone_text = f"drones {', '.join(feasible_drones)} could serve it"
    return (
        f"feasible alone ({drone_text}), but in the best allocation found "
        "every feasible drone's schedule is full: adding it would break a "
        "deadline or the battery reserve for another trip"
    )


def build_csp_problem(
    map_data: dict,
    drones: list[Drone],
    orders: list[Order],
    start_time: float = 0.0,
    config: BatteryConfig | None = None,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
    route_algorithm: str = "astar",
) -> dict:
    """Build CSP variables, domains, and precomputed route data."""
    cfg = config or BatteryConfig()
    routes_by_dest = compute_order_routes(
        map_data,
        orders,
        extra_blocked_edges=extra_blocked_edges,
        route_algorithm=route_algorithm,
    )

    eligible_drones = sorted(
        [
            d
            for d in drones
            if d.status == DroneStatus.AVAILABLE and d.current_mission_id is None
        ],
        key=lambda d: d.drone_id,
    )
    drone_map = {d.drone_id: d for d in eligible_drones}

    domains: dict[str, list[str]] = {}
    standalone_reasons: dict[str, str] = {}

    for order in orders:
        feasible_drone_ids: list[str] = []
        for drone in eligible_drones:
            if (
                schedule_drone_trips(
                    drone, [order], routes_by_dest, start_time=start_time, config=cfg
                )
                is not None
            ):
                feasible_drone_ids.append(drone.drone_id)

        if not feasible_drone_ids:
            standalone_reasons[order.order_id] = explain_standalone_failure(
                order, eligible_drones, routes_by_dest, start_time=start_time, config=cfg
            )
        # Try feasible drones first, "unassigned" last.
        domains[order.order_id] = feasible_drone_ids + ["unassigned"]

    return {
        "orders": list(orders),
        "eligible_drones": eligible_drones,
        "drone_map": drone_map,
        "domains": domains,
        "standalone_reasons": standalone_reasons,
        "routes_by_dest": routes_by_dest,
        "start_time": float(start_time),
        "config": cfg,
    }
