// Tailwind needs full class names, so each tone is written out
const TONE = {
  ink: "text-ink",
  ok: "text-ok",
  warn: "text-warn",
  bad: "text-bad",
  accent: "text-accent",
};

function Kpi({ label, value, hint, tone = "ink" }) {
  return (
    <div className="flex-1 rounded-xl border border-edge bg-surface px-4 py-2.5">
      <p className="text-[10px] font-medium uppercase tracking-wider text-faint">{label}</p>
      <p className={`mt-0.5 font-mono text-xl font-semibold ${TONE[tone]}`}>{value}</p>
      {hint && <p className="text-[11px] text-faint">{hint}</p>}
    </div>
  );
}

// The backend can send late_deliveries as a list or as a number
const countOf = (v) => (Array.isArray(v) ? v.length : typeof v === "number" ? v : 0);

export default function KpiStrip({ drones = [], orders = [], sim, optimization }) {
  const delivered = orders.filter((o) => o.status === "delivered").length;
  const totalOrders = orders.length;

  // Assigned count comes from the optimization result once it exists
  const assigned = optimization
    ? (optimization.assignments || []).length
    : orders.filter((o) => !["pending", "unassigned"].includes(o.status)).length;
  const unassigned = optimization
    ? (optimization.unassigned_orders || []).length
    : orders.filter((o) => o.status === "unassigned").length;

  const late = countOf(sim?.late_deliveries);
  const flying = drones.filter((d) => ["delivering", "returning"].includes(d.status)).length;
  const avgBattery = drones.length
    ? drones.reduce((sum, d) => sum + (Number(d.battery) || 0), 0) / drones.length
    : 0;

  return (
    <div className="flex flex-wrap gap-3">
      <Kpi label="Delivered" value={`${delivered} / ${assigned || totalOrders}`} hint="of assigned orders" tone="ok" />
      <Kpi label="Unassigned" value={unassigned} hint="no feasible drone" tone={unassigned > 0 ? "warn" : "ink"} />
      <Kpi label="Late deliveries" value={late} hint="after deadline" tone={late > 0 ? "bad" : "ink"} />
      <Kpi label="Drones in flight" value={`${flying} / ${drones.length}`} hint="delivering or returning" tone="accent" />
      <Kpi label="Average battery" value={`${avgBattery.toFixed(0)}%`} hint="across the fleet" tone={avgBattery < 30 ? "bad" : "ink"} />
    </div>
  );
}