from copy import deepcopy

import pytest

from algorithms.backtracking import solve_csp
from simulation.battery import BatteryConfig
from simulation.drone import Drone, DroneStatus
from simulation.loader import load_all, load_map
from simulation.order import Order, OrderStatus, Priority
from simulation.simulator import Simulator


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


def test_simulation_normal_full_mission_matches_csp():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=2.0, deadline=30)]
    csp_res = solve_csp(map_data, drones, orders)

    sim = Simulator(map_data, drones, orders, csp_res)
    mid_state = sim.step(3.0)
    assert mid_state["drones"][0]["status"] == "delivering"
    assert mid_state["drones"][0]["battery"] < 100.0
    assert mid_state["drones"][0]["assigned_order"] == "O1"
    assert len(mid_state["drones"][0]["remaining_route"]) >= 1
    assert 0.0 < mid_state["drones"][0]["progress"] <= 1.0

    final_state = sim.run_until_done(dt_minutes=0.5)
    m = final_state["missions"][0]
    a = csp_res.assignments[0]

    assert m["state"] == "completed"
    assert m["delivered_at"] == pytest.approx(a.arrival_time, abs=1e-6)
    assert m["energy_used"] == pytest.approx(a.estimated_energy, abs=1e-6)
    assert m["distance_flown"] == pytest.approx(a.distance, abs=1e-6)
    assert m["late"] is False
    assert final_state["orders"][0]["status"] == "delivered"
    assert final_state["drones"][0]["status"] == "available"
    assert final_state["drones"][0]["battery"] == pytest.approx(100.0)
    assert final_state["drones"][0]["current_position"] == [0.0, 0.0]


def test_simulation_dt_independence():
    map_data, drones, orders = load_all()
    csp_res = solve_csp(map_data, drones, orders)

    sim_fine = Simulator(map_data, drones, orders, csp_res)
    state_fine = sim_fine.run_until_done(dt_minutes=0.5)

    sim_coarse = Simulator(map_data, drones, orders, csp_res)
    state_coarse = sim_coarse.run_until_done(dt_minutes=5.0)

    for m1, m2 in zip(state_fine["missions"], state_coarse["missions"]):
        assert m1["order_id"] == m2["order_id"]
        assert m1["state"] == m2["state"]
        assert m1["delivered_at"] == pytest.approx(m2["delivered_at"], abs=1e-9)
        assert m1["late"] == m2["late"]
        assert m1["energy_used"] == pytest.approx(m2["energy_used"], abs=1e-9)
        assert m1["distance_flown"] == pytest.approx(m2["distance_flown"], abs=1e-9)


def test_simulation_late_delivery_flagged():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=1.0, deadline=10)]
    csp_res = solve_csp(map_data, drones, orders)

    # Simulate a slower drone speed after planning so delivery misses deadline=10.
    slow_drones = [make_drone("D1", battery=100.0, speed_kmh=20.0)]
    sim = Simulator(map_data, slow_drones, orders, csp_res)
    state = sim.run_until_done(dt_minutes=1.0)

    m = state["missions"][0]
    assert m["state"] == "completed"
    assert m["delivered_at"] > 10.0
    assert m["late"] is True
    assert state["orders"][0]["status"] == "delivered"
    assert "O1" in state["late_deliveries"]


def test_simulation_block_edge_detour_and_late_by_detour():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    # DEPOT -> N1 -> HOSP_1 is ~6.43 km (~6.43 min); deadline=8 allows direct route
    # but detour via N2 -> N1 -> HOSP_1 takes longer than 8 min.
    orders = [make_order("O1", destination="HOSP_1", weight_kg=1.0, deadline=8)]
    csp_res = solve_csp(map_data, drones, orders)
    assert len(csp_res.assignments) == 1

    sim = Simulator(map_data, drones, orders, csp_res)
    sim.step(1.0)  # Mid-edge on DEPOT -> N1
    sim.block_edge("N1", "HOSP_1")
    state = sim.run_until_done(dt_minutes=0.5)

    m = state["missions"][0]
    assert m["state"] == "completed"
    assert m["late"] is True
    assert state["orders"][0]["status"] == "delivered"
    assert any(e["type"] == "replanned" for e in state["events"])


def test_simulation_block_edge_no_route_fails_and_returns_home():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="CLINIC_1", weight_kg=1.0, deadline=30)]
    csp_res = solve_csp(map_data, drones, orders)

    sim = Simulator(map_data, drones, orders, csp_res)
    sim.step(1.0)  # On DEPOT -> N1
    # N4-CLINIC_1 is already blocked in map.json; block the remaining two edges to CLINIC_1.
    sim.block_edge("N1", "CLINIC_1")
    sim.block_edge("HOSP_1", "CLINIC_1")
    state = sim.run_until_done(dt_minutes=0.5)

    m = state["missions"][0]
    assert m["state"] == "failed"
    assert m["failure_reason"] is not None
    assert state["orders"][0]["status"] == "failed"
    assert state["drones"][0]["status"] == "available"
    assert state["drones"][0]["current_position"] == [0.0, 0.0]


def test_simulation_block_edge_stranded_drone():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=1.0, deadline=30)]
    csp_res = solve_csp(map_data, drones, orders)

    sim = Simulator(map_data, drones, orders, csp_res)
    # Advance past arrival at HOSP_1 so drone is on HOSP_1 -> N1 returning.
    sim.step(7.0)
    # Block every edge into DEPOT so no route home exists.
    sim.block_edge("DEPOT", "N1")
    sim.block_edge("DEPOT", "N2")
    sim.block_edge("DEPOT", "N3")
    sim.block_edge("DEPOT", "N4")
    state = sim.get_state()

    assert state["missions"][0]["state"] == "failed"
    assert state["drones"][0]["status"] == "unavailable"
    assert any(e["type"] == "drone_stranded" for e in state["events"])


def test_simulation_block_edge_on_assigned_and_returning_missions():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=1.0, release_time=5, deadline=30)]
    csp_res = solve_csp(map_data, drones, orders)

    # Block edge before departure_time=5 (ASSIGNED, not yet started).
    sim1 = Simulator(map_data, drones, orders, csp_res)
    sim1.step(1.0)
    sim1.block_edge("DEPOT", "N1")
    s1 = sim1.run_until_done(dt_minutes=0.5)
    assert s1["missions"][0]["state"] == "completed"
    assert any(e["type"] == "replanned" for e in s1["events"])

    # Block edge on RETURNING route while drone is returning from HOSP_1.
    sim2 = Simulator(map_data, drones, orders, csp_res)
    sim2.step(12.0)  # Departed at 5, arrived ~11.43, now returning HOSP_1 -> N1
    assert sim2.get_state()["drones"][0]["status"] == "returning"
    sim2.block_edge("DEPOT", "N1")
    s2 = sim2.run_until_done(dt_minutes=0.5)
    assert s2["missions"][0]["state"] == "completed"
    assert s2["drones"][0]["current_position"] == [0.0, 0.0]


def test_simulation_reset_and_pause_resume():
    map_data = load_map()
    drones = [make_drone("D1", battery=100.0, speed_kmh=60.0)]
    orders = [make_order("O1", destination="HOSP_1", weight_kg=1.0, deadline=30)]
    csp_res = solve_csp(map_data, drones, orders)

    sim = Simulator(map_data, drones, orders, csp_res)
    sim.pause()
    paused_state = sim.step(3.0)
    assert paused_state["current_time"] == 0.0
    assert paused_state["paused"] is True

    sim.resume()
    sim.step(3.0)
    assert sim.get_state()["current_time"] == 3.0
    assert len(sim.get_state()["events"]) > 0

    sim.reset()
    reset_state = sim.get_state()
    assert reset_state["current_time"] == 0.0
    assert reset_state["paused"] is False
    assert reset_state["events"] == []
    assert reset_state["drones"][0]["battery"] == 100.0
    assert reset_state["drones"][0]["current_position"] == [0.0, 0.0]
    assert reset_state["missions"][0]["state"] == "assigned"


def test_simulation_no_two_active_missions_per_drone():
    map_data, drones, orders = load_all()
    csp_res = solve_csp(map_data, drones, orders)
    sim = Simulator(map_data, drones, orders, csp_res)

    active_states = {"dispatching", "delivering", "returning"}
    while not sim.is_done():
        state = sim.step(0.5)
        for d in state["drones"]:
            active_for_drone = [
                m
                for m in state["missions"]
                if m["drone_id"] == d["drone_id"] and m["state"] in active_states
            ]
            assert len(active_for_drone) <= 1


def test_simulation_real_data_csp_run():
    map_data, drones, orders = load_all()
    csp_res = solve_csp(map_data, drones, orders)
    assignment_by_order = {a.order_id: a for a in csp_res.assignments}

    sim = Simulator(map_data, drones, orders, csp_res)
    final_state = sim.run_until_done(dt_minutes=0.5)

    assert len(final_state["missions"]) == 13
    for m in final_state["missions"]:
        assert m["state"] == "completed"
        assert m["late"] is False
        a = assignment_by_order[m["order_id"]]
        assert m["delivered_at"] == pytest.approx(a.arrival_time, abs=1e-6)
        assert m["energy_used"] == pytest.approx(a.estimated_energy, abs=1e-6)

    delivered = [o for o in final_state["orders"] if o["status"] == "delivered"]
    unassigned = [o for o in final_state["orders"] if o["status"] == "unassigned"]
    assert len(delivered) == 13
    assert len(unassigned) == 7


def test_simulation_events_sorted_non_decreasing():
    map_data, drones, orders = load_all()
    csp_res = solve_csp(map_data, drones, orders)

    # Without block_edge
    sim1 = Simulator(map_data, drones, orders, csp_res)
    s1 = sim1.run_until_done(dt_minutes=0.5)
    times1 = [e["time"] for e in s1["events"]]
    assert len(times1) > 0
    assert times1 == sorted(times1)
    assert [e["time"] for e in sim1.events] == times1

    # With block_edge mid-run
    sim2 = Simulator(map_data, drones, orders, csp_res)
    sim2.step(2.0)
    sim2.block_edge("DEPOT", "N1")
    s2 = sim2.run_until_done(dt_minutes=0.5)
    times2 = [e["time"] for e in s2["events"]]
    assert len(times2) > 0
    assert times2 == sorted(times2)
    assert [e["time"] for e in sim2.events] == times2
