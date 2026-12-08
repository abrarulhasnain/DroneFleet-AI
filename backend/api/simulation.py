"""Simulation, map, and analytics API router."""
import asyncio

from fastapi import APIRouter, Body, HTTPException

from api.schemas import (
    AnalyticsOut,
    BlockEdgeRequest,
    SimulationControlRequest,
    SimulationStartRequest,
    SimulationStepRequest,
)
from api.store import (
    SimulationSession,
    build_missions_with_routes,
    run_simulation_loop,
    store,
)
from database.database import (
    get_latest_analytics_snapshot,
    list_simulations,
    safe_db_call,
    save_blocked_edge,
    save_simulation_init,
    save_simulation_snapshot,
)
from simulation.analytics import compute_analytics
from simulation.loader import load_map

router = APIRouter(prefix="/api", tags=["simulation"])


def _build_simulation_snapshot(session: SimulationSession) -> dict:
    """Build the full GET /api/simulation/{id} payload."""
    if session.simulator is None:
        return {
            "simulation_id": session.simulation_id,
            "running": session.running,
            "speed": session.speed,
            "current_time": 0.0,
            "drones": [
                {
                    "drone_id": d.drone_id,
                    "battery": d.battery,
                    "status": d.status.value,
                    "current_position": [d.current_position[0], d.current_position[1]],
                    "assigned_order": None,
                    "remaining_route": [],
                    "progress": 0.0,
                }
                for d in session.drones
            ],
            "missions": [],
            "orders": [
                {
                    "order_id": o.order_id,
                    "status": o.status.value,
                    "assigned_drone_id": o.assigned_drone_id,
                    "unassigned_reason": o.unassigned_reason,
                }
                for o in session.orders
            ],
            "events": [],
            "late_deliveries": [],
        }

    state = session.simulator.get_state()
    missions_with_routes = []
    for m in state["missions"]:
        rt = session.simulator.missions[m["mission_id"]]
        missions_with_routes.append(
            m
            | {
                "route": list(rt.outbound_route),
                "return_route": list(rt.return_route),
            }
        )

    return {
        "simulation_id": session.simulation_id,
        "running": session.running,
        "speed": session.speed,
        "current_time": state["current_time"],
        "drones": state["drones"],
        "missions": missions_with_routes,
        "orders": state["orders"],
        "events": state["events"],
        "late_deliveries": state["late_deliveries"],
    }


def _require_simulator(session: SimulationSession) -> None:
    if session.simulator is None:
        raise HTTPException(
            status_code=409,
            detail="Optimization has not been run yet; call POST /api/optimization/run first",
        )


@router.get("/map")
async def get_map(simulation_id: str | None = None):
    """Return map nodes, edges, and blocked_edges."""
    async with store.lock:
        if simulation_id is None and store.latest_id is None:
            map_data = load_map()
        else:
            session = store.get_session(simulation_id)
            if session.simulator is not None:
                map_data = session.simulator.map_data
            else:
                map_data = {
                    "nodes": session.map_data["nodes"],
                    "edges": session.map_data["edges"],
                    "blocked_edges": list(session.map_data.get("blocked_edges", []))
                    + [
                        e
                        for e in session.pre_blocked_edges
                        if e not in session.map_data.get("blocked_edges", [])
                    ],
                }

        return {
            "nodes": map_data["nodes"],
            "edges": map_data["edges"],
            "blocked_edges": map_data.get("blocked_edges", []),
        }


@router.post("/map/block")
async def block_map_edge(body: BlockEdgeRequest):
    """Block a map edge before optimization or during a running simulation."""
    async with store.lock:
        session = store.get_session(body.simulation_id)
        map_data = (
            session.simulator.map_data
            if session.simulator is not None
            else session.map_data
        )
        nodes = map_data["nodes"]
        if body.from_node not in nodes or body.to_node not in nodes:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown node ID in edge ({body.from_node}, {body.to_node})",
            )

        edge_key = tuple(sorted((body.from_node, body.to_node)))
        existing_edges = {tuple(sorted((e[0], e[1]))) for e in map_data["edges"]}
        if edge_key not in existing_edges:
            raise HTTPException(
                status_code=400,
                detail=f"Edge ({body.from_node}, {body.to_node}) does not exist on the map",
            )

        # Before start (sim time 0, not running): store for the next optimization run.
        if session.simulator is None or (
            not session.running and session.simulator.current_time == 0.0
        ):
            if not any(
                tuple(sorted((e[0], e[1]))) == edge_key
                for e in session.pre_blocked_edges
            ):
                session.pre_blocked_edges.append([body.from_node, body.to_node])

            replanned: list[str] = []
            failed: list[str] = []
            if session.simulator is not None:
                before_events = len(session.simulator.events)
                session.simulator.block_edge(body.from_node, body.to_node)
                new_events = session.simulator.events[before_events:]
                replanned = [e["message"] for e in new_events if e["type"] == "replanned"]
                failed = [e["message"] for e in new_events if e["type"] == "mission_failed"]

            safe_db_call(
                save_blocked_edge,
                session.simulation_id,
                body.from_node,
                body.to_node,
                "pre_optimization",
            )
            return {
                "simulation_id": session.simulation_id,
                "blocked_edge": [body.from_node, body.to_node],
                "mode": "pre_optimization",
                "replanned_missions": replanned,
                "failed_missions": failed,
                "stranded_drones": [],
            }

        # Live simulation: replan active and queued missions immediately.
        before_events = len(session.simulator.events)
        session.simulator.block_edge(body.from_node, body.to_node)
        new_events = session.simulator.events[before_events:]
        safe_db_call(
            save_blocked_edge,
            session.simulation_id,
            body.from_node,
            body.to_node,
            "live",
        )
        return {
            "simulation_id": session.simulation_id,
            "blocked_edge": [body.from_node, body.to_node],
            "mode": "live",
            "replanned_missions": [
                e["message"] for e in new_events if e["type"] == "replanned"
            ],
            "failed_missions": [
                e["message"] for e in new_events if e["type"] == "mission_failed"
            ],
            "stranded_drones": [
                e["message"] for e in new_events if e["type"] == "drone_stranded"
            ],
        }


@router.post("/simulation/initialize")
async def initialize_simulation():
    """Load fresh data, stop any previous running task, and create a new simulation."""
    old_task = None
    async with store.lock:
        if store.latest_id is not None and store.latest_id in store.sessions:
            old_task = store.detach_session_task(store.sessions[store.latest_id])
    await store.await_task_cancel(old_task)

    async with store.lock:
        session = store.create_session()
        safe_db_call(
            save_simulation_init,
            session.simulation_id,
            session.drones,
            session.orders,
        )
        return {
            "simulation_id": session.simulation_id,
            "status": "initialized",
            "current_time": 0.0,
        }


@router.post("/simulation/start")
async def start_simulation(
    body: SimulationStartRequest = Body(default_factory=SimulationStartRequest),
):
    """Start advancing the simulation in a background asyncio task."""
    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)

        if session.running:
            return {
                "simulation_id": session.simulation_id,
                "status": "already_running",
                "running": True,
                "speed": session.speed,
                "current_time": session.simulator.current_time,
            }

        session.speed = body.speed
        session.running = True
        session.simulator.resume()
        session.task = asyncio.create_task(run_simulation_loop(session))
        return {
            "simulation_id": session.simulation_id,
            "status": "running",
            "running": True,
            "speed": session.speed,
            "current_time": session.simulator.current_time,
        }


@router.post("/simulation/pause")
async def pause_simulation(
    body: SimulationControlRequest = Body(default_factory=SimulationControlRequest),
):
    """Pause the simulation and stop its background task."""
    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        task = store.detach_session_task(session)
    await store.await_task_cancel(task)

    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        session.simulator.pause()
        sim_state = session.simulator.get_state()
        missions_with_routes = build_missions_with_routes(session.simulator, sim_state)
        analytics = compute_analytics(
            session.drones, session.orders, session.csp_result, sim_state
        ) | {"simulation_id": session.simulation_id}
        safe_db_call(
            save_simulation_snapshot,
            session.simulation_id,
            sim_state,
            missions_with_routes,
            analytics,
            "paused",
        )
        return {
            "simulation_id": session.simulation_id,
            "status": "paused",
            "running": False,
            "current_time": session.simulator.current_time,
        }


@router.post("/simulation/reset")
async def reset_simulation(
    body: SimulationControlRequest = Body(default_factory=SimulationControlRequest),
):
    """Stop the background task and restore the post-optimization initial state."""
    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        task = store.detach_session_task(session)
    await store.await_task_cancel(task)

    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        # Save a pre-reset snapshot only if the simulation made progress; never save zeroed state.
        if session.simulator.current_time > 0.0:
            sim_state = session.simulator.get_state()
            missions_with_routes = build_missions_with_routes(
                session.simulator, sim_state
            )
            analytics = compute_analytics(
                session.drones, session.orders, session.csp_result, sim_state
            ) | {"simulation_id": session.simulation_id}
            safe_db_call(
                save_simulation_snapshot,
                session.simulation_id,
                sim_state,
                missions_with_routes,
                analytics,
                "reset",
            )
        session.simulator.reset()
        return {
            "simulation_id": session.simulation_id,
            "status": "reset",
            "running": False,
            "current_time": session.simulator.current_time,
        }


@router.post("/simulation/step")
async def step_simulation(body: SimulationStepRequest):
    """Manually advance the simulation by the requested number of simulated minutes."""
    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        task = store.detach_session_task(session)
    await store.await_task_cancel(task)

    async with store.lock:
        session = store.get_session(body.simulation_id)
        _require_simulator(session)
        session.simulator.resume()
        session.simulator.step(body.minutes)
        if session.simulator.is_done():
            sim_state = session.simulator.get_state()
            missions_with_routes = build_missions_with_routes(
                session.simulator, sim_state
            )
            analytics = compute_analytics(
                session.drones, session.orders, session.csp_result, sim_state
            ) | {"simulation_id": session.simulation_id}
            safe_db_call(
                save_simulation_snapshot,
                session.simulation_id,
                sim_state,
                missions_with_routes,
                analytics,
                "finished",
            )
        return _build_simulation_snapshot(session)


@router.get("/simulation/{simulation_id}")
async def get_simulation(simulation_id: str):
    """Return the full snapshot for the given simulation_id."""
    async with store.lock:
        session = store.get_session(simulation_id)
        return _build_simulation_snapshot(session)


@router.get("/analytics", response_model=AnalyticsOut)
async def get_analytics(simulation_id: str | None = None):
    """Return real analytics computed from CSPResult and Simulator state."""
    async with store.lock:
        session = store.get_session(simulation_id)
        if session.csp_result is None or session.simulator is None:
            raise HTTPException(
                status_code=409,
                detail="No optimization has been run yet; call POST /api/optimization/run first",
            )
        metrics = compute_analytics(
            session.drones,
            session.orders,
            session.csp_result,
            session.simulator.get_state(),
        )
        return metrics | {"simulation_id": session.simulation_id}


@router.get("/simulations")
async def get_simulation_history():
    """Return persisted simulation history from SQLite."""
    return list_simulations()


@router.get("/simulations/{simulation_id}/analytics")
async def get_persisted_simulation_analytics(simulation_id: str):
    """Return the latest persisted analytics snapshot for a simulation from SQLite."""
    snapshot = get_latest_analytics_snapshot(simulation_id)
    if snapshot is None:
        raise HTTPException(
            status_code=404,
            detail=f"No analytics snapshot found for simulation '{simulation_id}'",
        )
    return snapshot
