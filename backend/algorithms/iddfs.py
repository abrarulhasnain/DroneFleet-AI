"""Iterative Deepening Depth-First Search routing on the simulated map.

IDDFS repeatedly runs depth-limited DFS with an increasing depth limit until
the goal is found or a max_depth guard is reached. It combines the low memory
of DFS with completeness (like BFS) on finite graphs, but it re-expands nodes
across iterations so it is not optimal and does more work than a single search.
The returned cost is the real travelled distance along the found route so
results stay comparable with UCS and A*.
"""
import time

from algorithms.graph import (
    RouteResult,
    build_graph,
    euclidean_distance,
    reconstruct_path,
    validate_node_id,
)

# Safety guard: IDDFS never searches beyond this depth. The map is small, so a
# simple path never needs this many hops; the guard only prevents runaway search
# on degenerate inputs.
MAX_DEPTH = 100


def _route_cost(nodes: dict, route: list[str]) -> float:
    """Return the sum of edge distances along a route (0.0 for a single node)."""
    total = 0.0
    for a, b in zip(route, route[1:]):
        total += euclidean_distance(nodes, a, b)
    return total


def _depth_limited_dfs(
    graph: dict,
    nodes: dict,
    start: str,
    goal: str,
    limit: int,
) -> tuple[bool, list[str], float, int, list[str]]:
    """Run one depth-limited DFS pass.

    Returns (found, route, cost, expanded_nodes, explored_order). ``visited`` is
    reset every pass, so a node may be expanded again at a deeper limit.
    """
    stack: list[tuple[str, int]] = [(start, 0)]
    visited: set[str] = {start}
    parent: dict[str, str | None] = {start: None}
    expanded_nodes = 0
    explored_order: list[str] = []

    while stack:
        node, depth = stack.pop()
        expanded_nodes += 1
        explored_order.append(node)

        if node == goal:
            route = reconstruct_path(parent, goal)
            return True, route, _route_cost(nodes, route), expanded_nodes, explored_order

        if depth >= limit:
            continue

        # Push in reverse sorted order so the stack pops neighbours in sorted order.
        for neighbor, _edge_cost in reversed(graph.get(node, [])):
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = node
                stack.append((neighbor, depth + 1))

    return False, [], 0.0, expanded_nodes, explored_order


def iddfs(
    map_data: dict,
    start: str,
    goal: str,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> RouteResult:
    """Find a route from start to goal using Iterative Deepening DFS."""
    t0 = time.perf_counter()
    nodes = map_data["nodes"]
    validate_node_id(nodes, start)
    validate_node_id(nodes, goal)

    graph = build_graph(map_data, extra_blocked_edges=extra_blocked_edges)

    if start not in graph:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return RouteResult(
            found=False,
            route=[],
            cost=0.0,
            expanded_nodes=0,
            execution_time_ms=elapsed_ms,
            failure_reason=f"start node {start} is restricted",
        )

    if goal not in graph:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return RouteResult(
            found=False,
            route=[],
            cost=0.0,
            expanded_nodes=0,
            execution_time_ms=elapsed_ms,
            failure_reason=f"goal node {goal} is restricted",
        )

    if start == goal:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return RouteResult(
            found=True,
            route=[start],
            cost=0.0,
            expanded_nodes=0,
            execution_time_ms=elapsed_ms,
        )

    total_expanded = 0
    explored_order: list[str] = []

    for limit in range(0, MAX_DEPTH + 1):
        found, route, cost, expanded, order = _depth_limited_dfs(
            graph, nodes, start, goal, limit
        )
        total_expanded += expanded
        explored_order.extend(order)
        if found:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return RouteResult(
                found=True,
                route=route,
                cost=cost,
                expanded_nodes=total_expanded,
                execution_time_ms=elapsed_ms,
                explored_order=explored_order,
            )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return RouteResult(
        found=False,
        route=[],
        cost=0.0,
        expanded_nodes=total_expanded,
        execution_time_ms=elapsed_ms,
        failure_reason=f"no valid route from {start} to {goal} within depth {MAX_DEPTH}",
        explored_order=explored_order,
    )
