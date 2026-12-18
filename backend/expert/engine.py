"""Forward-chaining Expert System engine mirroring expert/rules.pl."""
from pathlib import Path
import shutil
import subprocess

from algorithms.csp import compute_order_routes
from simulation.battery import BatteryConfig, round_trip_energy, travel_minutes
from simulation.drone import Drone
from simulation.loader import load_drones, load_map, load_orders
from simulation.order import Order, Priority

RULES_PL_PATH = Path(__file__).resolve().parent / "rules.pl"

PRIORITY_RANK_MAP = {
    Priority.CRITICAL: 3,
    Priority.URGENT: 2,
    Priority.NORMAL: 1,
}

# Named knowledge-base rules with plain-English explanations and Prolog text.
RULES: list[dict[str, str]] = [
    {
        "name": "priority_rank",
        "explanation": "Ranks order urgency so critical (3) > urgent (2) > normal (1).",
        "prolog": (
            "priority_rank(critical, 3).\n"
            "priority_rank(urgent, 2).\n"
            "priority_rank(normal, 1)."
        ),
    },
    {
        "name": "can_carry",
        "explanation": "A drone can carry an order if its max payload (kg) >= order weight (kg).",
        "prolog": (
            "can_carry(D, O) :-\n"
            "    drone(D, Capacity, _, _),\n"
            "    order(O, Weight, _, _, _),\n"
            "    Capacity >= Weight."
        ),
    },
    {
        "name": "battery_ok",
        "explanation": "Remaining battery after the round trip must stay at or above the 20% safety reserve.",
        "prolog": (
            "battery_ok(D, O) :-\n"
            "    drone(D, _, Battery, _),\n"
            "    order(O, Weight, _, _, Dest),\n"
            "    route_distance(Dest, RoundTripKm),\n"
            "    HalfKm is RoundTripKm / 2.0,\n"
            "    Energy is HalfKm * (2.0 + Weight * 0.4) + HalfKm * 2.0,\n"
            "    Remaining is Battery - Energy,\n"
            "    Remaining >= 20.0."
        ),
    },
    {
        "name": "deadline_ok",
        "explanation": "Outbound flight duration at the drone's speed must not exceed the order deadline.",
        "prolog": (
            "deadline_ok(D, O) :-\n"
            "    drone(D, _, _, Speed),\n"
            "    order(O, _, _, Deadline, Dest),\n"
            "    route_distance(Dest, RoundTripKm),\n"
            "    OutboundKm is RoundTripKm / 2.0,\n"
            "    TravelMin is (OutboundKm / Speed) * 60.0,\n"
            "    TravelMin =< Deadline."
        ),
    },
    {
        "name": "destination_accessible",
        "explanation": "The destination node must exist, be reachable, and not be a restricted zone.",
        "prolog": (
            "destination_accessible(O) :-\n"
            "    order(O, _, _, _, Dest),\n"
            "    node_type(Dest, Type),\n"
            "    Type \\= restricted."
        ),
    },
    {
        "name": "eligible",
        "explanation": "A drone is eligible for an order when can_carry, battery_ok, deadline_ok, and destination_accessible all hold.",
        "prolog": (
            "eligible(D, O) :-\n"
            "    can_carry(D, O),\n"
            "    battery_ok(D, O),\n"
            "    deadline_ok(D, O),\n"
            "    destination_accessible(O)."
        ),
    },
    {
        "name": "needs_recharge",
        "explanation": "Advisory flag when a drone can carry the payload but lacks enough battery for the 20% reserve.",
        "prolog": (
            "needs_recharge(D, O) :-\n"
            "    can_carry(D, O),\n"
            "    \\+ battery_ok(D, O)."
        ),
    },
    {
        "name": "recommend",
        "explanation": "Recommends the eligible drone with the highest post-trip battery margin.",
        "prolog": "recommend(D, O) :- eligible(D, O).",
    },
]


def _check_swipl_available() -> bool:
    """Return True if SWI-Prolog (`swipl`) is installed and responds cleanly."""
    swipl = shutil.which("swipl")
    if not swipl or not RULES_PL_PATH.exists():
        return False
    try:
        proc = subprocess.run(
            [swipl, "-q", "-s", str(RULES_PL_PATH), "-g", "halt"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def build_facts(map_data: dict, drones: list[Drone], orders: list[Order]) -> dict:
    """Extract structured facts matching the predicates in expert/rules.pl."""
    drone_facts = [
        {
            "predicate": "drone",
            "id": d.drone_id,
            "capacity_kg": d.max_payload_kg,
            "battery_pct": d.battery,
            "speed_kmh": d.speed_kmh,
            "prolog": f"drone('{d.drone_id}', {d.max_payload_kg}, {d.battery}, {d.speed_kmh}).",
        }
        for d in sorted(drones, key=lambda item: item.drone_id)
    ]

    order_facts = [
        {
            "predicate": "order",
            "id": o.order_id,
            "weight_kg": o.weight_kg,
            "priority": o.priority.value,
            "deadline_min": o.deadline,
            "destination": o.destination,
            "prolog": (
                f"order('{o.order_id}', {o.weight_kg}, {o.priority.value}, "
                f"{o.deadline}, '{o.destination}')."
            ),
        }
        for o in sorted(orders, key=lambda item: item.order_id)
    ]

    blocked_edge_facts = [
        {
            "predicate": "blocked_edge",
            "from": edge[0],
            "to": edge[1],
            "prolog": f"blocked_edge('{edge[0]}', '{edge[1]}').",
        }
        for edge in map_data.get("blocked_edges", [])
    ]

    node_type_facts = [
        {
            "predicate": "node_type",
            "node": node_id,
            "type": info.get("type", "unknown"),
            "prolog": f"node_type('{node_id}', {info.get('type', 'unknown')}).",
        }
        for node_id, info in sorted(map_data.get("nodes", {}).items())
    ]

    return {
        "drones": drone_facts,
        "orders": order_facts,
        "blocked_edges": blocked_edge_facts,
        "node_types": node_type_facts,
    }


def get_knowledge_base(
    map_data: dict | None = None,
    drones: list[Drone] | None = None,
    orders: list[Order] | None = None,
) -> dict:
    """Return the advisory knowledge base (facts and rules) as readable JSON."""
    m = map_data if map_data is not None else load_map()
    d = drones if drones is not None else load_drones()
    o = orders if orders is not None else load_orders()

    return {
        "advisory_only": True,
        "prolog_file": "expert/rules.pl",
        "swipl_available": _check_swipl_available(),
        "facts": build_facts(m, d, o),
        "rules": RULES,
    }


def advise_orders(
    map_data: dict | None = None,
    drones: list[Drone] | None = None,
    orders: list[Order] | None = None,
    config: BatteryConfig | None = None,
) -> dict:
    """Run forward-chaining rule evaluation for every order and produce traces."""
    m = map_data if map_data is not None else load_map()
    d_list = drones if drones is not None else load_drones()
    o_list = orders if orders is not None else load_orders()
    cfg = config or BatteryConfig()

    routes_by_dest = compute_order_routes(m, o_list, route_algorithm="astar")
    nodes = m.get("nodes", {})

    sorted_drones = sorted(d_list, key=lambda item: item.drone_id)
    sorted_orders = sorted(
        o_list,
        key=lambda item: (-PRIORITY_RANK_MAP[item.priority], item.deadline, item.order_id),
    )

    recommendations: list[dict] = []

    for order in sorted_orders:
        prio_rank = PRIORITY_RANK_MAP[order.priority]
        outbound_res, return_res = routes_by_dest[order.destination]
        node_info = nodes.get(order.destination, {})
        node_type = node_info.get("type", "unknown")
        accessible = (
            node_type != "restricted" and outbound_res.found and return_res.found
        )

        outbound_km = outbound_res.cost if outbound_res.found else 0.0
        return_km = return_res.cost if return_res.found else 0.0

        eligible_candidates: list[tuple[float, float, str]] = []
        trace: list[dict] = []

        for drone in sorted_drones:
            rule_checks: list[dict] = []
            failure_reasons: list[str] = []

            # Rule 1: destination_accessible
            if accessible:
                rule_checks.append(
                    {
                        "rule": "destination_accessible",
                        "passed": True,
                        "reason": f"Destination {order.destination} ({node_type}) is reachable.",
                    }
                )
            else:
                reason = f"destination {order.destination} is restricted or unreachable"
                rule_checks.append(
                    {
                        "rule": "destination_accessible",
                        "passed": False,
                        "reason": reason,
                    }
                )
                failure_reasons.append(reason)

            # Rule 2: can_carry
            carry_ok = drone.can_carry(order.weight_kg)
            if carry_ok:
                rule_checks.append(
                    {
                        "rule": "can_carry",
                        "passed": True,
                        "reason": f"Payload {order.weight_kg} kg <= max {drone.max_payload_kg} kg.",
                    }
                )
            else:
                reason = (
                    f"weight {order.weight_kg} kg exceeds max payload "
                    f"{drone.max_payload_kg} kg"
                )
                rule_checks.append(
                    {"rule": "can_carry", "passed": False, "reason": reason}
                )
                failure_reasons.append(reason)

            # Rule 3: battery_ok
            if accessible:
                energy_needed = round_trip_energy(
                    outbound_km, return_km, order.weight_kg, config=cfg
                )
                remaining = drone.battery - energy_needed
                batt_ok = remaining + 1e-9 >= cfg.safety_reserve
                if batt_ok:
                    rule_checks.append(
                        {
                            "rule": "battery_ok",
                            "passed": True,
                            "reason": (
                                f"Remaining battery {remaining:.1f}% >= "
                                f"{cfg.safety_reserve:.0f}% reserve."
                            ),
                        }
                    )
                else:
                    reason = (
                        f"battery after round trip ({remaining:.1f}%) below "
                        f"{cfg.safety_reserve:.0f}% reserve"
                    )
                    rule_checks.append(
                        {"rule": "battery_ok", "passed": False, "reason": reason}
                    )
                    failure_reasons.append(reason)
            else:
                remaining = -1.0
                batt_ok = False
                rule_checks.append(
                    {
                        "rule": "battery_ok",
                        "passed": False,
                        "reason": "Cannot compute round-trip energy without a valid route.",
                    }
                )

            # Rule 4: deadline_ok
            if accessible:
                outbound_mins = travel_minutes(outbound_km, drone.speed_kmh)
                arrival_mins = float(order.release_time) + outbound_mins
                time_ok = arrival_mins <= order.deadline + 1e-9
                if time_ok:
                    rule_checks.append(
                        {
                            "rule": "deadline_ok",
                            "passed": True,
                            "reason": (
                                f"Arrival {arrival_mins:.1f} min <= deadline "
                                f"{order.deadline} min."
                            ),
                        }
                    )
                else:
                    reason = (
                        f"deadline {order.deadline} min cannot be met, "
                        f"needs {arrival_mins:.1f} min"
                    )
                    rule_checks.append(
                        {"rule": "deadline_ok", "passed": False, "reason": reason}
                    )
                    failure_reasons.append(reason)
            else:
                arrival_mins = float("inf")
                time_ok = False
                rule_checks.append(
                    {
                        "rule": "deadline_ok",
                        "passed": False,
                        "reason": "Cannot compute flight time without a valid route.",
                    }
                )

            is_eligible = accessible and carry_ok and batt_ok and time_ok
            needs_recharge = carry_ok and (not batt_ok)

            if is_eligible:
                eligible_candidates.append((-remaining, arrival_mins, drone.drone_id))
                summary = (
                    f"{drone.drone_id} eligible for {order.order_id}: "
                    f"remaining battery {remaining:.1f}%, arrival {arrival_mins:.1f} min."
                )
            else:
                joined = "; ".join(failure_reasons) if failure_reasons else "not eligible"
                summary = f"{drone.drone_id} rejected for {order.order_id}: {joined}."

            trace.append(
                {
                    "drone_id": drone.drone_id,
                    "eligible": is_eligible,
                    "needs_recharge": needs_recharge,
                    "recommended": False,
                    "rules": rule_checks,
                    "summary": summary,
                }
            )

        eligible_candidates.sort()
        recommended_drone = eligible_candidates[0][2] if eligible_candidates else None
        eligible_drones = [item[2] for item in eligible_candidates]

        if recommended_drone is not None:
            for entry in trace:
                if entry["drone_id"] == recommended_drone:
                    entry["recommended"] = True

        recommendations.append(
            {
                "order_id": order.order_id,
                "priority": order.priority.value,
                "priority_rank": prio_rank,
                "weight_kg": order.weight_kg,
                "deadline": order.deadline,
                "destination": order.destination,
                "eligible_drones": eligible_drones,
                "recommended_drone": recommended_drone,
                "trace": trace,
            }
        )

    return {
        "advisory_only": True,
        "engine": "swipl+python_trace" if _check_swipl_available() else "python_forward_chaining",
        "recommendations": recommendations,
    }
