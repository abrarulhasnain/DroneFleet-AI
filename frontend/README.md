# DroneFleet AI: Frontend

A "Mission Control" dashboard for the DroneFleet AI project, a **software-only simulation** of medical drone delivery. All data is synthetic. No real drones, patients or locations are involved.

The frontend talks to the FastAPI backend in `../backend`. It shows the map, drones, orders, live events and analytics, and it lets you control the simulation.

## Features

- Live SVG map with nodes, edges, restricted zone and blocked edges
- Drones moving on the map, with route highlight and a click-to-select drone card
- Battery bars and status for every drone
- Controls: Initialize, Optimize, Start, Pause, Reset and manual Step, with a speed selector
- Orders table, assignment results (with reasons for unassigned orders) and an event log
- Block edge tool: block a road during the simulation and see missions replan
- Analytics page: counters, planned vs actual charts, assigned vs unassigned chart, history of past runs
- "How it works" page explaining CSP, A*, UCS and the battery model

## Tech

React, Vite, Tailwind CSS, Framer Motion, Recharts and lucide-react. Plain JavaScript.

## How to run (Windows PowerShell)

The backend must be running first.

**Terminal 1: backend**

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m uvicorn main:app --reload
```

The API is then at `http://127.0.0.1:8000` (tester page: `/docs`).

**Terminal 2: frontend**

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Use `localhost`, not `127.0.0.1`, because the backend CORS allows `localhost`.

Optional: create `frontend/.env` with the backend address. If it is missing, the default is used.

```
VITE_API_URL=http://127.0.0.1:8000
```

## How to use

1. Click **Initialize** to create a simulation.
2. Click **Optimize** to run CSP + Backtracking + A* and assign orders to drones.
3. Click **Start** (or use **Step**) to run the simulation. The map polls the backend every second.
4. Optionally use **Block edge** during the run to block a road.
5. Open the **Analytics** tab for the results.

The buttons are only enabled in a valid order, so the backend's 409 "wrong call order" errors are avoided. Any backend error is shown as a message.

## Folder structure

```
frontend/src
  api.js                  one function per backend endpoint
  constants.js            drone status colours
  hooks/useSimulation.js  simulation state, buttons and polling
  components/
    MapView.jsx           SVG map and drones
    ControlBar.jsx        buttons and clock
    DronePanel.jsx        drone cards
    RightPanel.jsx        orders, assignments and events tabs
    BlockEdgePanel.jsx    block edge tool
    AnalyticsPage.jsx     counters, charts and history
    HowItWorks.jsx        explanation page
    ErrorBoundary.jsx     catches crashes instead of a white screen
```

## Notes

- API field names and units come from `docs/API_CONTRACT.md`: distance in km, time in simulated minutes, battery in %.
- Map coordinates can be negative, so the map computes a scale and offset to fit the screen.
- After a block, only routes are replanned. The CSP is not re-run, so a delivery can become late.
- A running simulation is not resumed after a backend restart. Only history is kept.