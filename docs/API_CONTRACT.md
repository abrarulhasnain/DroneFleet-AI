# DroneFleet AI — API Contract

## How to Run
From `backend/`:
```powershell
py -m uvicorn main:app --reload
# or using the project virtual environment:
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```
Base URL: `http://127.0.0.1:8000`
CORS enabled for `http://localhost:5173` and `http://localhost:3000`.

## Units & Status Enums
- **Distance**: `km` (kilometers)
- **Time / Simulation Clock**: `minutes` (simulated minutes)
- **Battery / Energy**: `%` (0–100 percentage; `planned_energy_pct` and `actual_energy_pct` are the sum of battery percentage points across missions/assignments)
- **Speed (background loop)**: simulated minutes per real second (default `2.0`)
- **Drone `status`**: `available`, `assigned`, `delivering`, `returning`, `charging`, `unavailable`
- **Order `status`**: `pending`, `assigned`, `in_transit`, `delivered`, `unassigned`, `failed`
- **Order `priority`**: `normal`, `urgent`, `critical`
- **Mission `state`**: `pending`, `assigned`, `dispatching`, `delivering`, `returning`, `completed`, `failed`

---

## Endpoints

### 1. `GET /api/drones`
Optional query: `?simulation_id=<id>` (default: latest simulation; returns initial JSON drones if no simulation exists).

Sample response (`docs/samples/drones.json`):
```json
[
  {
    "drone_id": "D1",
    "battery": 100.0,
    "status": "available",
    "current_position": [0.0, 0.0],
    "assigned_order": null,
    "remaining_route": [],
    "progress": 0.0
  }
]
```

### 2. `GET /api/orders`
Optional query: `?simulation_id=<id>` (default: latest simulation; returns initial JSON orders if no simulation exists).

Sample response (`docs/samples/orders.json`):
```json
[
  {
    "order_id": "O1",
    "description": "Emergency insulin pack",
    "destination": "EMER_1",
    "weight_kg": 1.5,
    "priority": "critical",
    "release_time": 0,
    "deadline": 20,
    "status": "delivered",
    "assigned_drone_id": "D2",
    "unassigned_reason": null
  }
]
```

### 3. `GET /api/map`
Optional query: `?simulation_id=<id>`. Returns `nodes`, `edges`, and `blocked_edges` (`docs/samples/map.json`).

### 4. `POST /api/simulation/initialize`
Loads fresh copies of map, drones, and orders, stops any previously running background task, and creates a new simulation.

Response (`docs/samples/initialize.json`):
```json
{
  "simulation_id": "sim-1",
  "status": "initialized",
  "current_time": 0.0
}
```

### 5. `POST /api/optimization/run`
Request body (optional):
```json
{
  "simulation_id": "sim-1",
  "max_nodes": 50000
}
```
Runs `CSP + Backtracking + A*` (passing any pre-optimization blocked edges) and initializes the `Simulator`.

Response (`docs/samples/optimization_run.json`):
```json
{
  "simulation_id": "sim-1",
  "assignments": [
    {
      "order_id": "O1",
      "drone_id": "D2",
      "route": ["DEPOT", "N3", "EMER_1"],
      "return_route": ["EMER_1", "N3", "DEPOT"],
      "distance": 12.867956800420359,
      "estimated_time": 14.847642462023492,
      "estimated_energy": 28.824223232941605,
      "departure_time": 0.0,
      "arrival_time": 7.423821231011746
    }
  ],
  "unassigned_orders": [
    {
      "order_id": "O18",
      "reason": "too heavy: 6.5 kg exceeds every available drone payload"
    }
  ],
  "algorithm": "CSP + Backtracking + A*",
  "execution_time_ms": 208.07639999975436,
  "expanded_nodes": 1941,
  "search_completed": true
}
```

### 6. `POST /api/simulation/start`
Request body (optional): `{"simulation_id": "sim-1", "speed": 2.0}`.
Starts the background `asyncio` loop. Calling when already running returns `200` with `"status": "already_running"`.

### 7. `POST /api/simulation/pause`
Request body (optional): `{"simulation_id": "sim-1"}`.
Stops the background task and pauses the simulator.

### 8. `POST /api/simulation/reset`
Request body (optional): `{"simulation_id": "sim-1"}`.
Stops the background task and restores the post-optimization initial state (`current_time: 0.0`) while keeping the optimization result.

### 9. `POST /api/simulation/step`
Request body: `{"minutes": 5.0, "simulation_id": "sim-1"}`.
Manually advances simulated time and returns the full simulation snapshot.

### 10. `GET /api/simulation/{simulation_id}`
Returns `simulation_id`, `running`, `speed`, `current_time`, `drones`, `missions` (with `route`, `return_route`, `delivered_at`, `late`, `energy_used`, `distance_flown`, `failure_reason`), `orders`, `events`, and `late_deliveries` (`docs/samples/simulation_state.json`).

### 11. `POST /api/map/block`
Request body: `{"from": "DEPOT", "to": "N1", "simulation_id": "sim-1"}`.
Before optimization/start (`t=0`, not running), stores the block for the next `/api/optimization/run`. During a live simulation, calls `simulator.block_edge` and returns `replanned_missions`, `failed_missions`, and `stranded_drones`. Returns `400` on unknown node IDs or non-existent edges.

### 12. `GET /api/analytics`
Optional query: `?simulation_id=<id>` (default: latest). Returns `409` before optimization.
`average_delivery_time` is defined as the mean of `delivered_at - release_time` across delivered orders (`null` when `completed_deliveries == 0`). `planned_energy_pct` and `actual_energy_pct` are the sum of battery percentage points across missions/assignments.

Sample response (`docs/samples/analytics.json`):
```json
{
  "simulation_id": "sim-1",
  "total_orders": 20,
  "assigned": 13,
  "unassigned": 7,
  "completed_deliveries": 13,
  "late_deliveries": 0,
  "planned_distance_km": 180.83030615440296,
  "actual_distance_km": 180.83030615440296,
  "planned_energy_pct": 440.1539336661593,
  "actual_energy_pct": 440.1539336661593,
  "average_delivery_time": 28.156755732292666,
  "assignment_success_rate": 0.65,
  "csp_execution_time_ms": 208.07639999975436,
  "expanded_nodes": 1941,
  "search_completed": true,
  "constraint_violations": 0,
  "violation_details": []
}
```

## Error Codes
- `400`: Unknown node ID or non-existent edge in `POST /api/map/block`
- `404`: Unknown `simulation_id`
- `409`: Invalid call order (e.g. `start`, `step`, or `analytics` before `initialize` / `optimization/run`)
- `422`: Invalid request body (e.g. `minutes <= 0`, `max_nodes <= 0`, missing required fields)

### 13. `GET /api/simulations`
Returns the persisted simulation history list from SQLite (`simulation_id`, `created_at`, `status`, `current_time`, `has_analytics`).
Note: a running simulation is not resumed after a server restart; only persisted history and analytics snapshots are kept.

### 14. `GET /api/simulations/{simulation_id}/analytics`
Returns the latest persisted analytics snapshot for `simulation_id` from SQLite (including `created_at` and `reason`: `finished`, `paused`, or `reset`), or `404` if not found.
