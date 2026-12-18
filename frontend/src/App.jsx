import { useEffect, useState } from "react";
import {
  Plane, Map as MapIcon, Package, Activity,
  LayoutDashboard, BarChart3, BookOpen, CalendarClock,
  Scale, Brain,
} from "lucide-react";
import { getMap, getDrones, getOrders } from "./api";
import MapView from "./components/MapView";
import ControlBar from "./components/ControlBar";
import AlgorithmBar from "./components/AlgorithmBar";
import KpiStrip from "./components/KpiStrip";
import DronePanel from "./components/DronePanel";
import RightPanel from "./components/RightPanel";
import BlockEdgePanel from "./components/BlockEdgePanel";
import AnalyticsPage from "./components/AnalyticsPage";
import TimelinePage from "./components/TimelinePage";
import OptimizerComparePage from "./components/OptimizerComparePage";
import ExpertSystemPage from "./components/ExpertSystemPage";
import HowItWorks from "./components/HowItWorks";
import Toast from "./components/Toast";
import useSimulation from "./hooks/useSimulation";

// Card used for every column. "flush" removes the padding (the map needs the full area).
function Panel({ title, icon: Icon, children, flush = false, className = "" }) {
  return (
    <section
      className={`flex min-h-0 flex-col rounded-xl border border-edge bg-surface ${className}`}
    >
      <header className="flex items-center gap-2 border-b border-edge px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-mute">
        <Icon size={14} className="text-accent" />
        {title}
      </header>
      {flush ? (
        <div className="relative min-h-0 flex-1">
          <div className="absolute inset-0">{children}</div>
        </div>
      ) : (
        <div className="min-h-0 flex-1 overflow-auto p-4">{children}</div>
      )}
    </section>
  );
}

// Page tab button in the top bar
function TabButton({ active, icon: Icon, label, onClick }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
        active ? "bg-accent/15 text-accent" : "text-mute hover:text-ink"
      }`}
    >
      <Icon size={14} />
      {label}
    </button>
  );
}

export default function App() {
  // "checking" | "online" | "offline"
  const [connection, setConnection] = useState("checking");
  const [error, setError] = useState("");
  const [mapData, setMapData] = useState(null);
  const [initialDrones, setInitialDrones] = useState([]);
  const [initialOrders, setInitialOrders] = useState([]);
  const [selectedId, setSelectedId] = useState(null); // selected drone
  const [searchOverlay, setSearchOverlay] = useState(null); // animated search overlay
  const [page, setPage] = useState("dashboard"); // "dashboard" | "schedule" | "analytics" | "optimizers" | "expert" | "how"

  // The simulation brain (state, buttons, polling)
  const simulation = useSimulation();

  // Load drones and orders once
  useEffect(() => {
    getDrones().then(setInitialDrones).catch(() => {});
    getOrders().then(setInitialOrders).catch(() => {});
  }, []);

  // Load the map. It reloads after initialize or after a road is blocked.
  useEffect(() => {
    getMap(simulation.simId)
      .then((data) => {
        setMapData(data);
        setConnection("online");
      })
      .catch((e) => {
        setConnection("offline");
        setError(e.message);
      });
  }, [simulation.simId, simulation.mapVersion]);

  // Use live data when a simulation exists, otherwise the initial data
  const liveDrones = simulation.sim?.drones;
  const drones = liveDrones && liveDrones.length > 0 ? liveDrones : initialDrones;
  const liveOrders = simulation.sim?.orders;
  const orders = liveOrders && liveOrders.length > 0 ? liveOrders : initialOrders;
  const missions = simulation.sim?.missions || [];
  const events = simulation.sim?.events || [];

  const dot = { checking: "bg-warn", online: "bg-ok", offline: "bg-bad" }[connection];

  return (
    <div className="flex h-full flex-col gap-3 p-3">
      {/* ---- Top bar ---- */}
      <header className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-edge bg-surface px-4 py-2">
        <div className="flex items-center gap-3">
          <Plane size={20} className="text-accent" />
          <h1 className="text-base font-semibold tracking-wide text-ink">
            DroneFleet <span className="text-accent">AI</span>
          </h1>
          <span className="hidden text-xs text-faint md:inline">
            Medical drone delivery simulation
          </span>
        </div>

        <div className="flex gap-1 rounded-lg bg-canvas p-1">
          <TabButton active={page === "dashboard"} icon={LayoutDashboard} label="Dashboard" onClick={() => setPage("dashboard")} />
          <TabButton active={page === "schedule"} icon={CalendarClock} label="Schedule" onClick={() => setPage("schedule")} />
          <TabButton active={page === "analytics"} icon={BarChart3} label="Analytics" onClick={() => setPage("analytics")} />
          <TabButton active={page === "optimizers"} icon={Scale} label="Optimizer Compare" onClick={() => setPage("optimizers")} />
          <TabButton active={page === "expert"} icon={Brain} label="Expert System" onClick={() => setPage("expert")} />
          <TabButton active={page === "how"} icon={BookOpen} label="How it works" onClick={() => setPage("how")} />
        </div>

        <div className="flex items-center gap-2 text-xs text-mute">
          <span className={`h-2 w-2 rounded-full ${dot}`} />
          {connection === "online" && "Backend connected"}
          {connection === "checking" && "Connecting..."}
          {connection === "offline" && "Backend offline"}
        </div>
      </header>

      {connection === "offline" && (
        <div className="rounded-xl border border-bad/30 bg-bad/10 px-4 py-2 text-sm text-bad">
          {error}
        </div>
      )}

      {/* ---- Control bar is shown on every page ---- */}
      <ControlBar simulation={simulation} />

      {/* ---- KPI strip + Route Search bar (dashboard only) ---- */}
      {page === "dashboard" && (
        <>
          <KpiStrip
            drones={drones}
            orders={orders}
            sim={simulation.sim}
            optimization={simulation.optimization}
          />
          <AlgorithmBar
            mapData={mapData}
            algorithm={simulation.routeAlgorithm}
            busy={simulation.busy}
            onChangeAlgorithm={simulation.changeRouteAlgorithm}
            onOverlayChange={setSearchOverlay}
          />
        </>
      )}

      {page === "dashboard" && (
        <main className="grid min-h-0 flex-1 grid-cols-1 gap-3 lg:grid-cols-[280px_1fr_340px]">
          <Panel title="Drones" icon={Activity}>
            <DronePanel drones={drones} selectedId={selectedId} onSelect={setSelectedId} />
          </Panel>

          <Panel title="Live Map" icon={MapIcon} flush className="min-h-[480px]">
            <MapView
              mapData={mapData}
              drones={drones}
              missions={missions}
              selectedId={selectedId}
              onSelectDrone={setSelectedId}
              searchOverlay={searchOverlay}
            />
          </Panel>

          <Panel title="Orders and Events" icon={Package}>
            <RightPanel orders={orders} optimization={simulation.optimization} events={events} />
            <BlockEdgePanel
              mapData={mapData}
              simId={simulation.simId}
              busy={simulation.busy}
              onBlock={simulation.block}
              result={simulation.blockResult}
            />
          </Panel>
        </main>
      )}

      {page === "schedule" && (
        <main className="min-h-0 flex-1 overflow-auto rounded-xl border border-edge bg-surface p-4">
          <TimelinePage
            drones={drones}
            orders={orders}
            optimization={simulation.optimization}
            missions={missions}
            currentTime={simulation.sim?.current_time || 0}
          />
        </main>
      )}

      {page === "analytics" && (
        <main className="min-h-0 flex-1 overflow-auto rounded-xl border border-edge bg-surface p-4">
          <AnalyticsPage simId={simulation.simId} phase={simulation.phase} />
        </main>
      )}

      {page === "optimizers" && (
        <main className="min-h-0 flex-1 overflow-auto rounded-xl border border-edge bg-surface p-4">
          <OptimizerComparePage />
        </main>
      )}

      {page === "expert" && (
        <main className="min-h-0 flex-1 overflow-auto rounded-xl border border-edge bg-surface p-4">
          <ExpertSystemPage />
        </main>
      )}

      {page === "how" && (
        <main className="min-h-0 flex-1 overflow-auto rounded-xl border border-edge bg-surface p-4">
          <HowItWorks />
        </main>
      )}

      {/* ---- Notifications (bottom-right corner) ---- */}
      <Toast message={simulation.message} />
    </div>
  );
}