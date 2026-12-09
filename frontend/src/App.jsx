import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Plane, Map as MapIcon, Package, Activity } from "lucide-react";
import { getMap, getDrones } from "./api";
import MapView from "./components/MapView";
import ControlBar from "./components/ControlBar";
import DronePanel from "./components/DronePanel";
import useSimulation from "./hooks/useSimulation";

// Chhota sa dabba jo har panel ke liye use hoga
function Panel({ title, icon: Icon, children, className = "" }) {
  return (
    <section
      className={`flex flex-col rounded-2xl border border-line bg-panel/80 backdrop-blur ${className}`}
    >
      <header className="flex items-center gap-2 border-b border-line px-4 py-3 text-sm font-semibold tracking-wide text-slate-300">
        <Icon size={16} className="text-glow" />
        {title}
      </header>
      <div className="flex-1 overflow-auto p-4">{children}</div>
    </section>
  );
}

export default function App() {
  // "checking" | "online" | "offline"
  const [connection, setConnection] = useState("checking");
  const [error, setError] = useState("");
  const [mapData, setMapData] = useState(null);
  const [initialDrones, setInitialDrones] = useState([]);
  const [selectedId, setSelectedId] = useState(null); // kaunsa drone chuna hua hai

  // Simulation ka poora dimaag (state + buttons ka kaam)
  const simulation = useSimulation();

  // Page khulte hi map aur drones load karo (isi se connection bhi pata chal jata hai)
  useEffect(() => {
    getMap()
      .then((data) => {
        setMapData(data);
        setConnection("online");
      })
      .catch((e) => {
        setConnection("offline");
        setError(e.message);
      });

    getDrones()
      .then(setInitialDrones)
      .catch(() => {});
  }, []);

  // Simulation chal rahi ho to uske live drones, warna shuru wale drones
  const liveDrones = simulation.sim?.drones;
  const drones = liveDrones && liveDrones.length > 0 ? liveDrones : initialDrones;
  const missions = simulation.sim?.missions || [];

  const dot = {
    checking: "bg-amber-400",
    online: "bg-emerald-400",
    offline: "bg-red-500",
  }[connection];

  return (
    <div className="flex h-full flex-col gap-3 p-3">
      {/* ---- Top bar ---- */}
      <motion.header
        initial={{ opacity: 0, y: -12 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-between rounded-2xl border border-line bg-panel/80 px-5 py-3"
      >
        <div className="flex items-center gap-3">
          <Plane className="text-glow" />
          <h1 className="text-lg font-bold tracking-wider">
            DroneFleet <span className="text-glow">AI</span>
          </h1>
          <span className="hidden text-xs text-slate-500 sm:inline">
            Medical drone delivery simulation
          </span>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span className={`h-2.5 w-2.5 animate-pulse rounded-full ${dot}`} />
          {connection === "online" && "Backend connected"}
          {connection === "checking" && "Connecting..."}
          {connection === "offline" && "Backend offline"}
        </div>
      </motion.header>

      {connection === "offline" && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2 text-sm text-red-300">
          {error}
        </div>
      )}

      {/* ---- Control bar (buttons + clock) ---- */}
      <ControlBar simulation={simulation} />

      {/* ---- 3 columns: drones | map | orders ---- */}
      <main className="grid min-h-0 flex-1 grid-cols-1 gap-3 lg:grid-cols-[300px_1fr_340px]">
        <Panel title="Drones" icon={Activity}>
          <DronePanel drones={drones} selectedId={selectedId} onSelect={setSelectedId} />
        </Panel>

        <Panel title="Live Map" icon={MapIcon}>
          <MapView
            mapData={mapData}
            drones={drones}
            missions={missions}
            selectedId={selectedId}
            onSelectDrone={setSelectedId}
          />
        </Panel>

        <Panel title="Orders and Events" icon={Package}>
          <p className="text-sm text-slate-500">Orders aur events yahan aayenge (F5).</p>
        </Panel>
      </main>
    </div>
  );
}