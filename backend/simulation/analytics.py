"""Pure-Python analytics computed from real CSP and Simulator results."""
from algorithms.csp import CSPResult
from simulation.battery import (
    BatteryConfig,
    charging_minutes,
    round_trip_energy,
    travel_minutes,
)
from simulation.drone import Drone
from simulation.order import Order

TOL = 1e-6


def _validate_constraints(
    drones: list[Drone],
    orders: list[Order],
    csp_result: CSPResult,
    sim_state: dict,
    config: BatteryConfig,
) -> list[str]:
    """Re-validate planned CSP assignments and simulated outcomes."""
    violations: list[str] = []
    drone_map = {d.drone_id: d for d in drones}
    order_map = {o.order_id: o for o in orders}

    # 1. Validate planned CSP assignments per drone.
    by_drone: dict[str, list] = {d.drone_id: [] for d in drones}
    for a in csp_result.assignments:
        by_drone.setdefault(a.drone_id, []).append(a)

    for d_id, trips in by_drone.items():
        if not trips:
            continue
        drone = drone_map[d_id]
        trips.sort(key=lambda x: x.departure_time)
        free_time = 0.0

        for idx, trip in enumerate(trips):
            order = order_map[trip.order_id]
            if not drone.can_carry(order.weight_kg):
                violations.append(
                    f"Planned payload violation: {trip.order_id} ({order.weight_kg} kg) on {d_id}"
                )

            if trip.arrival_time > order.deadline + TOL:
                violations.append(
                    f"Planned deadline violation: {trip.order_id} arrives {trip.arrival_time:.2f} > {order.deadline}"
                )

            start_bat = (
                drone.battery
                if (idx == 0 and drone.battery - trip.estimated_energy + TOL >= config.safety_reserve)
                else 100.0
            )
            if start_bat - trip.estimated_energy + TOL < config.safety_reserve:
                violations.append(
                    f"Planned battery reserve violation: {trip.order_id} on {d_id}"
                )

            if idx == 0 and start_bat == 100.0 and drone.battery < 100.0:
                ready = free_time + charging_minutes(drone.battery, 100.0, config=config)
            else:
                ready = free_time

            if trip.departure_time < max(ready, order.release_time) - TOL:
                violations.append(
                    f"Planned overlap/release violation: {trip.order_id} on {d_id}"
                )

            outbound_mins = trip.arrival_time - trip.departure_time
            return_mins = trip.estimated_time - outbound_mins
            return_arrival = trip.arrival_time + return_mins
            recharge_mins = charging_minutes(
                max(0.0, start_bat - trip.estimated_energy), 100.0, config=config
            )
            free_time = return_arrival + recharge_mins

    # 2. Validate simulated mission outcomes (late deliveries are flagged, not violations).
    sim_by_drone: dict[str, list[dict]] = {d.drone_id: [] for d in drones}
    csp_by_order = {a.order_id: a for a in csp_result.assignments}
    for m in sim_state.get("missions", []):
        sim_by_drone.setdefault(m["drone_id"], []).append(m)

    for d_id, m_list in sim_by_drone.items():
        if not m_list:
            continue
        drone = drone_map[d_id]
        # Order by CSP departure time to match simulated execution order.
        m_list.sort(key=lambda m: csp_by_order[m["order_id"]].departure_time)
        prev_delivered_at = -1.0

        for idx, m in enumerate(m_list):
            order = order_map[m["order_id"]]
            if not drone.can_carry(order.weight_kg):
                violations.append(
                    f"Simulated payload violation: {m['order_id']} on {d_id}"
                )

            if m["state"] == "completed":
                a = csp_by_order[m["order_id"]]
                start_bat = (
                    drone.battery
                    if (idx == 0 and drone.battery - a.estimated_energy + TOL >= config.safety_reserve)
                    else 100.0
                )
                if start_bat - m["energy_used"] + TOL < config.safety_reserve:
                    violations.append(
                        f"Simulated battery reserve violation: {m['order_id']} on {d_id}"
                    )

            if m["delivered_at"] is not None:
                if m["delivered_at"] <= prev_delivered_at + TOL:
                    violations.append(
                        f"Simulated overlapping trips on {d_id} around {m['order_id']}"
                    )
                prev_delivered_at = m["delivered_at"]

    return violations


def compute_analytics(
    drones: list[Drone],
    orders: list[Order],
    csp_result: CSPResult,
    sim_state: dict,
    config: BatteryConfig | None = None,
) -> dict:
    """Compute real analytics from CSPResult and Simulator state."""
    cfg = config or BatteryConfig()
    order_map = {o.order_id: o for o in orders}

    total_orders = len(orders)
    assigned = len(csp_result.assignments)
    unassigned = len(csp_result.unassigned_orders)

    missions = sim_state.get("missions", [])
    delivered_missions = [m for m in missions if m.get("delivered_at") is not None]
    completed_deliveries = len(delivered_missions)
    late_deliveries = sum(1 for m in missions if m.get("late"))

    planned_distance_km = sum(a.distance for a in csp_result.assignments)
    actual_distance_km = sum(m.get("distance_flown", 0.0) for m in missions)
    planned_energy_pct = sum(a.estimated_energy for a in csp_result.assignments)
    actual_energy_pct = sum(m.get("energy_used", 0.0) for m in missions)

    # Average delivery time: delivered_at minus order.release_time across delivered orders.
    # Returns None when no deliveries have completed yet.
    if delivered_missions:
        total_delivery_time = sum(
            m["delivered_at"] - order_map[m["order_id"]].release_time
            for m in delivered_missions
        )
        average_delivery_time: float | None = total_delivery_time / len(delivered_missions)
    else:
        average_delivery_time = None

    assignment_success_rate = (assigned / total_orders) if total_orders > 0 else 0.0
    violation_details = _validate_constraints(
        drones, orders, csp_result, sim_state, cfg
    )

    return {
        "total_orders": total_orders,
        "assigned": assigned,
        "unassigned": unassigned,
        "completed_deliveries": completed_deliveries,
        "late_deliveries": late_deliveries,
        "planned_distance_km": planned_distance_km,
        "actual_distance_km": actual_distance_km,
        "planned_energy_pct": planned_energy_pct,
        "actual_energy_pct": actual_energy_pct,
        "average_delivery_time": average_delivery_time,
        "assignment_success_rate": assignment_success_rate,
        "csp_execution_time_ms": csp_result.execution_time_ms,
        "expanded_nodes": csp_result.expanded_nodes,
        "search_completed": csp_result.search_completed,
        "constraint_violations": len(violation_details),
        "violation_details": violation_details,
    }
