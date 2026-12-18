import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from api.store import store
from main import app


@pytest.fixture(autouse=True)
def reset_store(tmp_path, monkeypatch):
    """Ensure each API test starts with a clean in-memory store and temp DB."""
    monkeypatch.setenv("DRONEFLEET_DB", str(tmp_path / "test_api.db"))
    store.sessions.clear()
    store.latest_id = None
    store._counter = 0
    yield
    for session in list(store.sessions.values()):
        session.running = False
        if session.task is not None and not session.task.done():
            session.task.cancel()
    store.sessions.clear()
    store.latest_id = None


def test_initial_get_endpoints_without_simulation():
    with TestClient(app) as client:
        drones_res = client.get("/api/drones")
        assert drones_res.status_code == 200
        drones = drones_res.json()
        assert len(drones) == 5
        assert set(drones[0].keys()) >= {
            "drone_id",
            "battery",
            "status",
            "current_position",
            "assigned_order",
        }

        orders_res = client.get("/api/orders")
        assert orders_res.status_code == 200
        assert len(orders_res.json()) == 20

        map_res = client.get("/api/map")
        assert map_res.status_code == 200
        map_body = map_res.json()
        assert "nodes" in map_body
        assert "edges" in map_body
        assert "blocked_edges" in map_body


def test_call_order_409_and_404_and_422_errors():
    with TestClient(app) as client:
        # Before initialize -> 409
        assert client.post("/api/optimization/run", json={}).status_code == 409
        assert client.post("/api/simulation/start", json={}).status_code == 409
        assert client.get("/api/analytics").status_code == 409

        # Unknown simulation_id -> 404
        assert client.get("/api/simulation/sim-999").status_code == 404
        assert client.get("/api/drones?simulation_id=sim-999").status_code == 404
        assert client.get("/api/orders?simulation_id=sim-999").status_code == 404
        assert client.get("/api/analytics?simulation_id=sim-999").status_code == 404

        # Initialize, then try start/step/analytics before optimization -> 409
        init_res = client.post("/api/simulation/initialize")
        assert init_res.status_code == 200
        sim_id = init_res.json()["simulation_id"]

        assert client.post("/api/simulation/start", json={"simulation_id": sim_id}).status_code == 409
        assert client.post("/api/simulation/pause", json={"simulation_id": sim_id}).status_code == 409
        assert client.post("/api/simulation/reset", json={"simulation_id": sim_id}).status_code == 409
        assert client.post("/api/simulation/step", json={"minutes": 1.0}).status_code == 409
        assert client.get("/api/analytics").status_code == 409

        # Invalid request bodies -> 422
        assert client.post("/api/optimization/run", json={"max_nodes": 0}).status_code == 422
        assert client.post("/api/simulation/step", json={"minutes": -5}).status_code == 422


def test_map_block_validation_and_pre_vs_live_behavior():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]

        # Unknown node -> 400
        bad_node = client.post("/api/map/block", json={"from": "NOPE", "to": "N1"})
        assert bad_node.status_code == 400

        # Non-existent edge -> 400
        bad_edge = client.post("/api/map/block", json={"from": "DEPOT", "to": "HOSP_1"})
        assert bad_edge.status_code == 400

        # Pre-optimization block is stored and passed to solve_csp
        pre_block = client.post("/api/map/block", json={"from": "DEPOT", "to": "N1"})
        assert pre_block.status_code == 200
        assert pre_block.json()["mode"] == "pre_optimization"

        opt_res = client.post("/api/optimization/run", json={"simulation_id": sim_id})
        assert opt_res.status_code == 200
        for a in opt_res.json()["assignments"]:
            assert not (a["route"][:2] == ["DEPOT", "N1"])

        # Step forward, then live block on another edge
        client.post("/api/simulation/step", json={"minutes": 1.0})
        live_block = client.post("/api/map/block", json={"from": "DEPOT", "to": "N2"})
        assert live_block.status_code == 200
        assert live_block.json()["mode"] == "live"


def test_full_flow_initialize_optimize_step_analytics():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        assert init_res.status_code == 200
        sim_id = init_res.json()["simulation_id"]

        opt_res = client.post("/api/optimization/run", json={"simulation_id": sim_id})
        assert opt_res.status_code == 200
        opt = opt_res.json()
        assert opt["algorithm"] == "CSP + Backtracking + A*"
        assert opt["search_completed"] is True
        assert len(opt["assignments"]) == 13
        assert len(opt["unassigned_orders"]) == 7

        # Step until all missions complete and drones finish charging
        for _ in range(30):
            step_res = client.post(
                "/api/simulation/step",
                json={"simulation_id": sim_id, "minutes": 5.0},
            )
            assert step_res.status_code == 200
            snap = step_res.json()
            if all(m["state"] in {"completed", "failed"} for m in snap["missions"]) and all(
                d["status"] != "charging" for d in snap["drones"]
            ):
                break

        sim_res = client.get(f"/api/simulation/{sim_id}")
        assert sim_res.status_code == 200
        sim_data = sim_res.json()
        assert sim_data["running"] is False
        assert sim_data["speed"] == 2.0
        assert len(sim_data["missions"]) == 13
        assert all("route" in m and "return_route" in m for m in sim_data["missions"])

        # Live GET /api/drones and GET /api/orders reflect simulation state
        live_orders = client.get(f"/api/orders?simulation_id={sim_id}").json()
        assert sum(1 for o in live_orders if o["status"] == "delivered") == 13
        assert sum(1 for o in live_orders if o["status"] == "unassigned") == 7

        analytics_res = client.get(f"/api/analytics?simulation_id={sim_id}")
        assert analytics_res.status_code == 200
        a = analytics_res.json()
        assert a["total_orders"] == 20
        assert a["assigned"] == 13
        assert a["unassigned"] == 7
        assert a["completed_deliveries"] == 13
        assert a["late_deliveries"] == 0
        assert a["constraint_violations"] == 0
        assert a["planned_distance_km"] == pytest.approx(
            sum(item["distance"] for item in opt["assignments"]), abs=1e-6
        )
        assert a["actual_distance_km"] == pytest.approx(
            sum(m["distance_flown"] for m in sim_data["missions"]), abs=1e-6
        )
        assert a["planned_energy_pct"] == pytest.approx(
            sum(item["estimated_energy"] for item in opt["assignments"]), abs=1e-6
        )
        assert a["actual_energy_pct"] == pytest.approx(
            sum(m["energy_used"] for m in sim_data["missions"]), abs=1e-6
        )


def test_start_pause_reset_and_concurrent_gets():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]
        client.post("/api/optimization/run", json={"simulation_id": sim_id})

        # Start and start twice (harmless 200 already_running)
        s1 = client.post(
            "/api/simulation/start",
            json={"simulation_id": sim_id, "speed": 20.0},
        )
        assert s1.status_code == 200
        assert s1.json()["status"] == "running"

        s2 = client.post("/api/simulation/start", json={"simulation_id": sim_id})
        assert s2.status_code == 200
        assert s2.json()["status"] == "already_running"

        # Poll until time advances, while issuing concurrent GET calls
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            with ThreadPoolExecutor(max_workers=4) as pool:
                futs = [
                    pool.submit(client.get, f"/api/simulation/{sim_id}"),
                    pool.submit(client.get, f"/api/drones?simulation_id={sim_id}"),
                    pool.submit(client.get, f"/api/orders?simulation_id={sim_id}"),
                    pool.submit(client.get, f"/api/analytics?simulation_id={sim_id}"),
                ]
                responses = [f.result() for f in futs]
                assert all(r.status_code == 200 for r in responses)
                if responses[0].json()["current_time"] > 0.0:
                    break
            time.sleep(0.05)

        assert client.get(f"/api/simulation/{sim_id}").json()["current_time"] > 0.0

        # Pause and confirm time stops advancing
        pause_res = client.post("/api/simulation/pause", json={"simulation_id": sim_id})
        assert pause_res.status_code == 200
        assert pause_res.json()["running"] is False
        paused_time = pause_res.json()["current_time"]
        time.sleep(0.15)
        after_wait = client.get(f"/api/simulation/{sim_id}").json()["current_time"]
        assert after_wait == pytest.approx(paused_time)

        # Reset restores post-optimization state at t=0 and keeps optimization result
        reset_res = client.post("/api/simulation/reset", json={"simulation_id": sim_id})
        assert reset_res.status_code == 200
        assert reset_res.json()["current_time"] == 0.0
        snap = client.get(f"/api/simulation/{sim_id}").json()
        assert snap["current_time"] == 0.0
        assert len(snap["missions"]) == 13
        assert all(m["state"] == "assigned" for m in snap["missions"])


def test_analytics_honesty_before_step_after_completion_and_after_reset():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]
        client.post("/api/optimization/run", json={"simulation_id": sim_id})

        # Before any simulation step: actuals must be 0 / null, planned from CSP.
        before = client.get(f"/api/analytics?simulation_id={sim_id}").json()
        assert before["assigned"] == 13
        assert before["planned_distance_km"] > 0
        assert before["planned_energy_pct"] > 0
        assert before["completed_deliveries"] == 0
        assert before["actual_distance_km"] == 0.0
        assert before["actual_energy_pct"] == 0.0
        assert before["average_delivery_time"] is None

        # Step to the end: 13 completed and actual == planned.
        client.post(
            "/api/simulation/step",
            json={"simulation_id": sim_id, "minutes": 95.0},
        )
        done = client.get(f"/api/analytics?simulation_id={sim_id}").json()
        assert done["completed_deliveries"] == 13
        assert done["actual_distance_km"] == pytest.approx(done["planned_distance_km"], abs=1e-6)
        assert done["actual_energy_pct"] == pytest.approx(done["planned_energy_pct"], abs=1e-6)
        assert done["average_delivery_time"] is not None
        assert done["average_delivery_time"] > 0

        # Reset: actuals return to 0 / null again.
        client.post("/api/simulation/reset", json={"simulation_id": sim_id})
        after_reset = client.get(f"/api/analytics?simulation_id={sim_id}").json()
        assert after_reset["completed_deliveries"] == 0
        assert after_reset["actual_distance_km"] == 0.0
        assert after_reset["actual_energy_pct"] == 0.0
        assert after_reset["average_delivery_time"] is None


def test_optimization_run_route_algorithm_default_is_astar():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]
        opt_res = client.post("/api/optimization/run", json={"simulation_id": sim_id})
        assert opt_res.status_code == 200
        opt = opt_res.json()
        assert opt["route_algorithm"] == "astar"
        assert opt["algorithm"] == "CSP + Backtracking + A*"
        assert len(opt["assignments"]) == 13


@pytest.mark.parametrize("algo", ["bfs", "dfs", "iddfs", "ucs", "astar"])
def test_optimization_run_each_route_algorithm(algo):
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]
        opt_res = client.post(
            "/api/optimization/run",
            json={"simulation_id": sim_id, "route_algorithm": algo},
        )
        assert opt_res.status_code == 200, opt_res.text
        opt = opt_res.json()
        assert opt["route_algorithm"] == algo


def test_optimization_run_unknown_route_algorithm():
    with TestClient(app) as client:
        init_res = client.post("/api/simulation/initialize")
        sim_id = init_res.json()["simulation_id"]
        res = client.post(
            "/api/optimization/run",
            json={"simulation_id": sim_id, "route_algorithm": "not-a-real-algo"},
        )
        assert res.status_code in (400, 422)
        assert res.json().get("detail")


def test_ai_search_compare_returns_five_algorithms_with_explored_order():
    with TestClient(app) as client:
        res = client.get("/api/ai/search/compare", params={"start": "DEPOT", "goal": "HOSP_1"})
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["start"] == "DEPOT"
        assert data["goal"] == "HOSP_1"
        results = data["results"]
        assert len(results) == 5
        algos = {item["algorithm"] for item in results}
        assert algos == {"astar", "bfs", "dfs", "iddfs", "ucs"}
        for item in results:
            assert item["found"] is True
            assert isinstance(item["explored_order"], list)
            assert len(item["explored_order"]) >= 1
            assert isinstance(item["route"], list)
            assert item["hops"] == len(item["route"]) - 1


def test_ai_search_compare_unknown_node_returns_400():
    with TestClient(app) as client:
        res = client.get("/api/ai/search/compare", params={"start": "Base", "goal": "NO_SUCH_NODE"})
        assert res.status_code == 400
        assert res.json().get("detail")


