"""Depth-First Search routing on the simulated map.

DFS uses a LIFO stack and goes as deep as possible before backtracking. It is
not optimal (the first route found is rarely the shortest-distance or
fewest-hop route) and may explore far more nodes than necessary. The returned
cost is the real travelled distance along the found route so results stay
comparable with UCS and A*.
"""
import time

from algorithms.graph import (
    RouteResult,
    build_graph,
    euclidean_distance,
    reconstruct_path,
    validate_node_id,
)


def _route_cost(nodes: dict, route: list[str]) -> float:
    """Return the sum of edge distances along a route (0.0 for a single node)."""
    total = 0.0
    for a, b in zip(route, route[1:]):
        total += euclidean_distance(nodes, a, b)
    return total


def dfs(
    map_data: dict,
    start: str,
    goal: str,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> RouteResult:
    """Find a route from start to goal using Depth-First Search (not optimal)."""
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

    # LIFO stack. Neighbours are pushed in reverse sorted order so the stack
    # pops them in sorted order, making exploration deterministic.
    stack: list[str] = [start]
    visited: set[str] = {start}
    parent: dict[str, str | None] = {start: None}
    expanded_nodes = 0
    explored_order: list[str] = []

    while stack:
        node = stack.pop()
        expanded_nodes += 1
        explored_order.append(node)

        if node == goal:
            route = reconstruct_path(parent, goal)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return RouteResult(
                found=True,
                route=route,
                cost=_route_cost(nodes, route),
                expanded_nodes=expanded_nodes,
                execution_time_ms=elapsed_ms,
                explored_order=explored_order,
            )

        for neighbor, _edge_cost in reversed(graph[node]):
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = node
                stack.append(neighbor)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return RouteResult(
        found=False,
        route=[],
        cost=0.0,
        expanded_nodes=expanded_nodes,
        execution_time_ms=elapsed_ms,
        failure_reason=f"no valid route from {start} to {goal}",
        explored_order=explored_order,
    )
