"""A* routing on the simulated map using straight-line Euclidean heuristic."""
import heapq
import time

from algorithms.graph import (
    RouteResult,
    build_graph,
    euclidean_distance,
    reconstruct_path,
    validate_node_id,
)


def astar(
    map_data: dict,
    start: str,
    goal: str,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> RouteResult:
    """Find the shortest-distance route from start to goal using A* search."""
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

    # Heuristic h(n) = straight-line Euclidean distance from n to goal.
    # - Admissible: a straight line is the shortest possible path in 2D space, so h(n)
    #   never overestimates the true edge-path distance to the goal.
    # - Consistent (monotone): by the triangle inequality, for every edge (u, v) with
    #   cost d(u, v), h(u) <= d(u, v) + h(v), so f(n) = g(n) + h(n) is non-decreasing.
    h_start = euclidean_distance(nodes, start, goal)

    # Heap items: (f_cost, h_cost, node_id, g_cost) for deterministic tie-breaking.
    heap: list[tuple[float, float, str, float]] = [(h_start, h_start, start, 0.0)]
    best_cost: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    visited: set[str] = set()
    expanded_nodes = 0

    while heap:
        _, _, node, g_cost = heapq.heappop(heap)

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
            new_g = g_cost + edge_cost
            if new_g < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_g
                parent[neighbor] = node
                h_neighbor = euclidean_distance(nodes, neighbor, goal)
                f_neighbor = new_g + h_neighbor
                heapq.heappush(heap, (f_neighbor, h_neighbor, neighbor, new_g))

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
