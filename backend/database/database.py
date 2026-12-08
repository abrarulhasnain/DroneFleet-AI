"""Standard-library sqlite3 helpers for DroneFleet AI."""
import json
import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from algorithms.csp import CSPResult
from database.models import SCHEMA_SQL
from simulation.drone import Drone
from simulation.order import Order

logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db_path() -> Path:
    """Resolve the SQLite database path at connect time."""
    env_path = os.environ.get("DRONEFLEET_DB")
    if env_path:
        return Path(env_path)
    return Path(__file__).resolve().parent.parent / "dronefleet.db"


def get_connection() -> sqlite3.Connection:
    """Open a short-lived sqlite3 connection with foreign keys enabled."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    """Create all database tables if they do not already exist."""
    conn = get_connection()
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


def safe_db_call(fn, *args, **kwargs):
    """Execute a DB helper, logging and ignoring errors so simulation endpoints stay resilient."""
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        logger.warning("Database operation %s failed: %s", fn.__name__, exc)
        return None


def get_max_simulation_number() -> int:
    """Return the highest numeric suffix N from stored 'sim-N' IDs, or 0."""
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT simulation_id FROM simulations").fetchall()
        max_num = 0
        for row in rows:
            sim_id = row["simulation_id"]
            if sim_id.startswith("sim-"):
                suffix = sim_id[4:]
                if suffix.isdigit():
                    max_num = max(max_num, int(suffix))
        return max_num
    finally:
        conn.close()


def save_simulation_init(
    simulation_id: str, drones: list[Drone], orders: list[Order]
) -> None:
    """Persist a newly initialized simulation along with its seed drones and orders."""
    init_db()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO simulations (simulation_id, created_at, status, current_time)
            VALUES (?, ?, ?, ?)
            """,
            (simulation_id, _utc_now(), "initialized", 0.0),
        )
        conn.executemany(
            """
            INSERT INTO drones (simulation_id, drone_id, name, battery, max_payload_kg, speed_kmh, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    simulation_id,
                    d.drone_id,
                    d.name,
                    d.battery,
                    d.max_payload_kg,
                    d.speed_kmh,
                    d.status.value,
                )
                for d in drones
            ],
        )
        conn.executemany(
            """
            INSERT INTO orders (
                simulation_id, order_id, description, destination, weight_kg,
                priority, release_time, deadline, status, assigned_drone_id, unassigned_reason
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    simulation_id,
                    o.order_id,
                    o.description,
                    o.destination,
                    o.weight_kg,
                    o.priority.value,
                    o.release_time,
                    o.deadline,
                    o.status.value,
                    o.assigned_drone_id,
                    o.unassigned_reason,
                )
                for o in orders
            ],
        )
        conn.commit()
    finally:
        conn.close()


def save_optimization_run(
    simulation_id: str,
    csp_result: CSPResult,
    missions: list[dict],
    orders_map: dict[str, Order],
) -> None:
    """Persist an optimization run, its assignments, unassigned reasons, and initial missions."""
    init_db()
    conn = get_connection()
    try:
        result_dict = csp_result.to_dict()
        cursor = conn.execute(
            """
            INSERT INTO optimization_runs (
                simulation_id, created_at, algorithm, execution_time_ms,
                expanded_nodes, search_completed, unassigned_orders_json, full_result_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                simulation_id,
                _utc_now(),
                csp_result.algorithm,
                csp_result.execution_time_ms,
                csp_result.expanded_nodes,
                1 if csp_result.search_completed else 0,
                json.dumps(result_dict["unassigned_orders"]),
                json.dumps(result_dict),
            ),
        )
        run_id = cursor.lastrowid

        conn.executemany(
            """
            INSERT INTO assignments (
                optimization_run_id, simulation_id, order_id, drone_id,
                route_json, return_route_json, distance, estimated_time,
                estimated_energy, departure_time, arrival_time
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    run_id,
                    simulation_id,
                    a.order_id,
                    a.drone_id,
                    json.dumps(a.route),
                    json.dumps(a.return_route),
                    a.distance,
                    a.estimated_time,
                    a.estimated_energy,
                    a.departure_time,
                    a.arrival_time,
                )
                for a in csp_result.assignments
            ],
        )

        for o in orders_map.values():
            conn.execute(
                """
                UPDATE orders
                SET status = ?, assigned_drone_id = ?, unassigned_reason = ?
                WHERE simulation_id = ? AND order_id = ?
                """,
                (
                    o.status.value,
                    o.assigned_drone_id,
                    o.unassigned_reason,
                    simulation_id,
                    o.order_id,
                ),
            )

        for m in missions:
            conn.execute(
                """
                INSERT INTO missions (
                    simulation_id, mission_id, order_id, drone_id, state,
                    route_json, return_route_json, delivered_at, late,
                    energy_used, distance_flown, failure_reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(simulation_id, mission_id) DO UPDATE SET
                    state = excluded.state,
                    route_json = excluded.route_json,
                    return_route_json = excluded.return_route_json,
                    delivered_at = excluded.delivered_at,
                    late = excluded.late,
                    energy_used = excluded.energy_used,
                    distance_flown = excluded.distance_flown,
                    failure_reason = excluded.failure_reason
                """,
                (
                    simulation_id,
                    m["mission_id"],
                    m["order_id"],
                    m["drone_id"],
                    m["state"],
                    json.dumps(m["route"]),
                    json.dumps(m["return_route"]),
                    m["delivered_at"],
                    1 if m["late"] else 0,
                    m["energy_used"],
                    m["distance_flown"],
                    m["failure_reason"],
                ),
            )

        conn.execute(
            "UPDATE simulations SET status = ? WHERE simulation_id = ?",
            ("optimized", simulation_id),
        )
        conn.commit()
    finally:
        conn.close()


def save_blocked_edge(
    simulation_id: str, from_node: str, to_node: str, mode: str
) -> None:
    """Persist a blocked edge action."""
    init_db()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO blocked_edges (simulation_id, from_node, to_node, mode, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (simulation_id, from_node, to_node, mode, _utc_now()),
        )
        conn.commit()
    finally:
        conn.close()


def save_simulation_snapshot(
    simulation_id: str,
    sim_state: dict,
    missions_with_routes: list[dict],
    analytics: dict,
    reason: str,
) -> None:
    """Persist missions, new events, simulation status, and an analytics snapshot."""
    init_db()
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE simulations SET status = ?, current_time = ? WHERE simulation_id = ?",
            (reason, sim_state["current_time"], simulation_id),
        )

        for m in missions_with_routes:
            conn.execute(
                """
                INSERT INTO missions (
                    simulation_id, mission_id, order_id, drone_id, state,
                    route_json, return_route_json, delivered_at, late,
                    energy_used, distance_flown, failure_reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(simulation_id, mission_id) DO UPDATE SET
                    state = excluded.state,
                    route_json = excluded.route_json,
                    return_route_json = excluded.return_route_json,
                    delivered_at = excluded.delivered_at,
                    late = excluded.late,
                    energy_used = excluded.energy_used,
                    distance_flown = excluded.distance_flown,
                    failure_reason = excluded.failure_reason
                """,
                (
                    simulation_id,
                    m["mission_id"],
                    m["order_id"],
                    m["drone_id"],
                    m["state"],
                    json.dumps(m["route"]),
                    json.dumps(m["return_route"]),
                    m["delivered_at"],
                    1 if m["late"] else 0,
                    m["energy_used"],
                    m["distance_flown"],
                    m["failure_reason"],
                ),
            )

        for o in sim_state.get("orders", []):
            conn.execute(
                """
                UPDATE orders
                SET status = ?, assigned_drone_id = ?, unassigned_reason = ?
                WHERE simulation_id = ? AND order_id = ?
                """,
                (
                    o["status"],
                    o["assigned_drone_id"],
                    o["unassigned_reason"],
                    simulation_id,
                    o["order_id"],
                ),
            )

        for idx, ev in enumerate(sim_state.get("events", [])):
            conn.execute(
                """
                INSERT OR IGNORE INTO events (simulation_id, event_index, time, type, message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (simulation_id, idx, ev["time"], ev["type"], ev["message"]),
            )

        conn.execute(
            """
            INSERT INTO analytics_snapshots (simulation_id, created_at, reason, analytics_json)
            VALUES (?, ?, ?, ?)
            """,
            (simulation_id, _utc_now(), reason, json.dumps(analytics)),
        )
        conn.commit()
    finally:
        conn.close()


def list_simulations() -> list[dict]:
    """Return all persisted simulations ordered most-recent first."""
    init_db()
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT s.simulation_id, s.created_at, s.status, s.current_time,
                   (SELECT COUNT(*) FROM analytics_snapshots a WHERE a.simulation_id = s.simulation_id) AS snapshot_count
            FROM simulations s
            ORDER BY s.rowid DESC
            """
        ).fetchall()
        return [
            {
                "simulation_id": r["simulation_id"],
                "created_at": r["created_at"],
                "status": r["status"],
                "current_time": r["current_time"],
                "has_analytics": r["snapshot_count"] > 0,
            }
            for r in rows
        ]
    finally:
        conn.close()


def get_latest_analytics_snapshot(simulation_id: str) -> dict | None:
    """Return the latest analytics snapshot for simulation_id, or None if not found."""
    init_db()
    conn = get_connection()
    try:
        sim_row = conn.execute(
            "SELECT simulation_id FROM simulations WHERE simulation_id = ?",
            (simulation_id,),
        ).fetchone()
        if sim_row is None:
            return None

        snap_row = conn.execute(
            """
            SELECT created_at, reason, analytics_json
            FROM analytics_snapshots
            WHERE simulation_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (simulation_id,),
        ).fetchone()
        if snap_row is None:
            return None

        payload = json.loads(snap_row["analytics_json"])
        payload["created_at"] = snap_row["created_at"]
        payload["reason"] = snap_row["reason"]
        return payload
    finally:
        conn.close()
