"""Registry of the routing algorithms available in DroneFleet AI.

Maps a algorithm name to its route-finding function. Every registered function
shares the signature ``(map_data, start, goal, extra_blocked_edges=None) ->
RouteResult``.
"""
from algorithms.astar import astar
from algorithms.bfs import bfs
from algorithms.dfs import dfs
from algorithms.iddfs import iddfs
from algorithms.ucs import ucs

ROUTE_ALGORITHMS: dict[str, object] = {
    "bfs": bfs,
    "dfs": dfs,
    "iddfs": iddfs,
    "ucs": ucs,
    "astar": astar,
}


def get_route_algorithm(name: str):
    """Return the routing function registered under ``name``.

    Raises a clear ValueError when ``name`` is not a known algorithm.
    """
    try:
        return ROUTE_ALGORITHMS[name]
    except KeyError:
        raise ValueError(
            f"Unknown route algorithm {name!r}. "
            f"Expected one of {sorted(ROUTE_ALGORITHMS)}."
        ) from None
