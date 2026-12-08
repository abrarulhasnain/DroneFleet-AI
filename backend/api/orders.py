"""Orders API router."""
from fastapi import APIRouter

from api.schemas import OrderOut
from api.store import store
from simulation.loader import load_orders

router = APIRouter(prefix="/api", tags=["orders"])


@router.get("/orders", response_model=list[OrderOut])
async def get_orders(simulation_id: str | None = None):
    """Return live order states for a simulation, or initial orders if none exists."""
    async with store.lock:
        if simulation_id is None and store.latest_id is None:
            source_orders = load_orders()
        else:
            session = store.get_session(simulation_id)
            if session.simulator is not None:
                source_orders = [
                    session.simulator.orders[o.order_id] for o in session.orders
                ]
            else:
                source_orders = session.orders

        return [
            OrderOut(
                order_id=o.order_id,
                description=o.description,
                destination=o.destination,
                weight_kg=o.weight_kg,
                priority=o.priority.value,
                release_time=o.release_time,
                deadline=o.deadline,
                status=o.status.value,
                assigned_drone_id=o.assigned_drone_id,
                unassigned_reason=o.unassigned_reason,
            )
            for o in source_orders
        ]
