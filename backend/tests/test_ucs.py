import pytest

from algorithms.ucs import ucs
from simulation.loader import NON_DELIVERY_NODE_TYPES, load_map


def test_ucs_normal_route():
    map_data = load_map()
    result = ucs(map_data, "DEPOT", "HOSP_1")

    assert result.found is True
    assert result.route == ["DEPOT", "N1", "HOSP_1"]
    assert result.cost > 0
    assert result.expanded_nodes > 0
    assert result.execution_time_ms >= 0
    assert result.failure_reason is None


def test_ucs_start_equals_goal():
    map_data = load_map()
    result = ucs(map_data, "DEPOT", "DEPOT")

    assert result.found is True
    assert result.route == ["DEPOT"]
    assert result.cost == 0.0
    assert result.expanded_nodes == 0
    assert result.failure_reason is None


def test_ucs_direct_edge_blocked_forces_detour():
    map_data = load_map()
    normal = ucs(map_data, "DEPOT", "HOSP_1")
    detour = ucs(map_data, "DEPOT", "HOSP_1", extra_blocked_edges=[["DEPOT", "N1"]])

    assert detour.found is True
    assert "N1" not in detour.route or detour.route[1] != "N1"
    assert detour.cost > normal.cost
    assert "RZ_1" not in detour.route


def test_ucs_rural_3_unreachable():
    map_data = load_map()
    result = ucs(map_data, "DEPOT", "RURAL_3")

    assert result.found is False
    assert result.route == []
    assert result.cost == 0.0
    assert result.failure_reason is not None


def test_ucs_all_routes_from_depot_blocked():
    map_data = load_map()
    blocked = [["DEPOT", "N1"], ["DEPOT", "N2"], ["DEPOT", "N3"], ["DEPOT", "N4"]]
    result = ucs(map_data, "DEPOT", "HOSP_1", extra_blocked_edges=blocked)

    assert result.found is False
    assert result.route == []
    assert result.failure_reason is not None


def test_ucs_restricted_node_never_in_route():
    map_data = load_map()
    for node_id, info in map_data["nodes"].items():
        if info["type"] not in NON_DELIVERY_NODE_TYPES:
            result = ucs(map_data, "DEPOT", node_id)
            assert "RZ_1" not in result.route

    restricted_result = ucs(map_data, "DEPOT", "RZ_1")
    assert restricted_result.found is False
    assert restricted_result.route == []
    assert restricted_result.failure_reason is not None


def test_ucs_unknown_node_raises_value_error():
    map_data = load_map()
    with pytest.raises(ValueError, match="Unknown node ID"):
        ucs(map_data, "DEPOT", "MISSING_NODE")
    with pytest.raises(ValueError, match="Unknown node ID"):
        ucs(map_data, "MISSING_NODE", "HOSP_1")
    with pytest.raises(ValueError, match="Unknown node ID"):
        ucs(map_data, "DEPOT", "HOSP_1", extra_blocked_edges=[["DEPOT", "GHOST"]])


def test_ucs_skips_stale_heap_entries():
    # S->A (2) pops before S->C (3), pushing B at g=6; C then pushes B at g=5.236.
    # The stale heap entry for B (g=6) must be skipped and not counted as expanded.
    stale_map = {
        "nodes": {
            "S": {"x": 0, "y": 0, "type": "depot"},
            "A": {"x": 0, "y": 2, "type": "waypoint"},
            "C": {"x": 3, "y": 0, "type": "waypoint"},
            "B": {"x": 4, "y": 2, "type": "waypoint"},
            "G": {"x": 4, "y": 5, "type": "hospital"},
        },
        "edges": [["S", "A"], ["S", "C"], ["A", "B"], ["C", "B"], ["B", "G"]],
        "blocked_edges": [],
    }
    result = ucs(stale_map, "S", "G")
    assert result.found is True
    assert result.route == ["S", "C", "B", "G"]
    assert result.expanded_nodes == 5
