"""Drones API router."""
from fastapi import APIRouter

from api.schemas import DroneOut
from api.store import store
from simulation.loader import load_drones

router = APIRouter(prefix="/api", tags=["drones"])


@router.get("/drones", response_model=list[DroneOut])
async def get_drones(simulation_id: str | None = None):
    """Return live drone states for a simulation, or initial drones if none exists."""
    async with store.lock:
        if simulation_id is None and store.latest_id is None:
            return [
                DroneOut(
                    drone_id=d.drone_id,
                    battery=d.battery,
                    status=d.status.value,
                    current_position=[d.current_position[0], d.current_position[1]],
                    assigned_order=None,
                    remaining_route=[],
                    progress=0.0,
                )
                for d in load_drones()
            ]

        session = store.get_session(simulation_id)
        if session.simulator is not None:
            return session.simulator.get_state()["drones"]

        return [
            DroneOut(
                drone_id=d.drone_id,
                battery=d.battery,
                status=d.status.value,
                current_position=[d.current_position[0], d.current_position[1]],
                assigned_order=None,
                remaining_route=[],
                progress=0.0,
            )
            for d in session.drones
        ]
