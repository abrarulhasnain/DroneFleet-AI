"""Tests for Hill Climbing schedule refinement."""
from algorithms.csp import build_csp_problem, schedule_drone_trips
from algorithms.hillclimb import run_hill_climbing
from simulation.loader import load_drones, load_map, load_orders


def test_hillclimb_never_worse_than_start():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    result = run_hill_climbing(map_data, drones, orders, max_iterations=100, seed=42)

    assert result.objective_after <= result.objective_before + 1e-9
    assert result.history[0] == result.objective_before
    assert result.history[-1] == result.objective_after
    # History should be monotonically non-increasing.
    for prev, curr in zip(result.history, result.history[1:]):
        assert curr <= prev + 1e-9


def test_hillclimb_preserves_all_hard_constraints():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    result = run_hill_climbing(map_data, drones, orders, max_iterations=100, seed=7)
    assert result.feasible is True

    problem = build_csp_problem(map_data, drones, orders)
    orders_by_id = {o.order_id: o for o in orders}
    by_drone: dict[str, list] = {}
    for assignment in result.assignments:
        by_drone.setdefault(assignment.drone_id, []).append(orders_by_id[assignment.order_id])

    for drone_id, assigned_orders in by_drone.items():
        drone = problem["drone_map"][drone_id]
        scheduled = schedule_drone_trips(
            drone,
            assigned_orders,
            problem["routes_by_dest"],
            start_time=problem["start_time"],
            config=problem["config"],
        )
        assert scheduled is not None, f"Drone {drone_id} schedule violated hard constraints"


def test_hillclimb_is_deterministic_with_seed():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    res_a = run_hill_climbing(map_data, drones, orders, max_iterations=100, seed=123)
    res_b = run_hill_climbing(map_data, drones, orders, max_iterations=100, seed=123)

    assert res_a.objective_before == res_b.objective_before
    assert res_a.objective_after == res_b.objective_after
    assert res_a.iterations == res_b.iterations
    assert res_a.history == res_b.history
    assert [(a.order_id, a.drone_id) for a in res_a.assignments] == [
        (a.order_id, a.drone_id) for a in res_b.assignments
    ]
