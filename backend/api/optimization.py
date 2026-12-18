"""Optimization API router."""
from fastapi import APIRouter, Body, HTTPException

from algorithms.backtracking import solve_csp
from algorithms.registry import get_route_algorithm
from api.schemas import OptimizationResultOut, OptimizationRunRequest
from api.store import build_missions_with_routes, store
from database.database import safe_db_call, save_optimization_run
from simulation.simulator import Simulator

router = APIRouter(prefix="/api", tags=["optimization"])


@router.post("/optimization/run", response_model=OptimizationResultOut)
async def run_optimization(
    body: OptimizationRunRequest = Body(default_factory=OptimizationRunRequest),
):
    """Run CSP + Backtracking (+ chosen route algorithm) on the target simulation and initialize its Simulator.

    ``route_algorithm`` (default ``astar``) is stored on the session and used for
    both the initial planning and any live replanning during this session.
    """
    try:
        route_fn = get_route_algorithm(body.route_algorithm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    async with store.lock:
        session = store.get_session(body.simulation_id)
        old_task = store.detach_session_task(session)
    await store.await_task_cancel(old_task)

    async with store.lock:
        session = store.get_session(body.simulation_id)
        session.route_algorithm = body.route_algorithm
        extra_blocked = session.pre_blocked_edges or None
        csp_result = solve_csp(
            session.map_data,
            session.drones,
            session.orders,
            max_nodes=body.max_nodes,
            extra_blocked_edges=extra_blocked,
            route_algorithm=session.route_algorithm,
        )

        # Keep simulator's map consistent with any pre-optimization blocked edges.
        sim = Simulator(
            session.map_data,
            session.drones,
            session.orders,
            csp_result,
            route_algorithm=session.route_algorithm,
        )
        for edge in session.pre_blocked_edges:
            key = tuple(sorted((edge[0], edge[1])))
            if not any(
                tuple(sorted((e[0], e[1]))) == key
                for e in sim.map_data.get("blocked_edges", [])
            ):
                sim.map_data.setdefault("blocked_edges", []).append(list(edge))

        session.csp_result = csp_result
        session.simulator = sim
        session.running = False

        sim_state = sim.get_state()
        missions_with_routes = build_missions_with_routes(sim, sim_state)
        safe_db_call(
            save_optimization_run,
            session.simulation_id,
            csp_result,
            missions_with_routes,
            sim.orders,
        )

        return csp_result.to_dict() | {
            "simulation_id": session.simulation_id,
            "route_algorithm": session.route_algorithm,
        }
