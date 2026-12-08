import pytest

from simulation.battery import (
    BatteryConfig,
    charging_minutes,
    leg_energy,
    round_trip_energy,
    travel_minutes,
)
from simulation.drone import Drone, DroneStatus
from simulation.feasibility import check_feasibility
from simulation.order import Order


def make_drone(**changes):
    data = dict(
        drone_id="D1",
        name="Sim-1",
        current_position=(0.0, 0.0),
        battery=100.0,
        max_payload_kg=5.0,
        speed_kmh=60.0,
        status=DroneStatus.AVAILABLE,
        current_mission_id=None,
    )
    return Drone(**(data | changes))


def make_order(**changes):
    data = dict(
        order_id="O1",
        description="First-aid kits",
        destination="HOSP_1",
        weight_kg=2.5,
        release_time=0,
        deadline=30,
    )
    return Order(**(data | changes))


def test_battery_formulas_and_timing():
    cfg = BatteryConfig()
    # Outbound: 10 km * (2.0 + 2.5 * 0.4) = 10 * 3.0 = 30.0%
    assert leg_energy(10.0, weight_kg=2.5, config=cfg) == pytest.approx(30.0)
    # Return (weight=0): 10 km * 2.0 = 20.0%; total = 50.0%
    assert round_trip_energy(10.0, 10.0, weight_kg=2.5, config=cfg) == pytest.approx(50.0)
    assert travel_minutes(15.0, speed_kmh=60.0) == pytest.approx(15.0)
    assert charging_minutes(60.0, target_battery=100.0, config=cfg) == pytest.approx(10.0)
    assert charging_minutes(100.0, target_battery=80.0, config=cfg) == pytest.approx(0.0)


def test_battery_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        leg_energy(-1.0, 1.0)
    with pytest.raises(ValueError):
        leg_energy(5.0, -0.5)
    with pytest.raises(ValueError):
        round_trip_energy(5.0, -1.0, 1.0)
    with pytest.raises(ValueError):
        travel_minutes(-2.0, 40.0)
    with pytest.raises(ValueError):
        travel_minutes(5.0, 0.0)
    with pytest.raises(ValueError):
        travel_minutes(5.0, -30.0)


def test_normal_feasible_delivery():
    drone = make_drone(battery=80.0, speed_kmh=60.0)
    order = make_order(weight_kg=2.5, release_time=5, deadline=30)

    result = check_feasibility(drone, order, outbound_km=10.0, return_km=10.0, start_time=5)

    assert result.feasible is True
    assert result.reasons == []
    assert result.energy_needed == pytest.approx(50.0)
    assert result.departure_time == pytest.approx(5.0)
    assert result.arrival_time == pytest.approx(15.0)


def test_start_before_release_time_waits_without_failure():
    drone = make_drone(battery=90.0, speed_kmh=60.0)
    order = make_order(weight_kg=2.5, release_time=10, deadline=25)

    result = check_feasibility(drone, order, outbound_km=10.0, return_km=10.0, start_time=2)

    assert result.feasible is True
    assert result.reasons == []
    assert result.departure_time == pytest.approx(10.0)
    assert result.arrival_time == pytest.approx(20.0)


def test_overweight_order_rejected():
    drone = make_drone(max_payload_kg=2.0)
    order = make_order(weight_kg=3.0)

    result = check_feasibility(drone, order, outbound_km=5.0, return_km=5.0, start_time=0)

    assert result.feasible is False
    assert any("payload" in r for r in result.reasons)


def test_insufficient_battery_rejected():
    drone = make_drone(battery=65.0)
    order = make_order(weight_kg=2.5)  # 10 km round trip = 50% energy; 15% left < 20% reserve

    result = check_feasibility(drone, order, outbound_km=10.0, return_km=10.0, start_time=0)

    assert result.feasible is False
    assert result.energy_needed == pytest.approx(50.0)
    assert any("battery" in r for r in result.reasons)


def test_exact_reserve_boundary():
    order = make_order(weight_kg=2.5)  # 10 km round trip = 50.0% energy

    # Exactly 20.0% left after round trip -> feasible
    exact_drone = make_drone(battery=70.0)
    assert check_feasibility(exact_drone, order, 10.0, 10.0, 0).feasible is True

    # Tiny floating-point drift within 1e-9 -> still feasible
    float_edge_drone = make_drone(battery=70.0 - 5e-10)
    assert check_feasibility(float_edge_drone, order, 10.0, 10.0, 0).feasible is True

    # Just below reserve -> not feasible
    low_drone = make_drone(battery=69.9)
    low_result = check_feasibility(low_drone, order, 10.0, 10.0, 0)
    assert low_result.feasible is False
    assert any("battery" in r for r in low_result.reasons)


def test_deadline_missed_rejected():
    drone = make_drone(speed_kmh=30.0)  # 10 km takes 20 min
    order = make_order(release_time=5, deadline=20)

    result = check_feasibility(drone, order, outbound_km=10.0, return_km=10.0, start_time=5)

    assert result.feasible is False
    assert result.arrival_time == pytest.approx(25.0)
    assert any("deadline" in r for r in result.reasons)


def test_unavailable_drone_and_active_mission_rejected():
    drone = make_drone(status=DroneStatus.CHARGING, current_mission_id="M1")
    order = make_order()

    result = check_feasibility(drone, order, outbound_km=5.0, return_km=5.0, start_time=0)

    assert result.feasible is False
    assert any("not available" in r for r in result.reasons)
    assert any("active mission" in r for r in result.reasons)


def test_collects_all_failure_reasons():
    drone = make_drone(
        battery=30.0,
        max_payload_kg=1.0,
        speed_kmh=30.0,
        status=DroneStatus.UNAVAILABLE,
        current_mission_id="M9",
    )
    order = make_order(weight_kg=2.5, release_time=0, deadline=10)

    result = check_feasibility(drone, order, outbound_km=10.0, return_km=10.0, start_time=0)

    assert result.feasible is False
    assert len(result.reasons) == 5
