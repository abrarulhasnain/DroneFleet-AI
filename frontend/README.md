# DroneFleet AI: Frontend

A "Mission Control" dashboard for the DroneFleet AI project, a **software-only simulation** of medical drone delivery. All data is synthetic. No real drones, patients or locations are involved.

The frontend talks to the FastAPI backend in `../backend`. It shows the map, drones, orders, live events, the drone schedule and analytics, and it lets you control the simulation.

## Features

- Live SVG map with locations, roads, a restricted zone and blocked roads
- Drones moving on the map, with route highlight and click-to-select drone cards
- Battery bars and status for every drone
- KPI strip: delivered, unassigned, late deliveries, drones in flight and average battery
- Controls: **Run Demo** (one click), Initialize, Optimize, Start, Pause, Reset and manual Step, with a speed selector
- Orders list, assignment results (with the reason for every unassigned order) and a live event log
- Block a road during the run and see the missions replan
- Schedule page: a timeline of every drone's trips with priorities, deadlines and real delivery times
- Analytics page: counters, planned vs actual charts, assigned vs unassigned chart and the history of past runs
- "How it works" page explaining CSP, A*, UCS and the battery model
- Toast notifications and an error boundary (a crash shows a message instead of a white screen)

## Tech

React, Vite, Tailwind CSS, Framer Motion, Recharts and lucide-react. Plain JavaScript. The Inter font is bundled with the app, so no internet connection is needed.

## How to run (Windows PowerShell)

The backend must be running first. Use two terminals.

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

Optional: create `frontend/.env` with the backend address. If the file is missing, the default below is used.

```
VITE_API_URL=http://127.0.0.1:8000
```

To check that the project builds without errors:

```powershell
npm run build
```

## How to use

**Quick demo:** click **Run Demo**. It initializes a simulation, runs the optimization and starts the simulation in one step.

**Step by step:**

1. Click **Initialize** to create a simulation.
2. Click **Optimize** to run CSP + Backtracking + A* and assign orders to drones.
3. Click **Start** (or use **Step**) to run the simulation. The map polls the backend every second.
4. Optionally use **Block a road** during the run to block a road and watch the missions replan.
5. Open the **Schedule** tab to see the plan, and the **Analytics** tab for the results.

The buttons are only enabled in a valid order, so the backend's 409 "wrong call order" errors are avoided. Any backend error is shown as a notification in the bottom-right corner.

## Folder structure

```
frontend/
  index.html
  public/favicon.svg
  src/
    main.jsx                 app entry, font and error boundary
    App.jsx                  page layout and tabs
    api.js                   one function per backend endpoint
    constants.js             colors for drone status and map locations
    index.css                color palette and global styles
    hooks/
      useSimulation.js       simulation state, buttons and live polling
    components/
      MapView.jsx            SVG map, routes and drones
      ControlBar.jsx         clock, status and control buttons
      KpiStrip.jsx           summary cards above the dashboard
      DronePanel.jsx         drone cards with battery bars
      RightPanel.jsx         orders, assignments and events tabs
      BlockEdgePanel.jsx     block a road tool
      TimelinePage.jsx       drone schedule timeline
      AnalyticsPage.jsx      counters, charts and run history
      HowItWorks.jsx         explanation page
      Toast.jsx              notifications
      ErrorBoundary.jsx      catches crashes instead of a white screen
```

## Notes

- API field names and units come from `docs/API_CONTRACT.md`: distance in km, time in simulated minutes, battery in percent.
- Map coordinates can be negative, so the map computes a scale and offset to fit the screen, and flips the y axis.
- The Schedule page shows the plan made by the CSP. After a road is blocked, only routes are replanned and the CSP is not re-run, so real delivery times can drift from the plan and a delivery can become late.
- A running simulation is not resumed after a backend restart. Only the history is kept.
- If the backend does not send a `status` field, the frontend decides that a simulation is finished when every mission is completed or failed.