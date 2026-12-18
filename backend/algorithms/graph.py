"""Shared map graph builder and route result structure."""
import math
from dataclasses import dataclass, field


@dataclass
class RouteResult:
    """Standard return object for routing algorithms (UCS, A*, BFS, DFS, IDDFS)."""

    found: bool
    route: list[str]
    cost: float
    expanded_nodes: int
    execution_time_ms: float
    failure_reason: str | None = None
    explored_order: list[str] = field(default_factory=list)


def euclidean_distance(nodes: dict, node_a: str, node_b: str) -> float:
    """Return straight-line distance in km between two nodes."""
    a = nodes[node_a]
    b = nodes[node_b]
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def _normalize_edge(edge: list[str] | tuple[str, str]) -> tuple[str, str]:
    """Return an undirected edge key sorted alphabetically."""
    return tuple(sorted((edge[0], edge[1])))


def validate_node_id(nodes: dict, node_id: str) -> None:
    """Raise ValueError if node_id is missing from the map."""
    if node_id not in nodes:
        raise ValueError(f"Unknown node ID: {node_id}")


def build_graph(
    map_data: dict,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
) -> dict[str, list[tuple[str, float]]]:
    """Build an undirected adjacency list excluding restricted nodes and blocked edges."""
    nodes = map_data["nodes"]
    blocked = {_normalize_edge(edge) for edge in map_data.get("blocked_edges", [])}

    if extra_blocked_edges is not None:
        for edge in extra_blocked_edges:
            if len(edge) != 2:
                raise ValueError(f"Invalid blocked edge {edge!r}; expected 2 node IDs")
            validate_node_id(nodes, edge[0])
            validate_node_id(nodes, edge[1])
            blocked.add(_normalize_edge(edge))

    restricted = {
        node_id for node_id, info in nodes.items() if info.get("type") == "restricted"
    }

    graph: dict[str, list[tuple[str, float]]] = {
        node_id: [] for node_id in nodes if node_id not in restricted
    }

    for edge in map_data["edges"]:
        node_a, node_b = edge[0], edge[1]
        validate_node_id(nodes, node_a)
        validate_node_id(nodes, node_b)

        if node_a in restricted or node_b in restricted:
            continue
        if _normalize_edge(edge) in blocked:
            continue

        dist = euclidean_distance(nodes, node_a, node_b)
        graph[node_a].append((node_b, dist))
        graph[node_b].append((node_a, dist))

    # Sort neighbor lists so traversal order and tie-breaking are deterministic.
    for neighbors in graph.values():
        neighbors.sort(key=lambda item: item[0])

    return graph


def reconstruct_path(parent: dict[str, str | None], goal: str) -> list[str]:
    """Rebuild the path from start to goal using parent pointers."""
    path: list[str] = []
    current: str | None = goal
    while current is not None:
        path.append(current)
        current = parent[current]
    path.reverse()
    return path
