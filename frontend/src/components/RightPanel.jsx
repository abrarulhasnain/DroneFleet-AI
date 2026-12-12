import { useState } from "react";

// Tailwind needs full class names, so they are written out here
const PRIORITY_CLS = {
  critical: "bg-bad/15 text-bad",
  urgent: "bg-warn/15 text-warn",
  normal: "bg-faint/20 text-mute",
};

const STATUS_CLS = {
  delivered: "bg-ok/15 text-ok",
  in_transit: "bg-accent/15 text-accent",
  assigned: "bg-violet/15 text-violet",
  pending: "bg-faint/20 text-mute",
  unassigned: "bg-warn/15 text-warn",
  failed: "bg-bad/15 text-bad",
};

function Chip({ text, cls }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${cls || "bg-faint/20 text-mute"}`}>
      {text}
    </span>
  );
}

const num = (v, d = 1) => (typeof v === "number" ? v.toFixed(d) : "-");

// ---------- Tab 1: Orders ----------
function OrdersTab({ orders }) {
  if (!orders.length) return <p className="text-sm text-faint">Loading orders...</p>;
  return (
    <div className="flex flex-col gap-2">
      {orders.map((o) => (
        <div key={o.order_id} className="rounded-lg border border-edge bg-raised/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-ink">{o.order_id}</span>
            <div className="flex gap-1">
              <Chip text={o.priority} cls={PRIORITY_CLS[o.priority]} />
              <Chip text={o.status} cls={STATUS_CLS[o.status]} />
            </div>
          </div>
          <p className="mt-1 text-xs text-mute">{o.description}</p>
          <p className="mt-1 text-[11px] text-faint">
            To {o.destination} | {o.weight_kg} kg | deadline {o.deadline} min
            {o.assigned_drone_id ? ` | ${o.assigned_drone_id}` : ""}
          </p>
          {o.unassigned_reason && (
            <p className="mt-1.5 text-[11px] text-warn">{o.unassigned_reason}</p>
          )}
        </div>
      ))}
    </div>
  );
}

// ---------- Tab 2: Assignments (optimization result) ----------
function AssignmentsTab({ optimization }) {
  if (!optimization)
    return <p className="text-sm text-faint">Run Optimize first, and the result will appear here.</p>;

  const assigned = optimization.assignments || [];
  const unassigned = optimization.unassigned_orders || [];

  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-lg border border-edge bg-raised/50 p-3 text-[11px] text-mute">
        <p className="font-semibold text-ink">{optimization.algorithm}</p>
        <p className="mt-0.5">
          {num(optimization.execution_time_ms, 0)} ms | {optimization.expanded_nodes} search nodes |{" "}
          {optimization.search_completed ? "search completed" : "search limit reached"}
        </p>
      </div>

      <p className="text-xs font-semibold text-ok">Assigned ({assigned.length})</p>
      {assigned.map((a) => (
        <div key={a.order_id} className="rounded-lg border border-edge bg-raised/50 p-3 text-xs">
          <div className="flex justify-between">
            <span className="font-semibold text-ink">{a.order_id}</span>
            <span className="text-accent">{a.drone_id}</span>
          </div>
          <p className="mt-1 text-[11px] text-faint">{(a.route || []).join(" > ")}</p>
          <p className="mt-1 text-[11px] text-mute">
            {num(a.distance)} km round trip | departs {num(a.departure_time)} | arrives {num(a.arrival_time)} min
          </p>
        </div>
      ))}

      <p className="text-xs font-semibold text-warn">Unassigned ({unassigned.length})</p>
      {unassigned.map((u) => (
        <div key={u.order_id} className="rounded-lg border border-warn/25 bg-warn/5 p-3 text-xs">
          <span className="font-semibold text-ink">{u.order_id}</span>
          <p className="mt-1 text-[11px] text-warn">{u.reason}</p>
        </div>
      ))}
    </div>
  );
}

// ---------- Tab 3: Events (newest first) ----------
function eventTone(type = "") {
  const t = type.toLowerCase();
  if (t.includes("fail") || t.includes("strand")) return "border-bad/30 bg-bad/10 text-bad";
  if (t.includes("late") || t.includes("block") || t.includes("replan"))
    return "border-warn/30 bg-warn/10 text-warn";
  return "border-edge bg-raised/50 text-mute";
}

function EventsTab({ events }) {
  if (!events.length) return <p className="text-sm text-faint">No events yet.</p>;
  const newestFirst = [...events].reverse();
  return (
    <div className="flex flex-col gap-1.5">
      {newestFirst.map((e, i) => (
        <div key={i} className={`rounded-lg border px-3 py-2 text-[11px] ${eventTone(e.type)}`}>
          <div className="flex justify-between text-[10px] opacity-70">
            <span>{e.type}</span>
            <span>t = {num(e.time)} min</span>
          </div>
          <p className="mt-0.5">{e.message}</p>
        </div>
      ))}
    </div>
  );
}

// ---------- The panel with tabs ----------
export default function RightPanel({ orders = [], optimization, events = [] }) {
  const [tab, setTab] = useState("orders");

  const tabs = [
    { id: "orders", label: `Orders (${orders.length})` },
    { id: "assign", label: "Assignments" },
    { id: "events", label: `Events (${events.length})` },
  ];

  return (
    <div>
      <div className="mb-3 flex gap-1 rounded-lg bg-canvas p-1">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`flex-1 rounded-md px-2 py-1.5 text-[11px] font-medium transition ${
              tab === t.id ? "bg-accent/15 text-accent" : "text-faint hover:text-mute"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "orders" && <OrdersTab orders={orders} />}
      {tab === "assign" && <AssignmentsTab optimization={optimization} />}
      {tab === "events" && <EventsTab events={events} />}
    </div>
  );
}