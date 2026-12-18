"""FastAPI application entry point for DroneFleet AI."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.drones import router as drones_router
from api.optimization import router as optimization_router
from api.orders import router as orders_router
from api.ai import router as ai_router
from api.simulation import router as simulation_router
from api.store import store
from database.database import init_db, safe_db_call

DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
]


def _get_cors_origins() -> list[str]:
    """Read comma-separated CORS origins from CORS_ORIGINS, falling back to localhost defaults."""
    raw = os.environ.get("CORS_ORIGINS", "")
    if not raw.strip():
        return DEFAULT_CORS_ORIGINS
    origins = [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
    return origins or DEFAULT_CORS_ORIGINS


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
    allow_origins=_get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Health check endpoint for deployment platforms."""
    return {"status": "ok"}


app.include_router(drones_router)
app.include_router(orders_router)
app.include_router(optimization_router)
app.include_router(ai_router)
app.include_router(simulation_router)
