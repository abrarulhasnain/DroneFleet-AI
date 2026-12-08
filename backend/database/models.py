"""SQLite table definitions and row dataclasses."""
from dataclasses import dataclass

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS simulations (
    simulation_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    current_time REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS drones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    drone_id TEXT NOT NULL,
    name TEXT NOT NULL,
    battery REAL NOT NULL,
    max_payload_kg REAL NOT NULL,
    speed_kmh REAL NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    order_id TEXT NOT NULL,
    description TEXT NOT NULL,
    destination TEXT NOT NULL,
    weight_kg REAL NOT NULL,
    priority TEXT NOT NULL,
    release_time INTEGER NOT NULL,
    deadline INTEGER NOT NULL,
    status TEXT NOT NULL,
    assigned_drone_id TEXT,
    unassigned_reason TEXT,
    UNIQUE(simulation_id, order_id)
);

CREATE TABLE IF NOT EXISTS optimization_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    algorithm TEXT NOT NULL,
    execution_time_ms REAL NOT NULL,
    expanded_nodes INTEGER NOT NULL,
    search_completed INTEGER NOT NULL,
    unassigned_orders_json TEXT NOT NULL,
    full_result_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    optimization_run_id INTEGER NOT NULL REFERENCES optimization_runs(id) ON DELETE CASCADE,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    order_id TEXT NOT NULL,
    drone_id TEXT NOT NULL,
    route_json TEXT NOT NULL,
    return_route_json TEXT NOT NULL,
    distance REAL NOT NULL,
    estimated_time REAL NOT NULL,
    estimated_energy REAL NOT NULL,
    departure_time REAL NOT NULL,
    arrival_time REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS missions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    mission_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    drone_id TEXT NOT NULL,
    state TEXT NOT NULL,
    route_json TEXT NOT NULL,
    return_route_json TEXT NOT NULL,
    delivered_at REAL,
    late INTEGER NOT NULL,
    energy_used REAL NOT NULL,
    distance_flown REAL NOT NULL,
    failure_reason TEXT,
    UNIQUE(simulation_id, mission_id)
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    event_index INTEGER NOT NULL,
    time REAL NOT NULL,
    type TEXT NOT NULL,
    message TEXT NOT NULL,
    UNIQUE(simulation_id, event_index)
);

CREATE TABLE IF NOT EXISTS blocked_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    from_node TEXT NOT NULL,
    to_node TEXT NOT NULL,
    mode TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id TEXT NOT NULL REFERENCES simulations(simulation_id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    reason TEXT NOT NULL,
    analytics_json TEXT NOT NULL
);
"""


@dataclass
class SimulationRow:
    simulation_id: str
    created_at: str
    status: str
    current_time: float


@dataclass
class AnalyticsSnapshotRow:
    id: int
    simulation_id: str
    created_at: str
    reason: str
    analytics_json: str
