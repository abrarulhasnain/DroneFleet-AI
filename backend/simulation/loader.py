"""Load and validate simulated map, drone, and order JSON files."""
import json
from pathlib import Path

from simulation.drone import Drone
from simulation.order import Order

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
NON_DELIVERY_NODE_TYPES = {"depot", "waypoint", "restricted"}


def _read_json(path: Path | str) -> dict:
    """Read a JSON object from disk."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Data file not found: {file_path}")
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {file_path.name}")
    return data


def _validate_edge_list(edges: object, nodes: dict, field_name: str) -> None:
    """Ensure every edge is a pair of known node IDs."""
    if not isinstance(edges, list):
        raise ValueError(f"map.json '{field_name}' must be a list")
    for edge in edges:
        if not isinstance(edge, list) or len(edge) != 2:
            raise ValueError(f"Invalid entry in '{field_name}': {edge!r}; expected [node_a, node_b]")
        start, end = edge
        for node_id in (start, end):
            if node_id not in nodes:
                raise ValueError(f"Edge {edge!r} in '{field_name}' references unknown node: {node_id}")


def load_map(path: Path | str | None = None) -> dict:
    """Load and validate the simulated map JSON file."""
    data = _read_json(path or DATA_DIR / "map.json")
    nodes = data.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        raise ValueError("map.json must contain a non-empty 'nodes' object")

    for node_id, info in nodes.items():
        if not isinstance(info, dict) or "x" not in info or "y" not in info or "type" not in info:
            raise ValueError(f"Node '{node_id}' must define 'x', 'y', and 'type'")

    edges = data.get("edges")
    blocked_edges = data.get("blocked_edges", [])
    _validate_edge_list(edges, nodes, "edges")
    _validate_edge_list(blocked_edges, nodes, "blocked_edges")

    existing_edges = {tuple(sorted((a, b))) for a, b in edges}
    for edge in blocked_edges:
        if tuple(sorted((edge[0], edge[1]))) not in existing_edges:
            raise ValueError(
                f"Blocked edge {edge!r} does not match any existing edge in 'edges'"
            )
    return data


def load_drones(path: Path | str | None = None) -> list[Drone]:
    """Load and validate simulated drones from drones.json."""
    data = _read_json(path or DATA_DIR / "drones.json")
    raw_drones = data.get("drones")
    if not isinstance(raw_drones, list):
        raise ValueError("drones.json must contain a 'drones' list")

    drones: list[Drone] = []
    seen_ids: set[str] = set()
    for item in raw_drones:
        drone = Drone(**item)
        if drone.drone_id in seen_ids:
            raise ValueError(f"Duplicate drone_id: {drone.drone_id}")
        seen_ids.add(drone.drone_id)
        drones.append(drone)
    return drones


def load_orders(path: Path | str | None = None, map_data: dict | None = None) -> list[Order]:
    """Load and validate synthetic orders against map nodes."""
    if map_data is None:
        map_data = load_map()

    nodes = map_data["nodes"]
    data = _read_json(path or DATA_DIR / "orders.json")
    raw_orders = data.get("orders")
    if not isinstance(raw_orders, list):
        raise ValueError("orders.json must contain an 'orders' list")

    orders: list[Order] = []
    seen_ids: set[str] = set()
    for item in raw_orders:
        order = Order(**item)
        if order.order_id in seen_ids:
            raise ValueError(f"Duplicate order_id: {order.order_id}")
        seen_ids.add(order.order_id)

        if order.destination not in nodes:
            raise ValueError(
                f"Order {order.order_id} has unknown destination node: {order.destination}"
            )
        node_type = nodes[order.destination]["type"]
        if node_type in NON_DELIVERY_NODE_TYPES:
            raise ValueError(
                f"Order {order.order_id} cannot target {node_type} node: {order.destination}"
            )
        orders.append(order)
    return orders


def load_all(data_dir: Path | str | None = None) -> tuple[dict, list[Drone], list[Order]]:
    """Load and validate map, drones, and orders from a data directory."""
    base_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    map_data = load_map(base_dir / "map.json")
    drones = load_drones(base_dir / "drones.json")
    orders = load_orders(base_dir / "orders.json", map_data=map_data)
    return map_data, drones, orders
