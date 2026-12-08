from itertools import product

import pytest

from algorithms.backtracking import solve_csp
from algorithms.csp import compute_order_routes, schedule_drone_trips
from algorithms.graph import euclidean_distance
from simulation.battery import (
    BatteryConfig,
    charging_minutes,
    round_trip_energy,
    travel_minutes,
)
from simulation.drone import Drone, DroneStatus
from simulation.loader import load_all, load_map
from simulation.order import Order, Priority


def make_drone(drone_id="D1", **changes):
    data = dict(
        drone_id=drone_id,
        name=f"Sim-{drone_id}",
        current_position=(0.0, 0.0),
        battery=100.0,
        max_payload_kg=5.0,
        speed_kmh=60.0,
        status=DroneStatus.AVAILABLE,
        current_mission_id=None,
    )
    return Drone(**(data | changes))


def make_order(order_id="O1", **changes):
    data = dict(
        order_id=order_id,
        description="Medical kit",
        destination="HOSP_1",
        weight_kg=1.5,
        priority=Priority.NORMAL,
        release_time=0,
        deadline=40,
    )
    return Order(**(data | changes))


def _path_distance(nodes: dict, route: list[str], allowed_edges: set[tuple[str, str]]) -> float:
    total = 0.0
    for a, b in zip(route, route[1:]):
        assert tuple(sorted((a, b))) in allowed_edges
        total += euclidean_distance(nodes, a, b)
    return total


def test_csp_feasible_delivery():
    map_data = load_map()
    drones = [make_drone("D1")]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=2.0, deadline=30)]

    result = solve_csp(map_data, drones, orders)

    assert result.algorithm == "CSP + Backtracking + A*"
    assert result.search_completed is True
    assert result.expanded_nodes >= 1
    assert result.execution_time_ms >= 0
    assert len(result.assignments) == 1
    assert result.unassigned_orders == []

    a = result.assignments[0]
    assert a.order_id == "O1"
    assert a.drone_id == "D1"
    assert a.route == ["DEPOT", "N1", "HOSP_1"]
    assert a.return_route == ["HOSP_1", "N1", "DEPOT"]
    assert a.distance > 0
    assert a.estimated_time > 0
    assert a.estimated_energy > 0
    assert a.departure_time == pytest.approx(0.0)
    assert a.arrival_time <= 30


def test_csp_overweight_unassigned():
    map_data = load_map()
    drones = [make_drone("D1", max_payload_kg=3.0)]
    orders = [make_order("O1", weight_kg=4.5)]

    result = solve_csp(map_data, drones, orders)

    assert result.assignments == []
    assert len(result.unassigned_orders) == 1
    assert "too heavy" in result.unassigned_orders[0].reason


def test_csp_insufficient_battery_unassigned():
    map_data = load_map()
    cfg = BatteryConfig()

    # Case 1: round-trip energy + 20% reserve exceeds 100% even at full charge.
    drones = [make_drone("D1", battery=100.0, max_payload_kg=25.0)]
    orders = [make_order("O1", destination="CLINIC_1", weight_kg=20.0, deadline=120)]
    res_over_100 = solve_csp(map_data, drones, orders, config=cfg)
    assert res_over_100.assignments == []
    assert "battery" in res_over_100.unassigned_orders[0].reason

    # Case 2: initial battery is too low and charging takes too long before deadline.
    low_drone = [make_drone("D1", battery=20.0, speed_kmh=60.0)]
    tight_order = [make_order("O2", destination="HOSP_1", weight_kg=1.0, deadline=15)]
    res_low = solve_csp(map_data, low_drone, tight_order, config=cfg)
    assert res_low.assignments == []
    assert "battery" in res_low.unassigned_orders[0].reason


def test_csp_unreachable_unassigned():
    map_data = load_map()
    drones = [make_drone("D1")]
    orders = [make_order("O1", destination="RURAL_3", deadline=100)]

    result = solve_csp(map_data, drones, orders)

    assert result.assignments == []
    assert "unreachable" in result.unassigned_orders[0].reason


def test_csp_multiple_critical_orders_competing():
    map_data = load_map()
    # One drone with tight deadlines: can serve at most one of O1/O2, plus O3 is normal.
    drones = [make_drone("D1", speed_kmh=60.0)]
    orders = [
        make_order("O1", destination="HOSP_1", priority=Priority.CRITICAL, release_time=0, deadline=10),
        make_order("O2", destination="HOSP_2", priority=Priority.CRITICAL, release_time=0, deadline=10),
        make_order("O3", destination="EMER_1", priority=Priority.NORMAL, release_time=0, deadline=10),
    ]

    result = solve_csp(map_data, drones, orders)

    assert result.search_completed is True
    assert len(result.assignments) == 1
    assert result.assignments[0].order_id in {"O1", "O2"}
    assert len(result.unassigned_orders) == 2


def test_csp_all_drones_unavailable():
    map_data = load_map()
    drones = [
        make_drone("D1", status=DroneStatus.CHARGING),
        make_drone("D2", status=DroneStatus.UNAVAILABLE),
    ]
    orders = [make_order("O1")]

    result = solve_csp(map_data, drones, orders)

    assert result.assignments == []
    assert "no available drones" in result.unassigned_orders[0].reason


def test_csp_impossible_deadline_unassigned():
    map_data = load_map()
    drones = [make_drone("D1", speed_kmh=60.0)]
    # DEPOT -> CLINIC_1 is ~7.73 km (~7.73 min at 60 km/h), deadline window is 3 min.
    orders = [make_order("O1", destination="CLINIC_1", release_time=10, deadline=13)]

    result = solve_csp(map_data, drones, orders)

    assert result.assignments == []
    assert "deadline alone impossible" in result.unassigned_orders[0].reason


def test_csp_drone_with_active_mission_excluded():
    map_data = load_map()
    drones = [make_drone("D1", status=DroneStatus.AVAILABLE, current_mission_id="M99")]
    orders = [make_order("O1")]

    result = solve_csp(map_data, drones, orders)

    assert result.assignments == []
    assert "no available drones" in result.unassigned_orders[0].reason


def test_csp_no_overlapping_trips():
    map_data = load_map()
    cfg = BatteryConfig()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [
        make_order("O1", destination="HOSP_1", weight_kg=1.0, release_time=0, deadline=20),
        make_order("O2", destination="HOSP_2", weight_kg=1.0, release_time=0, deadline=50),
    ]

    result = solve_csp(map_data, drones, orders, config=cfg)

    assert len(result.assignments) == 2
    first, second = sorted(result.assignments, key=lambda a: a.departure_time)
    first_outbound = first.arrival_time - first.departure_time
    first_return = first.estimated_time - first_outbound
    first_return_arrival = first.arrival_time + first_return
    recharge_needed = charging_minutes(100.0 - first.estimated_energy, 100.0, config=cfg)

    assert second.departure_time >= first_return_arrival + recharge_needed - 1e-9


def test_csp_no_order_assigned_twice():
    map_data = load_map()
    drones = [make_drone("D1"), make_drone("D2")]
    orders = [make_order(f"O{i}", deadline=60) for i in range(1, 6)]

    result = solve_csp(map_data, drones, orders)

    assigned_ids = [a.order_id for a in result.assignments]
    unassigned_ids = [u.order_id for u in result.unassigned_orders]
    assert len(assigned_ids) == len(set(assigned_ids))
    assert set(assigned_ids).isdisjoint(unassigned_ids)
    assert len(assigned_ids) + len(unassigned_ids) == len(orders)


def test_csp_max_nodes_limit_respected():
    map_data, drones, orders = load_all()

    result = solve_csp(map_data, drones, orders, max_nodes=3)

    assert result.expanded_nodes <= 3
    assert result.search_completed is False


def test_csp_conflict_reason_feasible_alone_schedule_full():
    map_data = load_map()

    # Single feasible drone: O1 and O2 cannot both fit before t=10 on D1.
    drones_single = [make_drone("D1", speed_kmh=60.0)]
    orders_single = [
        make_order("O1", destination="HOSP_1", priority=Priority.CRITICAL, release_time=0, deadline=10),
        make_order("O2", destination="HOSP_2", priority=Priority.NORMAL, release_time=0, deadline=10),
    ]
    res_single = solve_csp(map_data, drones_single, orders_single)
    assert res_single.search_completed is True
    assert [a.order_id for a in res_single.assignments] == ["O1"]
    assert len(res_single.unassigned_orders) == 1
    assert res_single.unassigned_orders[0].order_id == "O2"
    assert res_single.unassigned_orders[0].reason == (
        "feasible alone (drone D1 could serve it), but in the best allocation found "
        "every feasible drone's schedule is full: adding it would break a "
        "deadline or the battery reserve for another trip"
    )

    # Multiple feasible drones: O3 is feasible on both D1 and D2 alone, but both are full.
    drones_multi = [make_drone("D1", speed_kmh=60.0), make_drone("D2", speed_kmh=60.0)]
    orders_multi = [
        make_order("O1", destination="HOSP_1", priority=Priority.CRITICAL, release_time=0, deadline=10),
        make_order("O2", destination="HOSP_2", priority=Priority.CRITICAL, release_time=0, deadline=10),
        make_order("O3", destination="EMER_1", priority=Priority.NORMAL, release_time=0, deadline=10),
    ]
    res_multi = solve_csp(map_data, drones_multi, orders_multi)
    assert res_multi.search_completed is True
    assert len(res_multi.unassigned_orders) == 1
    assert res_multi.unassigned_orders[0].order_id == "O3"
    assert res_multi.unassigned_orders[0].reason == (
        "feasible alone (drones D1, D2 could serve it), but in the best allocation found "
        "every feasible drone's schedule is full: adding it would break a "
        "deadline or the battery reserve for another trip"
    )


def test_csp_search_limit_reason():
    map_data, drones, orders = load_all()

    result = solve_csp(map_data, drones, orders, max_nodes=3)

    assert result.search_completed is False
    reasons = {u.order_id: u.reason for u in result.unassigned_orders}
    # Standalone-infeasible orders still report their specific standalone reason.
    assert "too heavy" in reasons["O18"]
    assert "unreachable" in reasons["O19"]
    assert "deadline alone impossible" in reasons["O20"]
    # Standalone-feasible orders left unassigned under max_nodes report the search limit reason.
    limit_reasons = [
        r for oid, r in reasons.items() if oid not in {"O18", "O19", "O20"}
    ]
    assert len(limit_reasons) > 0
    assert all(r == "not assigned within the search limit" for r in limit_reasons)
    assert all("optimal" not in r.lower() for r in reasons.values())


@pytest.mark.parametrize(
    "order_ids",
    [
        ["O1", "O2", "O3", "O4", "O5", "O6"],
        ["O2", "O4", "O7", "O11", "O13", "O16"],
    ],
)
def test_csp_matches_bruteforce_on_real_subsets(order_ids):
    map_data, drones, all_orders = load_all()
    order_map = {o.order_id: o for o in all_orders}
    subset = [order_map[oid] for oid in order_ids]
    routes_by_dest = compute_order_routes(map_data, subset)
    drone_map = {d.drone_id: d for d in drones}

    # Memoize deterministic schedule_drone_trips by (drone_id, sorted order_ids)
    # so full 6^6 enumeration completes quickly while checking every assignment.
    cache: dict[tuple[str, tuple[str, ...]], bool] = {}

    def is_valid_for_drone(drone_id: str, assigned: list[Order]) -> bool:
        if not assigned:
            return True
        key = (drone_id, tuple(sorted(o.order_id for o in assigned)))
        if key not in cache:
            cache[key] = (
                schedule_drone_trips(drone_map[drone_id], assigned, routes_by_dest)
                is not None
            )
        return cache[key]

    choices = [d.drone_id for d in drones] + [None]
    best_tuple = (0, 0, 0)
    for combo in product(choices, repeat=len(subset)):
        by_drone: dict[str, list[Order]] = {d.drone_id: [] for d in drones}
        assigned_orders: list[Order] = []
        for order, choice in zip(subset, combo):
            if choice is not None:
                by_drone[choice].append(order)
                assigned_orders.append(order)

        if all(is_valid_for_drone(d_id, lst) for d_id, lst in by_drone.items()):
            score = (
                sum(1 for o in assigned_orders if o.priority == Priority.CRITICAL),
                sum(1 for o in assigned_orders if o.priority == Priority.URGENT),
                sum(1 for o in assigned_orders if o.priority == Priority.NORMAL),
            )
            if score > best_tuple:
                best_tuple = score

    result = solve_csp(map_data, drones, subset)
    assert result.search_completed is True
    csp_orders = [order_map[a.order_id] for a in result.assignments]
    csp_tuple = (
        sum(1 for o in csp_orders if o.priority == Priority.CRITICAL),
        sum(1 for o in csp_orders if o.priority == Priority.URGENT),
        sum(1 for o in csp_orders if o.priority == Priority.NORMAL),
    )
    assert csp_tuple == best_tuple


def test_csp_real_data_maximality_for_feasible_unassigned():
    map_data, drones, orders = load_all()
    order_map = {o.order_id: o for o in orders}
    routes_by_dest = compute_order_routes(map_data, orders)

    result = solve_csp(map_data, drones, orders)
    assert result.search_completed is True

    scheduled_by_drone: dict[str, list[Order]] = {d.drone_id: [] for d in drones}
    for assignment in result.assignments:
        scheduled_by_drone[assignment.drone_id].append(order_map[assignment.order_id])

    feasible_unassigned = [
        u for u in result.unassigned_orders if u.reason.startswith("feasible alone")
    ]
    assert len(feasible_unassigned) > 0

    for u in feasible_unassigned:
        candidate = order_map[u.order_id]
        for drone in drones:
            assert (
                schedule_drone_trips(
                    drone,
                    scheduled_by_drone[drone.drone_id] + [candidate],
                    routes_by_dest,
                )
                is None
            )


def test_csp_real_data_and_validate_every_constraint():
    map_data, drones, orders = load_all()
    cfg = BatteryConfig()
    result = solve_csp(map_data, drones, orders, config=cfg)

    nodes = map_data["nodes"]
    blocked = {tuple(sorted(e)) for e in map_data.get("blocked_edges", [])}
    allowed_edges = {
        tuple(sorted(e)) for e in map_data["edges"] if tuple(sorted(e)) not in blocked
    }
    drone_map = {d.drone_id: d for d in drones}
    order_map = {o.order_id: o for o in orders}

    # Every order appears exactly once across assignments + unassigned_orders.
    assigned_ids = [a.order_id for a in result.assignments]
    unassigned_ids = [u.order_id for u in result.unassigned_orders]
    assert len(assigned_ids) == len(set(assigned_ids))
    assert len(unassigned_ids) == len(set(unassigned_ids))
    assert set(assigned_ids).isdisjoint(unassigned_ids)
    assert set(assigned_ids) | set(unassigned_ids) == set(order_map.keys())

    # Known Phase 2 edge cases must remain unassigned with clear reasons.
    unassigned_reasons = {u.order_id: u.reason for u in result.unassigned_orders}
    assert "too heavy" in unassigned_reasons["O18"]
    assert "unreachable" in unassigned_reasons["O19"]
    assert "deadline" in unassigned_reasons["O20"]

    # Validate each drone's sequential schedule independently.
    trips_by_drone: dict[str, list] = {d.drone_id: [] for d in drones}
    for assignment in result.assignments:
        trips_by_drone[assignment.drone_id].append(assignment)

    for drone_id, trips in trips_by_drone.items():
        drone = drone_map[drone_id]
        if not trips:
            continue
        assert drone.status == DroneStatus.AVAILABLE
        assert drone.current_mission_id is None

        trips.sort(key=lambda a: a.departure_time)
        free_time = 0.0

        for idx, trip in enumerate(trips):
            order = order_map[trip.order_id]

            # Payload constraint
            assert order.weight_kg <= drone.max_payload_kg

            # Route validity and restricted-node exclusion
            assert trip.route[0] == "DEPOT"
            assert trip.route[-1] == order.destination
            assert trip.return_route[0] == order.destination
            assert trip.return_route[-1] == "DEPOT"
            assert "RZ_1" not in trip.route
            assert "RZ_1" not in trip.return_route

            outbound_km = _path_distance(nodes, trip.route, allowed_edges)
            return_km = _path_distance(nodes, trip.return_route, allowed_edges)
            assert trip.distance == pytest.approx(outbound_km + return_km)

            # Battery and timing constraints
            expected_energy = round_trip_energy(outbound_km, return_km, order.weight_kg, config=cfg)
            assert trip.estimated_energy == pytest.approx(expected_energy)

            if idx == 0:
                if drone.battery - expected_energy + 1e-9 >= cfg.safety_reserve:
                    start_battery = drone.battery
                    ready_time = free_time
                else:
                    start_battery = 100.0
                    ready_time = free_time + charging_minutes(drone.battery, 100.0, config=cfg)
            else:
                start_battery = 100.0
                ready_time = free_time

            assert start_battery - expected_energy + 1e-9 >= cfg.safety_reserve

            outbound_mins = travel_minutes(outbound_km, drone.speed_kmh)
            return_mins = travel_minutes(return_km, drone.speed_kmh)
            assert trip.estimated_time == pytest.approx(outbound_mins + return_mins)
            assert trip.departure_time >= max(ready_time, order.release_time) - 1e-9
            assert trip.arrival_time == pytest.approx(trip.departure_time + outbound_mins)
            assert trip.arrival_time <= order.deadline + 1e-9

            # Next trip cannot depart before return + recharge to 100%.
            return_arrival = trip.arrival_time + return_mins
            recharge_mins = charging_minutes(start_battery - expected_energy, 100.0, config=cfg)
            free_time = return_arrival + recharge_mins
