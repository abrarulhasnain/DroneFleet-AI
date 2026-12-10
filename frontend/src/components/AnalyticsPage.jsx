import { useCallback, useEffect, useRef, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Legend, CartesianGrid,
  PieChart, Pie, Cell, ResponsiveContainer,
} from "recharts";
import { RefreshCw, History } from "lucide-react";
import { getAnalytics, getSimulations, getSimulationAnalytics } from "../api";

// ---------- Number jo 0 se ginti karte hue badhta hai ----------
function AnimatedNumber({ value, decimals = 0, suffix = "" }) {
  const [shown, setShown] = useState(0);
  const prev = useRef(0);

  useEffect(() => {
    if (typeof value !== "number") return;
    const from = prev.current;
    const t0 = performance.now();
    let raf;
    const tick = (now) => {
      const p = Math.min((now - t0) / 600, 1); // 0.6 second ka animation
      setShown(from + (value - from) * p);
      if (p < 1) raf = requestAnimationFrame(tick);
      else prev.current = value;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);

  // Backend null de (jaise average_delivery_time) to N/A dikhao
  if (typeof value !== "number") return <span>N/A</span>;
  return <span>{shown.toFixed(decimals)}{suffix}</span>;
}

// ---------- Chhota card ----------
const TONE = {
  cyan: "text-cyan-300",
  green: "text-emerald-300",
  amber: "text-amber-300",
  red: "text-red-300",
  violet: "text-violet-300",
  slate: "text-slate-200",
};

function StatCard({ label, value, decimals = 0, suffix = "", tone = "cyan", hint }) {
  return (
    <div className="rounded-xl border border-line bg-space/60 p-4">
      <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
      <p className={`mt-1 font-mono text-3xl font-bold ${TONE[tone]}`}>
        <AnimatedNumber value={value} decimals={decimals} suffix={suffix} />
      </p>
      {hint && <p className="mt-1 text-[11px] text-slate-500">{hint}</p>}
    </div>
  );
}

function ChartBox({ title, children }) {
  return (
    <div className="rounded-xl border border-line bg-space/60 p-4">
      <p className="mb-3 text-sm font-semibold text-slate-300">{title}</p>
      <div className="h-64">{children}</div>
    </div>
  );
}

const tooltipStyle = {
  background: "#0c1322",
  border: "1px solid #1b2842",
  borderRadius: 8,
  color: "#e2e8f0",
};

export default function AnalyticsPage({ simId, phase }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [history, setHistory] = useState([]);
  const [viewing, setViewing] = useState(null); // purani run ka naam, agar dekh rahe hon

  // Abhi wali simulation ke analytics
  const load = useCallback(async () => {
    setViewing(null);
    if (!simId) {
      setData(null);
      setError("Pehle Initialize aur Optimize karo, phir analytics aayenge.");
      return;
    }
    try {
      const res = await getAnalytics(simId);
      setData(res);
      setError("");
    } catch (e) {
      setData(null);
      setError(e.message); // jaise 409: optimization abhi nahi hui
    }
  }, [simId]);

  const loadHistory = useCallback(() => {
    getSimulations()
      .then((res) => setHistory(Array.isArray(res) ? res : res.simulations || []))
      .catch(() => setHistory([]));
  }, []);

  // Page khulne par aur simId badalne par load karo
  useEffect(() => {
    load();
    loadHistory();
  }, [load, loadHistory]);

  // Simulation chal rahi ho to har 2 second mein numbers taza karo
  useEffect(() => {
    if (phase !== "running" || viewing) return;
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [phase, viewing, load]);

  // History se purani run kholo
  const openPast = async (id) => {
    try {
      const res = await getSimulationAnalytics(id);
      setData(res.analytics ?? res.snapshot ?? res); // snapshot kisi bhi shakal mein ho
      setViewing(id);
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  const d = data;
  const assigned = d?.assigned ?? 0;
  const unassigned = d?.unassigned ?? 0;

  const distanceRows = d
    ? [{ name: "Distance (km)", Planned: d.planned_distance_km, Actual: d.actual_distance_km }]
    : [];
  const energyRows = d
    ? [{ name: "Energy (battery %)", Planned: d.planned_energy_pct, Actual: d.actual_energy_pct }]
    : [];
  const pieRows = [
    { name: "Assigned", value: assigned, color: "#34d399" },
    { name: "Unassigned", value: unassigned, color: "#fb923c" },
  ];

  return (
    <div className="flex flex-col gap-4">
      {/* ---- Upar ki patti ---- */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-100">
            Analytics {viewing ? <span className="text-amber-300">(purani run: {viewing})</span> : simId && <span className="text-slate-500">({simId})</span>}
          </h2>
          {d?.reason && (
            <p className="text-[11px] text-slate-500">
              Snapshot: {d.reason} {d.created_at ? `| ${d.created_at}` : ""}
            </p>
          )}
        </div>
        <button
          onClick={load}
          className="flex items-center gap-2 rounded-xl border border-cyan-500/40 px-3 py-2 text-sm text-cyan-300 transition hover:bg-cyan-500/10"
        >
          <RefreshCw size={15} />
          Current run dekho
        </button>
      </div>

      {/* ---- Error / khali haalat ---- */}
      {error && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          {error}
        </div>
      )}

      {d && (
        <>
          {/* ---- Counter cards ---- */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <StatCard label="Total orders" value={d.total_orders} tone="slate" />
            <StatCard label="Assigned" value={d.assigned} tone="green" />
            <StatCard label="Unassigned" value={d.unassigned} tone="amber" />
            <StatCard label="Delivered" value={d.completed_deliveries} tone="cyan" />
            <StatCard label="Late deliveries" value={d.late_deliveries} tone="red" />
            <StatCard
              label="Success rate"
              value={typeof d.assignment_success_rate === "number" ? d.assignment_success_rate * 100 : null}
              decimals={0}
              suffix="%"
              tone="violet"
            />
          </div>

          {/* ---- Charts ---- */}
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-3">
            <ChartBox title="Planned vs Actual distance (km)">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={distanceRows}>
                  <CartesianGrid stroke="#1b2842" strokeDasharray="3 3" />
                  <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Bar dataKey="Planned" fill="#a78bfa" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Actual" fill="#22d3ee" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartBox>

            <ChartBox title="Planned vs Actual energy (battery %)">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={energyRows}>
                  <CartesianGrid stroke="#1b2842" strokeDasharray="3 3" />
                  <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                  <Bar dataKey="Planned" fill="#a78bfa" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Actual" fill="#fbbf24" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartBox>

            <ChartBox title="Assigned vs Unassigned orders">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={pieRows} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={3}>
                    {pieRows.map((r) => (
                      <Cell key={r.name} fill={r.color} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </ChartBox>
          </div>

          {/* ---- Baaki numbers ---- */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard
              label="Avg delivery time"
              value={d.average_delivery_time}
              decimals={1}
              suffix=" min"
              tone="cyan"
              hint="delivered_at - release_time"
            />
            <StatCard label="CSP time" value={d.csp_execution_time_ms} decimals={0} suffix=" ms" tone="violet" />
            <StatCard label="Search nodes" value={d.expanded_nodes} tone="violet" />
            <StatCard
              label="Constraint violations"
              value={d.constraint_violations}
              tone={d.constraint_violations > 0 ? "red" : "green"}
              hint={d.search_completed ? "search poori hui" : "search limit tak pahunchi"}
            />
          </div>

          {Array.isArray(d.violation_details) && d.violation_details.length > 0 && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-200">
              {d.violation_details.map((v, i) => (
                <p key={i}>{typeof v === "string" ? v : JSON.stringify(v)}</p>
              ))}
            </div>
          )}
        </>
      )}

      {/* ---- History ---- */}
      <div className="rounded-xl border border-line bg-space/60 p-4">
        <p className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-300">
          <History size={15} className="text-glow" />
          Purani simulations
        </p>
        {history.length === 0 ? (
          <p className="text-sm text-slate-500">Abhi koi purani run nahi.</p>
        ) : (
          <div className="overflow-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="text-slate-500">
                <tr>
                  <th className="py-1 pr-3">ID</th>
                  <th className="pr-3">Created</th>
                  <th className="pr-3">Status</th>
                  <th className="pr-3">Time (min)</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.simulation_id} className="border-t border-line">
                    <td className="py-2 pr-3 font-semibold text-slate-100">{h.simulation_id}</td>
                    <td className="pr-3">{h.created_at}</td>
                    <td className="pr-3">{h.status}</td>
                    <td className="pr-3">{typeof h.current_time === "number" ? h.current_time.toFixed(1) : "-"}</td>
                    <td>
                      {h.has_analytics ? (
                        <button
                          onClick={() => openPast(h.simulation_id)}
                          className="rounded-lg border border-cyan-500/40 px-2 py-1 text-cyan-300 hover:bg-cyan-500/10"
                        >
                          Dekho
                        </button>
                      ) : (
                        <span className="text-slate-600">no analytics</span>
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