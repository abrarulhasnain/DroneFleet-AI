"""Breadth-First Search routing on the simulated map.

BFS explores the graph level by level using a FIFO queue, so the first route
found uses the fewest hops. Edge distances differ, so BFS is not guaranteed to
be cost-optimal (unlike UCS and A*); the returned cost is the real travelled
distance along the found route so results stay comparable.
"""
from collections import deque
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


def bfs(
    map_data: dict,
    start: str,
    goal: str,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> RouteResult:
    """Find a route from start to goal using Breadth-First Search (fewest hops)."""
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

    # FIFO queue. Neighbours are enqueued in sorted order so exploration is
    # deterministic (build_graph already sorts each adjacency list).
    queue: deque[str] = deque([start])
    visited: set[str] = {start}
    parent: dict[str, str | None] = {start: None}
    expanded_nodes = 0
    explored_order: list[str] = []

    while queue:
        node = queue.popleft()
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

        for neighbor, _edge_cost in graph[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = node
                queue.append(neighbor)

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
