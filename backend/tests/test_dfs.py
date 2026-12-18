import pytest

from algorithms.astar import astar
from algorithms.dfs import dfs
from algorithms.ucs import ucs
from simulation.loader import NON_DELIVERY_NODE_TYPES, load_map


def test_dfs_normal_route():
    map_data = load_map()
    result = dfs(map_data, "DEPOT", "HOSP_1")

    assert result.found is True
    assert result.route[0] == "DEPOT"
    assert result.route[-1] == "HOSP_1"
    assert result.cost > 0
    assert result.expanded_nodes > 0
    assert result.execution_time_ms >= 0
    assert result.failure_reason is None


def test_dfs_start_equals_goal():
    map_data = load_map()
    result = dfs(map_data, "DEPOT", "DEPOT")

    assert result.found is True
    assert result.route == ["DEPOT"]
    assert result.cost == 0.0
    assert result.expanded_nodes == 0
    assert result.explored_order == []
    assert result.failure_reason is None


def test_dfs_blocked_edge_forces_detour():
    map_data = load_map()
    normal = dfs(map_data, "DEPOT", "HOSP_1")
    detour = dfs(map_data, "DEPOT", "HOSP_1", extra_blocked_edges=[["DEPOT", "N1"]])

    assert detour.found is True
    assert detour.route[1] != "N1"
    assert detour.cost >= normal.cost - 1e-9
    assert "RZ_1" not in detour.route


def test_dfs_rural_3_unreachable():
    map_data = load_map()
    result = dfs(map_data, "DEPOT", "RURAL_3")

    assert result.found is False
    assert result.route == []
    assert result.cost == 0.0
    assert result.failure_reason is not None


def test_dfs_restricted_node_never_in_route():
    map_data = load_map()
    for node_id, info in map_data["nodes"].items():
        if info["type"] not in NON_DELIVERY_NODE_TYPES:
            result = dfs(map_data, "DEPOT", node_id)
            assert "RZ_1" not in result.route

    restricted_result = dfs(map_data, "DEPOT", "RZ_1")
    assert restricted_result.found is False
    assert restricted_result.route == []
    assert restricted_result.failure_reason is not None


def test_dfs_unknown_node_raises_value_error():
    map_data = load_map()
    with pytest.raises(ValueError, match="Unknown node ID"):
        dfs(map_data, "DEPOT", "MISSING_NODE")
    with pytest.raises(ValueError, match="Unknown node ID"):
        dfs(map_data, "MISSING_NODE", "HOSP_1")


def test_dfs_explored_order_starts_with_start():
    map_data = load_map()
    result = dfs(map_data, "DEPOT", "HOSP_1")

    assert result.explored_order != []
    assert result.explored_order[0] == "DEPOT"


def test_dfs_explored_order_no_duplicates():
    map_data = load_map()
    result = dfs(map_data, "DEPOT", "HOSP_1")

    assert len(result.explored_order) == len(set(result.explored_order))


def test_dfs_not_necessarily_cost_optimal():
    map_data = load_map()
    dfs_res = dfs(map_data, "DEPOT", "HOSP_1")
    ucs_res = ucs(map_data, "DEPOT", "HOSP_1")
    astar_res = astar(map_data, "DEPOT", "HOSP_1")

    # DFS is not cost-optimal; UCS/A* cost must not exceed DFS cost.
    assert ucs_res.cost <= dfs_res.cost + 1e-9
    assert astar_res.cost <= dfs_res.cost + 1e-9
