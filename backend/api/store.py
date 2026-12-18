"""In-memory simulation store with asyncio locking and background runner."""
import asyncio
from copy import deepcopy
from dataclasses import dataclass, field

from fastapi import HTTPException

from algorithms.csp import CSPResult
from database.database import (
    get_max_simulation_number,
    safe_db_call,
    save_simulation_snapshot,
)
from simulation.analytics import compute_analytics
from simulation.drone import Drone
from simulation.loader import load_drones, load_map, load_orders
from simulation.order import Order
from simulation.simulator import Simulator


@dataclass
class SimulationSession:
    """State for one simulation instance."""

    simulation_id: str
    map_data: dict
    drones: list[Drone]
    orders: list[Order]
    pre_blocked_edges: list[list[str]] = field(default_factory=list)
    csp_result: CSPResult | None = None
    simulator: Simulator | None = None
    running: bool = False
    speed: float = 2.0  # simulated minutes per real second
    route_algorithm: str = "astar"  # routing algorithm used for planning/replanning
    task: asyncio.Task | None = None


class SimulationStore:
    """Thread/async-safe in-memory store for simulation sessions."""

    def __init__(self) -> None:
        self.sessions: dict[str, SimulationSession] = {}
        self.latest_id: str | None = None
        self.lock = asyncio.Lock()
        self._counter = 0

    def sync_counter_from_db(self) -> None:
        """Advance _counter past any simulation IDs already persisted in SQLite."""
        max_num = safe_db_call(get_max_simulation_number) or 0
        if max_num > self._counter:
            self._counter = max_num

    def create_session(self) -> SimulationSession:
        """Create a new session with fresh copies of the JSON data."""
        self.sync_counter_from_db()
        self._counter += 1
        sim_id = f"sim-{self._counter}"
        session = SimulationSession(
            simulation_id=sim_id,
            map_data=deepcopy(load_map()),
            drones=[d.model_copy(deep=True) for d in load_drones()],
            orders=[o.model_copy(deep=True) for o in load_orders()],
        )
        self.sessions[sim_id] = session
        self.latest_id = sim_id
        return session

    def get_session(self, simulation_id: str | None = None) -> SimulationSession:
        """Return the requested session or latest session, raising 404/409 if missing."""
        if simulation_id is not None:
            if simulation_id not in self.sessions:
                raise HTTPException(
                    status_code=404,
                    detail=f"Simulation '{simulation_id}' not found",
                )
            return self.sessions[simulation_id]

        if self.latest_id is None or self.latest_id not in self.sessions:
            raise HTTPException(
                status_code=409,
                detail="No simulation initialized; call POST /api/simulation/initialize first",
            )
        return self.sessions[self.latest_id]

    def detach_session_task(self, session: SimulationSession) -> asyncio.Task | None:
        """Mark session stopped and detach its background task (call under store.lock)."""
        session.running = False
        task = session.task
        session.task = None
        return task

    async def await_task_cancel(self, task: asyncio.Task | None) -> None:
        """Cancel and bounded-wait a detached task (call OUTSIDE store.lock)."""
        if task is None or task.done():
            return
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        if task.get_loop() is not current_loop:
            # Belongs to another event loop; drop the reference without awaiting.
            return
        task.cancel()
        try:
            await asyncio.wait_for(task, timeout=1.0)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            pass

    async def stop_session_task(self, session: SimulationSession) -> None:
        """Stop and bounded-wait the background task for a session (call OUTSIDE store.lock)."""
        async with self.lock:
            task = self.detach_session_task(session)
        await self.await_task_cancel(task)

    async def shutdown(self) -> None:
        """Stop all running background tasks on application shutdown."""
        async with self.lock:
            tasks = [
                self.detach_session_task(session)
                for session in list(self.sessions.values())
            ]
        for task in tasks:
            await self.await_task_cancel(task)


store = SimulationStore()


def build_missions_with_routes(simulator: Simulator, sim_state: dict) -> list[dict]:
    """Enrich simulator mission dicts with outbound and return routes."""
    return [
        m
        | {
            "route": list(simulator.missions[m["mission_id"]].outbound_route),
            "return_route": list(simulator.missions[m["mission_id"]].return_route),
        }
        for m in sim_state["missions"]
    ]


async def run_simulation_loop(session: SimulationSession, tick_seconds: float = 0.1) -> None:
    """Background asyncio loop advancing simulation time while session.running is True."""
    finished_payload: tuple[dict, list[dict], dict] | None = None
    try:
        while session.running:
            await asyncio.sleep(tick_seconds)
            async with store.lock:
                if not session.running or session.simulator is None:
                    break
                if session.simulator.is_done():
                    session.running = False
                    break
                session.simulator.step(session.speed * tick_seconds)
                if session.simulator.is_done():
                    session.running = False
                    sim_state = session.simulator.get_state()
                    missions_with_routes = build_missions_with_routes(
                        session.simulator, sim_state
                    )
                    analytics = compute_analytics(
                        session.drones,
                        session.orders,
                        session.csp_result,
                        sim_state,
                    ) | {"simulation_id": session.simulation_id}
                    finished_payload = (sim_state, missions_with_routes, analytics)
                    break
    except asyncio.CancelledError:
        session.running = False
        raise
    finally:
        session.running = False

    if finished_payload is not None:
        sim_state, missions_with_routes, analytics = finished_payload
        safe_db_call(
            save_simulation_snapshot,
            session.simulation_id,
            sim_state,
            missions_with_routes,
            analytics,
            "finished",
        )
