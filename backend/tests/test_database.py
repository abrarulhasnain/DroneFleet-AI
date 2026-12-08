import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from api.store import store
from database import database as db_mod
from main import app


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Use a fresh temp SQLite DB per test and never touch backend/dronefleet.db."""
    db_file = tmp_path / "test_dronefleet.db"
    monkeypatch.setenv("DRONEFLEET_DB", str(db_file))
    store.sessions.clear()
    store.latest_id = None
    store._counter = 0
    yield db_file
    for session in list(store.sessions.values()):
        session.running = False
        if session.task is not None and not session.task.done():
            session.task.cancel()
    store.sessions.clear()
    store.latest_id = None


def test_tables_created(isolated_db):
    db_mod.init_db()
    conn = sqlite3.connect(str(isolated_db))
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
    finally:
        conn.close()

    expected = {
        "simulations",
        "drones",
        "orders",
        "optimization_runs",
        "assignments",
        "missions",
        "events",
        "blocked_edges",
        "analytics_snapshots",
    }
    assert expected.issubset(tables)


def test_simulation_id_continues_after_restart(isolated_db):
    with TestClient(app) as client:
        r1 = client.post("/api/simulation/initialize").json()
        r2 = client.post("/api/simulation/initialize").json()
        assert r1["simulation_id"] == "sim-1"
        assert r2["simulation_id"] == "sim-2"

    # Simulate a server restart by clearing the in-memory store.
    store.sessions.clear()
    store.latest_id = None
    store._counter = 0

    with TestClient(app) as client:
        r3 = client.post("/api/simulation/initialize").json()
        assert r3["simulation_id"] == "sim-3"


def test_full_run_round_trip_and_history_endpoints(isolated_db):
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize").json()
        sim_id = init_res["simulation_id"]
        client.post("/api/optimization/run", json={"simulation_id": sim_id})
        client.post("/api/simulation/step", json={"simulation_id": sim_id, "minutes": 95.0})

        live_analytics = client.get(f"/api/analytics?simulation_id={sim_id}").json()
        persisted = client.get(f"/api/simulations/{sim_id}/analytics")
        assert persisted.status_code == 200
        snap = persisted.json()
        assert snap["reason"] == "finished"
        assert "created_at" in snap
        for key in (
            "total_orders",
            "assigned",
            "unassigned",
            "completed_deliveries",
            "late_deliveries",
            "planned_distance_km",
            "actual_distance_km",
            "planned_energy_pct",
            "actual_energy_pct",
            "average_delivery_time",
            "constraint_violations",
        ):
            assert snap[key] == live_analytics[key]

        history = client.get("/api/simulations")
        assert history.status_code == 200
        items = history.json()
        assert len(items) == 1
        assert items[0]["simulation_id"] == sim_id
        assert items[0]["status"] == "finished"
        assert items[0]["has_analytics"] is True

        # Unknown ID -> 404
        assert client.get("/api/simulations/sim-999/analytics").status_code == 404

    # Verify DB rows directly (optimization run + assignments + missions + events)
    conn = sqlite3.connect(str(isolated_db))
    try:
        assert conn.execute("SELECT COUNT(*) FROM drones").fetchone()[0] == 5
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 20
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 13
        assert conn.execute("SELECT COUNT(*) FROM missions").fetchone()[0] == 13
        assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] > 0
        unassigned_json = conn.execute(
            "SELECT unassigned_orders_json FROM optimization_runs"
        ).fetchone()[0]
        assert len(json.loads(unassigned_json)) == 7
    finally:
        conn.close()


def test_reset_saves_pre_reset_snapshot_only_when_progress_made(isolated_db):
    with TestClient(app) as client:
        sim_id = client.post("/api/simulation/initialize").json()["simulation_id"]
        client.post("/api/optimization/run", json={"simulation_id": sim_id})

        # Reset at t=0 -> no snapshot saved.
        client.post("/api/simulation/reset", json={"simulation_id": sim_id})
        assert client.get(f"/api/simulations/{sim_id}/analytics").status_code == 404

        # Step forward, then reset -> pre-reset snapshot saved with reason="reset".
        client.post("/api/simulation/step", json={"simulation_id": sim_id, "minutes": 20.0})
        client.post("/api/simulation/reset", json={"simulation_id": sim_id})

        snap = client.get(f"/api/simulations/{sim_id}/analytics").json()
        assert snap["reason"] == "reset"
        assert snap["actual_distance_km"] > 0.0
        assert snap["actual_energy_pct"] > 0.0


def test_db_write_error_does_not_break_simulation_endpoints(monkeypatch):
    import api.simulation as sim_api

    def boom(*args, **kwargs):
        raise sqlite3.OperationalError("simulated disk error")

    monkeypatch.setattr(sim_api, "save_simulation_init", boom)
    with TestClient(app) as client:
        res = client.post("/api/simulation/initialize")
        assert res.status_code == 200
        assert res.json()["status"] == "initialized"
