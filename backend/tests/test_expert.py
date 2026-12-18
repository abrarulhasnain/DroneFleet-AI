"""Tests for the advisory Expert System and Prolog-style Knowledge Base."""
from fastapi.testclient import TestClient

from expert.engine import advise_orders, get_knowledge_base
from main import app
from simulation.drone import Drone
from simulation.loader import load_map
from simulation.order import Order, Priority


def _sample_drones() -> list[Drone]:
    return [
        Drone(drone_id="D_LIGHT", name="Light", max_payload_kg=2.0, battery=100.0, speed_kmh=60.0, current_position=(0.0, 0.0)),
        Drone(drone_id="D_LOW_BATT", name="LowBatt", max_payload_kg=10.0, battery=25.0, speed_kmh=60.0, current_position=(0.0, 0.0)),
        Drone(drone_id="D_SLOW", name="Slow", max_payload_kg=10.0, battery=100.0, speed_kmh=10.0, current_position=(0.0, 0.0)),
        Drone(drone_id="D_GOOD", name="Good", max_payload_kg=10.0, battery=100.0, speed_kmh=60.0, current_position=(0.0, 0.0)),
    ]


def test_expert_over_capacity_low_battery_and_deadline_rejections():
    map_data = load_map()
    drones = _sample_drones()
    orders = [
        Order(
            order_id="O_TEST",
            description="Test medical kit",
            destination="HOSP_1",
            weight_kg=5.0,
            priority=Priority.CRITICAL,
            release_time=0,
            deadline=15,
        )
    ]

    result = advise_orders(map_data=map_data, drones=drones, orders=orders)
    rec = result["recommendations"][0]
    assert rec["recommended_drone"] == "D_GOOD"
    assert rec["eligible_drones"] == ["D_GOOD"]

    by_drone = {entry["drone_id"]: entry for entry in rec["trace"]}
    assert "exceeds max payload" in by_drone["D_LIGHT"]["summary"]
    assert "reserve" in by_drone["D_LOW_BATT"]["summary"]
    assert by_drone["D_LOW_BATT"]["needs_recharge"] is True
    assert "deadline" in by_drone["D_SLOW"]["summary"]
    assert by_drone["D_GOOD"]["eligible"] is True
    assert by_drone["D_GOOD"]["recommended"] is True


def test_expert_priority_ordering():
    map_data = load_map()
    drones = [Drone(drone_id="D1", name="Alpha", max_payload_kg=10.0, battery=100.0, speed_kmh=60.0, current_position=(0.0, 0.0))]
    orders = [
        Order(order_id="O_NORM", description="Normal", destination="HOSP_1", weight_kg=1.0, priority=Priority.NORMAL, release_time=0, deadline=60),
        Order(order_id="O_CRIT", description="Critical", destination="HOSP_1", weight_kg=1.0, priority=Priority.CRITICAL, release_time=0, deadline=60),
        Order(order_id="O_URG", description="Urgent", destination="HOSP_1", weight_kg=1.0, priority=Priority.URGENT, release_time=0, deadline=60),
    ]

    result = advise_orders(map_data=map_data, drones=drones, orders=orders)
    order_ids = [r["order_id"] for r in result["recommendations"]]
    assert order_ids == ["O_CRIT", "O_URG", "O_NORM"]
    ranks = [r["priority_rank"] for r in result["recommendations"]]
    assert ranks == [3, 2, 1]


def test_expert_trace_and_knowledge_base_endpoints():
    kb = get_knowledge_base()
    assert kb["advisory_only"] is True
    assert len(kb["rules"]) >= 6
    assert all("name" in r and "explanation" in r and "prolog" in r for r in kb["rules"])

    with TestClient(app) as client:
        adv_res = client.get("/api/ai/expert/advise")
        assert adv_res.status_code == 200
        adv_data = adv_res.json()
        assert adv_data["advisory_only"] is True
        assert len(adv_data["recommendations"]) > 0
        first = adv_data["recommendations"][0]
        assert "trace" in first and len(first["trace"]) > 0
        assert "rules" in first["trace"][0]

        kb_res = client.get("/api/ai/expert/knowledge-base")
        assert kb_res.status_code == 200
        kb_data = kb_res.json()
        assert "facts" in kb_data and "rules" in kb_data
