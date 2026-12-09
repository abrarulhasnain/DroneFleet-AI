import { useState } from "react";

// Tailwind ko poori class names chahiye, isliye yahan likhe hain
const PRIORITY_CLS = {
  critical: "bg-red-500/20 text-red-300",
  urgent: "bg-amber-500/20 text-amber-300",
  normal: "bg-slate-500/20 text-slate-300",
};

const STATUS_CLS = {
  delivered: "bg-emerald-500/20 text-emerald-300",
  in_transit: "bg-cyan-500/20 text-cyan-300",
  assigned: "bg-violet-500/20 text-violet-300",
  pending: "bg-slate-500/20 text-slate-300",
  unassigned: "bg-orange-500/20 text-orange-300",
  failed: "bg-red-500/20 text-red-300",
};

function Chip({ text, cls }) {
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${cls || "bg-slate-500/20 text-slate-300"}`}>
      {text}
    </span>
  );
}

const num = (v, d = 1) => (typeof v === "number" ? v.toFixed(d) : "-");

// ---------- Tab 1: Orders ----------
function OrdersTab({ orders }) {
  if (!orders.length) return <p className="text-sm text-slate-500">Orders load ho rahe hain...</p>;
  return (
    <div className="flex flex-col gap-2">
      {orders.map((o) => (
        <div key={o.order_id} className="rounded-xl border border-line bg-space/50 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold text-slate-100">{o.order_id}</span>
            <div className="flex gap-1">
              <Chip text={o.priority} cls={PRIORITY_CLS[o.priority]} />
              <Chip text={o.status} cls={STATUS_CLS[o.status]} />
            </div>
          </div>
          <p className="mt-1 text-xs text-slate-400">{o.description}</p>
          <p className="mt-1 text-[11px] text-slate-500">
            To {o.destination} | {o.weight_kg} kg | deadline {o.deadline} min
            {o.assigned_drone_id ? ` | ${o.assigned_drone_id}` : ""}
          </p>
          {o.unassigned_reason && (
            <p className="mt-1 text-[11px] text-orange-300">{o.unassigned_reason}</p>
          )}
        </div>
      ))}
    </div>
  );
}

// ---------- Tab 2: Assignments (optimization ka result) ----------
function AssignmentsTab({ optimization }) {
  if (!optimization)
    return <p className="text-sm text-slate-500">Pehle Optimize dabao, phir yahan result aayega.</p>;

  const assigned = optimization.assignments || [];
  const unassigned = optimization.unassigned_orders || [];

  return (
    <div className="flex flex-col gap-3">
      <div className="rounded-xl border border-line bg-space/50 p-3 text-[11px] text-slate-400">
        <p className="font-semibold text-slate-200">{optimization.algorithm}</p>
        <p>
          {num(optimization.execution_time_ms, 0)} ms | {optimization.expanded_nodes} nodes |{" "}
          {optimization.search_completed ? "search poori hui" : "search limit tak pahunchi"}
        </p>
      </div>

      <p className="text-xs font-semibold text-emerald-300">Assigned ({assigned.length})</p>
      {assigned.map((a) => (
        <div key={a.order_id} className="rounded-xl border border-line bg-space/50 p-3 text-xs">
          <div className="flex justify-between">
            <span className="font-semibold text-slate-100">{a.order_id}</span>
            <span className="text-cyan-300">{a.drone_id}</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            {(a.route || []).join(" > ")}
          </p>
          <p className="mt-1 text-[11px] text-slate-400">
            {num(a.distance)} km round trip | leaves {num(a.departure_time)} | arrives {num(a.arrival_time)} min
          </p>
        </div>
      ))}

      <p className="text-xs font-semibold text-orange-300">Unassigned ({unassigned.length})</p>
      {unassigned.map((u) => (
        <div key={u.order_id} className="rounded-xl border border-orange-500/30 bg-orange-500/5 p-3 text-xs">
          <span className="font-semibold text-slate-100">{u.order_id}</span>
          <p className="mt-1 text-[11px] text-orange-200">{u.reason}</p>
        </div>
      ))}
    </div>
  );
}

// ---------- Tab 3: Events (sabse naya upar) ----------
function eventTone(type = "") {
  const t = type.toLowerCase();
  if (t.includes("fail") || t.includes("strand")) return "border-red-500/40 bg-red-500/10 text-red-200";
  if (t.includes("late") || t.includes("block") || t.includes("replan"))
    return "border-amber-500/40 bg-amber-500/10 text-amber-200";
  return "border-line bg-space/50 text-slate-300";
}

function EventsTab({ events }) {
  if (!events.length) return <p className="text-sm text-slate-500">Abhi koi event nahi.</p>;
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

// ---------- Poora panel (tabs) ----------
export default function RightPanel({ orders = [], optimization, events = [] }) {
  const [tab, setTab] = useState("orders");

  const tabs = [
    { id: "orders", label: `Orders (${orders.length})` },
    { id: "assign", label: "Assignments" },
    { id: "events", label: `Events (${events.length})` },
  ];

  return (
    <div>
      <div className="mb-3 flex gap-1 rounded-xl bg-space/60 p-1">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`flex-1 rounded-lg px-2 py-1.5 text-[11px] font-semibold transition ${
              tab === t.id ? "bg-cyan-500/20 text-cyan-300" : "text-slate-500 hover:text-slate-300"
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