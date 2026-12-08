# DroneFleet AI

DroneFleet AI is a **simulation-only** backend and API for planning and simulating autonomous medical drone deliveries on a **synthetic** city map. It combines **CSP + Backtracking** for drone-to-order scheduling with **A\*** (and **UCS** for comparison) for shortest-path routing, plus a time-stepped simulator with live edge-blocking and SQLite persistence.

## Folder Structure

```text
DroneFleet-AI/
├── backend/
│   ├── algorithms/      # Graph helpers, UCS, A*, CSP, Backtracking, compare.py
│   ├── api/             # FastAPI routers, schemas, in-memory store
│   ├── data/            # Synthetic map.json, drones.json, orders.json
│   ├── database/        # SQLite persistence (SQLAlchemy models & DB helpers)
│   ├── simulation/      # Drone, Order, Mission, battery, feasibility, Simulator
│   ├── tests/           # Pytest suite (84 tests)
│   ├── main.py          # FastAPI entrypoint
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── API_CONTRACT.md
│   ├── ALGORITHM_COMPARISON.md
│   ├── TEST_REPORT.md
│   ├── algorithms.md
│   ├── architecture.md
│   ├── proposal.md
│   └── samples/         # Sample JSON payloads
├── frontend/            # Frontend workspace
├── LICENSE
└── README.md
```

## Running on Windows PowerShell

All backend commands are run from `backend/`:

```powershell
cd backend

# 1. Create and activate a virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the test suite
py -m pytest

# 4. Run the A* vs UCS + CSP comparison script (optional: add --write to update docs/ALGORITHM_COMPARISON.md)
py -m algorithms.compare

# 5. Start the FastAPI server
py -m uvicorn main:app --reload
```

- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- Base API URL: `http://127.0.0.1:8000`

## API Endpoints

Full request/response details and error codes are documented in [docs/API_CONTRACT.md](docs/API_CONTRACT.md).

| Method & Path | Purpose |
| --- | --- |
| `GET /api/drones` | List drones (initial JSON or latest/selected simulation) |
| `GET /api/orders` | List orders (initial JSON or latest/selected simulation) |
| `GET /api/map` | Get map nodes, edges, and blocked edges |
| `POST /api/simulation/initialize` | Create a new simulation from fresh synthetic data |
| `POST /api/optimization/run` | Run `CSP + Backtracking + A*` and initialize the simulator |
| `POST /api/simulation/start` | Start the background simulation loop |
| `POST /api/simulation/pause` | Pause the background simulation loop |
| `POST /api/simulation/reset` | Reset simulation clock to `0.0` while keeping the optimization result |
| `POST /api/simulation/step` | Manually advance simulated time by `minutes` |
| `GET /api/simulation/{simulation_id}` | Get full simulation state snapshot |
| `POST /api/map/block` | Block an edge pre-optimization or live during simulation |
| `GET /api/analytics` | Compute and return analytics for a simulation |
| `GET /api/simulations` | List persisted simulation history from SQLite |
| `GET /api/simulations/{simulation_id}/analytics` | Get the latest persisted analytics snapshot for a simulation |

## Documentation & Reports

- [docs/API_CONTRACT.md](docs/API_CONTRACT.md) — Endpoint specifications, units, status enums, and error codes
- [docs/ALGORITHM_COMPARISON.md](docs/ALGORITHM_COMPARISON.md) — UCS vs A\* and CSP + Backtracking benchmark results
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) — 10-scenario coverage map and full `pytest -v` output

## Assumptions and Limitations

- **One order per trip**: Each mission carries a single order from `DEPOT` to its destination and returns to `DEPOT` before starting another trip.
- **Unloading time ignored**: Arrival at the destination completes delivery immediately without an unloading delay.
- **Drones recharge to 100% at the depot**: Between trips (when needed), drones recharge up to 100% at the depot rather than partial-charging.
- **Trips ordered by deadline heuristic**: For a drone with multiple assigned orders, trips are ordered by deadline; optimality is within this deadline-ordered schedule model.
- **`block_edge` replans routes only**: Blocking an edge during a live simulation replans affected drone routes via A\*, but does **not** re-run the CSP to reassign orders across drones.
- **Educational battery model**: Energy consumption is computed from a simplified linear distance-and-payload formula rather than physical aerodynamics or wind.
- **Running simulations are not resumed after restart**: SQLite stores simulation history and analytics snapshots, but an in-progress background simulation is not resumed if the server restarts.
- **All data is synthetic**: Map nodes, edges, drones, and orders are synthetic test data for simulation only.
