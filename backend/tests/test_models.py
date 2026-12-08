import pytest
from pydantic import ValidationError

from simulation.drone import Drone
from simulation.mission import Mission, MissionState
from simulation.order import Order


def make_drone(**changes):
    data = dict(drone_id="D1", name="Sim-1", current_position=(0, 0),
                battery=90, max_payload_kg=3, speed_kmh=40)
    return Drone(**(data | changes))


def test_payload_limit():
    drone = make_drone()
    assert drone.can_carry(3)
    assert not drone.can_carry(3.1)


def test_invalid_battery_rejected():
    with pytest.raises(ValidationError):
        make_drone(battery=101)
    drone = make_drone()
    with pytest.raises(ValidationError):
        drone.battery = -1


def test_deadline_must_follow_release():
    with pytest.raises(ValidationError):
        Order(order_id="O1", description="First-aid kits", destination="H1",
              weight_kg=1, release_time=10, deadline=10)


def test_mission_follows_allowed_states():
    mission = Mission(mission_id="M1", order_id="O1", drone_id="D1")
    with pytest.raises(ValueError):
        mission.move_to(MissionState.COMPLETED)
    mission.move_to(MissionState.ASSIGNED)
    assert mission.state == MissionState.ASSIGNED


def test_failure_needs_reason():
    mission = Mission(mission_id="M1", order_id="O1", drone_id="D1")
    with pytest.raises(ValueError):
        mission.move_to(MissionState.FAILED)
    mission.move_to(MissionState.FAILED, "battery too low")
    assert mission.failure_reason == "battery too low"