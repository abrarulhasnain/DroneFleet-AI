import { useCallback, useEffect, useRef, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Legend, CartesianGrid,
  PieChart, Pie, Cell, ResponsiveContainer,
} from "recharts";
import { RefreshCw, History } from "lucide-react";
import { getAnalytics, getSimulations, getSimulationAnalytics } from "../api";
import { COLORS } from "../constants";

// ---------- A number that counts up from 0 ----------
function AnimatedNumber({ value, decimals = 0, suffix = "" }) {
  const [shown, setShown] = useState(0);
  const prev = useRef(0);

  useEffect(() => {
    if (typeof value !== "number") return;
    const from = prev.current;
    const t0 = performance.now();
    let raf;
    const tick = (now) => {
      const p = Math.min((now - t0) / 600, 1); // 0.6 second animation
      setShown(from + (value - from) * p);
      if (p < 1) raf = requestAnimationFrame(tick);
      else prev.current = value;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);

  // The backend sends null for some values (e.g. average delivery time): show N/A
  if (typeof value !== "number") return <span>N/A</span>;
  return <span>{shown.toFixed(decimals)}{suffix}</span>;
}

// ---------- Small stat card ----------
const TONE = {
  accent: "text-accent",
  ok: "text-ok",
  warn: "text-warn",
  bad: "text-bad",
  violet: "text-violet",
  ink: "text-ink",
};

function StatCard({ label, value, decimals = 0, suffix = "", tone = "ink", hint }) {
  return (
    <div className="rounded-lg border border-edge bg-raised/50 px-4 py-3">
      <p className="text-[11px] font-medium uppercase tracking-wider text-faint">{label}</p>
      <p className={`mt-1 font-mono text-2xl font-semibold ${TONE[tone]}`}>
        <AnimatedNumber value={value} decimals={decimals} suffix={suffix} />
      </p>
      {hint && <p className="mt-0.5 text-[11px] text-faint">{hint}</p>}
    </div>
  );
}

function ChartBox({ title, children }) {
  return (
    <div className="rounded-lg border border-edge bg-raised/50 p-4">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-mute">{title}</p>
      <div className="h-56">{children}</div>
    </div>
  );
}

// Shared chart styling: matte, thin, no neon
const tooltipStyle = {
  background: "#1b212a",
  border: "1px solid #262e39",
  borderRadius: 8,
  color: "#e7eaee",
  fontSize: 12,
};
const axisTick = { fill: "#8b96a5", fontSize: 11 };
const legendFormatter = (value) => <span style={{ color: "#8b96a5", fontSize: 12 }}>{value}</span>;

function BarsChart({ rows, actualColor }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} barGap={6} margin={{ top: 4, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid stroke="#262e39" strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="name" tick={axisTick} axisLine={false} tickLine={false} />
        <YAxis tick={axisTick} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
        <Legend iconType="circle" iconSize={8} formatter={legendFormatter} />
        <Bar dataKey="Planned" fill={COLORS.violet} radius={[4, 4, 0, 0]} maxBarSize={56} />
        <Bar dataKey="Actual" fill={actualColor} radius={[4, 4, 0, 0]} maxBarSize={56} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export default function AnalyticsPage({ simId, phase }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [viewing, setViewing] = useState(null); // id of a past run, if one is open

  // Analytics of the current simulation
  const load = useCallback(async () => {
    setViewing(null);
    if (!simId) {
      setData(null);
      setError("Initialize and optimize a simulation first, then the analytics will appear here.");
      return;
    }
    try {
      const res = await getAnalytics(simId);
      setData(res);
      setError("");
    } catch (e) {
      setData(null);
      setError(e.message); // e.g. 409: optimization has not run yet
    }
  }, [simId]);

  const loadHistory = useCallback(() => {
    getSimulations()
      .then((res) => setHistory(Array.isArray(res) ? res : res.simulations || []))
      .catch(() => setHistory([]));
  }, []);

  // Load when the page opens or the simulation changes
  useEffect(() => {
    load();
    loadHistory();
  }, [load, loadHistory]);

  // While the simulation runs, refresh the numbers every 2 seconds
  useEffect(() => {
    if (phase !== "running" || viewing) return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [phase, viewing, load]);

  // Open the analytics of a past run
  const openPast = async (id) => {
    try {
      const res = await getSimulationAnalytics(id);
      setData(res.analytics ?? res.snapshot ?? res); // the snapshot can have different shapes
      setViewing(id);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  const d = data;
  const distanceRows = d
    ? [{ name: "Distance (km)", Planned: d.planned_distance_km, Actual: d.actual_distance_km }]
    : [];
  const energyRows = d
    ? [{ name: "Energy (battery %)", Planned: d.planned_energy_pct, Actual: d.actual_energy_pct }]
    : [];
  const pieRows = [
    { name: "Assigned", value: d?.assigned ?? 0, color: COLORS.ok },
    { name: "Unassigned", value: d?.unassigned ?? 0, color: COLORS.warn },
  ];

  return (
    <div className="flex flex-col gap-4">
      {/* ---- Header ---- */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Analytics{" "}
            {viewing ? (
              <span className="text-warn">(past run: {viewing})</span>
            ) : (
              simId && <span className="text-faint">({simId})</span>
            )}
          </h2>
          {d?.reason && (
            <p className="text-[11px] text-faint">
              Snapshot: {d.reason} {d.created_at ? `| ${d.created_at}` : ""}
            </p>
          )}
        </div>
        <button
          onClick={load}
          className="flex items-center gap-2 rounded-lg border border-accent/30 px-3 py-1.5 text-xs font-medium text-accent transition hover:bg-accent/10"
        >
          <RefreshCw size={13} />
          Show current run
        </button>
      </div>

      {/* ---- Message when there is nothing to show ---- */}
      {error && (
        <div className="rounded-lg border border-warn/30 bg-warn/10 px-4 py-3 text-sm text-warn">
          {error}
        </div>
      )}

      {d && (
        <>
          {/* ---- Main counters ---- */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <StatCard label="Total orders" value={d.total_orders} />
            <StatCard label="Assigned" value={d.assigned} tone="ok" />
            <StatCard label="Unassigned" value={d.unassigned} tone="warn" />
            <StatCard label="Delivered" value={d.completed_deliveries} tone="accent" />
            <StatCard label="Late deliveries" value={d.late_deliveries} tone="bad" />
            <StatCard
              label="Success rate"
              value={typeof d.assignment_success_rate === "number" ? d.assignment_success_rate * 100 : null}
              suffix="%"
              tone="violet"
            />
          </div>

          {/* ---- Charts (right under the counters) ---- */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
            <ChartBox title="Distance: planned vs actual">
              <BarsChart rows={distanceRows} actualColor={COLORS.accent} />
            </ChartBox>

            <ChartBox title="Energy: planned vs actual">
              <BarsChart rows={energyRows} actualColor={COLORS.warn} />
            </ChartBox>

            <ChartBox title="Orders: assigned vs unassigned">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieRows}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={52}
                    outerRadius={78}
                    paddingAngle={3}
                    stroke="none"
                  >
                    {pieRows.map((r) => (
                      <Cell key={r.name} fill={r.color} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend iconType="circle" iconSize={8} formatter={legendFormatter} />
                </PieChart>
              </ResponsiveContainer>
            </ChartBox>
          </div>

          {/* ---- Other numbers ---- */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard
              label="Avg delivery time"
              value={d.average_delivery_time}
              decimals={1}
              suffix=" min"
              tone="accent"
              hint="delivered_at minus release_time"
            />
            <StatCard label="CSP time" value={d.csp_execution_time_ms} suffix=" ms" tone="violet" />
            <StatCard label="Search nodes" value={d.expanded_nodes} tone="violet" />
            <StatCard
              label="Constraint violations"
              value={d.constraint_violations}
              tone={d.constraint_violations > 0 ? "bad" : "ok"}
              hint={d.search_completed ? "search completed" : "search limit reached"}
            />
          </div>

          {Array.isArray(d.violation_details) && d.violation_details.length > 0 && (
            <div className="rounded-lg border border-bad/30 bg-bad/10 p-3 text-xs text-bad">
              {d.violation_details.map((v, i) => (
                <p key={i}>{typeof v === "string" ? v : JSON.stringify(v)}</p>
              ))}
            </div>
          )}
        </>
      )}

      {/* ---- History ---- */}
      <div className="rounded-lg border border-edge bg-raised/50 p-4">
        <p className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-mute">
          <History size={14} className="text-accent" />
          Past simulations
        </p>
        {history.length === 0 ? (
          <p className="text-sm text-faint">No past runs yet.</p>
        ) : (
          <div className="overflow-auto">
            <table className="w-full text-left text-xs text-mute">
              <thead className="text-faint">
                <tr>
                  <th className="py-1 pr-3 font-medium">ID</th>
                  <th className="pr-3 font-medium">Created</th>
                  <th className="pr-3 font-medium">Status</th>
                  <th className="pr-3 font-medium">Time (min)</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.simulation_id} className="border-t border-edge">
                    <td className="py-2 pr-3 font-semibold text-ink">{h.simulation_id}</td>
                    <td className="pr-3">{h.created_at}</td>
                    <td className="pr-3">{h.status}</td>
                    <td className="pr-3">{typeof h.current_time === "number" ? h.current_time.toFixed(1) : "-"}</td>
                    <td>
                      {h.has_analytics ? (
                        <button
                          onClick={() => openPast(h.simulation_id)}
                          className="rounded-md border border-accent/30 px-2 py-1 text-accent hover:bg-accent/10"
                        >
                          View
                        </button>
                      ) : (
                        <span className="text-faint">no analytics</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}