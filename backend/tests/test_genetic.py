"""Tests for the Genetic Algorithm schedule optimizer."""
from algorithms.genetic import run_genetic_algorithm
from simulation.loader import load_drones, load_map, load_orders


def test_genetic_is_reproducible_with_seed():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    res_a = run_genetic_algorithm(
        map_data, drones, orders, population_size=20, generations=25, seed=99
    )
    res_b = run_genetic_algorithm(
        map_data, drones, orders, population_size=20, generations=25, seed=99
    )

    assert res_a.best_cost == res_b.best_cost
    assert res_a.best_fitness == res_b.best_fitness
    assert res_a.history == res_b.history
    assert [(a.order_id, a.drone_id) for a in res_a.best_assignment] == [
        (a.order_id, a.drone_id) for a in res_b.best_assignment
    ]


def test_genetic_best_fitness_never_decreases():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    res = run_genetic_algorithm(
        map_data, drones, orders, population_size=25, generations=30, seed=42
    )

    assert len(res.history) == 30
    best_values = [entry["best_fitness"] for entry in res.history]
    for prev, curr in zip(best_values, best_values[1:]):
        assert curr >= prev - 1e-12


def test_genetic_best_solution_is_feasible_on_default_dataset():
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    res = run_genetic_algorithm(
        map_data, drones, orders, population_size=40, generations=60, seed=42
    )

    assert res.feasible is True
    assert len(res.best_assignment) > 0
