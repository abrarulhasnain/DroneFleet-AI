"""FastAPI application entry point for DroneFleet AI."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.drones import router as drones_router
from api.optimization import router as optimization_router
from api.orders import router as orders_router
from api.simulation import router as simulation_router
from api.store import store
from database.database import init_db, safe_db_call


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB and manage background simulation tasks across startup/shutdown."""
    safe_db_call(init_db)
    store.sync_counter_from_db()
    yield
    await store.shutdown()


app = FastAPI(
    title="DroneFleet AI API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(drones_router)
app.include_router(orders_router)
app.include_router(optimization_router)
app.include_router(simulation_router)
