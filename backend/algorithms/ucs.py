"""Uniform Cost Search (UCS) routing on the simulated map."""
import heapq
import time

from algorithms.graph import (
    RouteResult,
    build_graph,
    reconstruct_path,
    validate_node_id,
)


def ucs(
    map_data: dict,
    start: str,
    goal: str,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> RouteResult:
    """Find the shortest-distance route from start to goal using Uniform Cost Search."""
    t0 = time.perf_counter()
    nodes = map_data["nodes"]
    validate_node_id(nodes, start)
    validate_node_id(nodes, goal)

    graph = build_graph(map_data, extra_blocked_edges=extra_blocked_edges)
    expanded_nodes = 0
    explored_order: list[str] = []

    if start not in graph:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return RouteResult(
            found=False,
            route=[],
            cost=0.0,
            expanded_nodes=0,
            execution_time_ms=elapsed_ms,
            failure_reason=f"start node {start} is restricted",
            explored_order=explored_order,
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
            explored_order=explored_order,
        )

    if start == goal:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return RouteResult(
            found=True,
            route=[start],
            cost=0.0,
            expanded_nodes=0,
            execution_time_ms=elapsed_ms,
            explored_order=explored_order,
        )

    # Heap items: (g_cost, node_id) for deterministic tie-breaking.
    heap: list[tuple[float, str]] = [(0.0, start)]
    best_cost: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    visited: set[str] = set()
    expanded_nodes = 0

    while heap:
        g_cost, node = heapq.heappop(heap)

        # Skip stale heap entries without counting them as expanded.
        if node in visited or g_cost > best_cost.get(node, float("inf")):
            continue

        visited.add(node)
        expanded_nodes += 1
        explored_order.append(node)

        if node == goal:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return RouteResult(
                found=True,
                route=reconstruct_path(parent, goal),
                cost=g_cost,
                expanded_nodes=expanded_nodes,
                execution_time_ms=elapsed_ms,
                explored_order=explored_order,
            )

        for neighbor, edge_cost in graph[node]:
            if neighbor in visited:
                continue
            new_cost = g_cost + edge_cost
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                parent[neighbor] = node
                heapq.heappush(heap, (new_cost, neighbor))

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
