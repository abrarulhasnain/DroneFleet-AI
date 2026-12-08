import json
import math

import pytest
from pydantic import ValidationError

from simulation.loader import NON_DELIVERY_NODE_TYPES, load_all, load_drones, load_map, load_orders
from simulation.order import Priority


def _write_json(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")


def _sample_map():
    return {
        "nodes": {
            "DEPOT": {"x": 0, "y": 0, "type": "depot"},
            "N1": {"x": 3, "y": 2, "type": "waypoint"},
            "HOSP_1": {"x": 5, "y": 4, "type": "hospital"},
            "RZ_1": {"x": 7, "y": 6, "type": "restricted"},
            "RURAL_3": {"x": 9, "y": 7, "type": "rural_health_center"},
        },
        "edges": [["DEPOT", "N1"], ["N1", "HOSP_1"], ["HOSP_1", "RZ_1"], ["RZ_1", "RURAL_3"]],
        "blocked_edges": [],
    }


def _sample_drone(drone_id="D1"):
    return {
        "drone_id": drone_id,
        "name": f"Sim-{drone_id}",
        "current_position": [0, 0],
        "battery": 90,
        "max_payload_kg": 3.0,
        "speed_kmh": 45,
    }


def _sample_order(order_id="O1", destination="HOSP_1"):
    return {
        "order_id": order_id,
        "description": "First-aid kits",
        "destination": destination,
        "weight_kg": 1.5,
        "priority": "normal",
        "release_time": 0,
        "deadline": 30,
    }


def test_real_data_counts_and_constraints():
    map_data, drones, orders = load_all()

    assert len(drones) == 5
    assert [d.drone_id for d in drones] == ["D1", "D2", "D3", "D4", "D5"]
    assert all(d.current_position == (0.0, 0.0) for d in drones)
    assert len({d.battery for d in drones}) == 5
    assert len({d.max_payload_kg for d in drones}) == 5
    assert len({d.speed_kmh for d in drones}) == 5

    assert len(orders) == 20
    assert [o.order_id for o in orders] == [f"O{i}" for i in range(1, 21)]

    priorities = {o.priority for o in orders}
    assert priorities == {Priority.NORMAL, Priority.URGENT, Priority.CRITICAL}

    nodes = map_data["nodes"]
    for order in orders:
        assert order.destination in nodes
        assert nodes[order.destination]["type"] not in NON_DELIVERY_NODE_TYPES


def test_edge_cases_present():
    map_data, drones, orders = load_all()
    nodes = map_data["nodes"]

    max_payload = max(d.max_payload_kg for d in drones)
    overweight_orders = [o for o in orders if o.weight_kg > max_payload]
    assert len(overweight_orders) >= 1

    rural_3_orders = [o for o in orders if o.destination == "RURAL_3"]
    assert len(rural_3_orders) >= 1

    max_speed_kmh = max(d.speed_kmh for d in drones)
    impossible_deadline_orders = []
    for order in orders:
        dest = nodes[order.destination]
        straight_km = math.hypot(dest["x"], dest["y"])
        min_minutes = (straight_km / max_speed_kmh) * 60
        if (order.deadline - order.release_time) < min_minutes:
            impossible_deadline_orders.append(order)
    assert len(impossible_deadline_orders) >= 1


def test_duplicate_drone_id_rejected(tmp_path):
    drones_file = tmp_path / "drones.json"
    _write_json(drones_file, {"drones": [_sample_drone("D1"), _sample_drone("D1")]})

    with pytest.raises(ValueError, match="Duplicate drone_id"):
        load_drones(drones_file)


def test_duplicate_order_id_rejected(tmp_path):
    orders_file = tmp_path / "orders.json"
    _write_json(orders_file, {"orders": [_sample_order("O1"), _sample_order("O1")]})

    with pytest.raises(ValueError, match="Duplicate order_id"):
        load_orders(orders_file, map_data=_sample_map())


def test_unknown_destination_rejected(tmp_path):
    orders_file = tmp_path / "orders.json"
    _write_json(orders_file, {"orders": [_sample_order("O1", destination="NO_SUCH_NODE")]})

    with pytest.raises(ValueError, match="unknown destination node"):
        load_orders(orders_file, map_data=_sample_map())


@pytest.mark.parametrize("bad_dest", ["DEPOT", "N1", "RZ_1"])
def test_non_delivery_destination_rejected(tmp_path, bad_dest):
    orders_file = tmp_path / "orders.json"
    _write_json(orders_file, {"orders": [_sample_order("O1", destination=bad_dest)]})

    with pytest.raises(ValueError, match="cannot target"):
        load_orders(orders_file, map_data=_sample_map())


def test_edge_with_unknown_node_rejected(tmp_path):
    bad_map = _sample_map()
    bad_map["edges"].append(["DEPOT", "MISSING_NODE"])
    map_file = tmp_path / "map.json"
    _write_json(map_file, bad_map)

    with pytest.raises(ValueError, match="unknown node"):
        load_map(map_file)


def test_blocked_edge_with_unknown_node_rejected(tmp_path):
    bad_map = _sample_map()
    bad_map["blocked_edges"].append(["N1", "GHOST_NODE"])
    map_file = tmp_path / "map.json"
    _write_json(map_file, bad_map)

    with pytest.raises(ValueError, match="unknown node"):
        load_map(map_file)


def test_blocked_edge_must_match_existing_edge(tmp_path):
    bad_map = _sample_map()
    bad_map["blocked_edges"].append(["DEPOT", "HOSP_1"])
    map_file = tmp_path / "map.json"
    _write_json(map_file, bad_map)

    with pytest.raises(ValueError, match="does not match any existing edge"):
        load_map(map_file)


def test_blocked_edge_accepts_either_direction(tmp_path):
    valid_map = _sample_map()
    valid_map["blocked_edges"].append(["HOSP_1", "N1"])
    map_file = tmp_path / "map.json"
    _write_json(map_file, valid_map)

    loaded = load_map(map_file)
    assert loaded["blocked_edges"] == [["HOSP_1", "N1"]]


def test_invalid_model_field_rejected(tmp_path):
    drones_file = tmp_path / "drones.json"
    bad_drone = _sample_drone("D1")
    bad_drone["battery"] = 120
    _write_json(drones_file, {"drones": [bad_drone]})

    with pytest.raises(ValidationError):
        load_drones(drones_file)
