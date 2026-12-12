import { useMemo, useState } from "react";

// Tailwind needs full class names, so they are written out here
const PRIORITY_BAR = {
  critical: "bg-bad/80",
  urgent: "bg-warn/80",
  normal: "bg-accent/80",
};

const LABEL_W = 56; // width of the drone name column, in px

const num = (v, d = 1) => (typeof v === "number" ? v.toFixed(d) : "-");

export default function TimelinePage({ drones = [], orders = [], optimization, missions = [], currentTime = 0 }) {
  const [hover, setHover] = useState(null);

  const model = useMemo(() => {
    if (!optimization) return null;

    const assignments = optimization.assignments || [];
    const orderById = Object.fromEntries(orders.map((o) => [o.order_id, o]));
    const missionByOrder = Object.fromEntries(missions.map((m) => [m.order_id, m]));

    // One trip per assignment: out (departure -> arrival) and back (arrival -> end)
    const trips = assignments.map((a) => {
      const dep = a.departure_time;
      const arr = a.arrival_time;
      const end = typeof a.estimated_time === "number" ? dep + a.estimated_time : arr + (arr - dep);
      const order = orderById[a.order_id] || {};
      const mission = missionByOrder[a.order_id];
      return {
        orderId: a.order_id,
        droneId: a.drone_id,
        dep,
        arr,
        end,
        deadline: order.deadline,
        priority: order.priority || "normal",
        destination: order.destination,
        deliveredAt: mission?.delivered_at,
        lateByPlan: typeof order.deadline === "number" && arr > order.deadline,
      };
    });

    // Drone rows: all known drones, plus any drone that appears only in the plan
    const ids = new Set(drones.map((d) => d.drone_id));
    trips.forEach((t) => ids.add(t.droneId));
    const rows = [...ids].sort().map((id) => ({
      droneId: id,
      trips: trips.filter((t) => t.droneId === id).sort((x, y) => x.dep - y.dep),
    }));

    // Time axis goes up to the latest end, deadline or current time, rounded up to 10
    const latest = Math.max(
      10,
      currentTime || 0,
      ...trips.map((t) => t.end),
      ...trips.map((t) => (typeof t.deadline === "number" ? t.deadline : 0))
    );
    const axisMax = Math.ceil(latest / 10) * 10;
    const tickStep = axisMax <= 40 ? 5 : 10;
    const ticks = [];
    for (let t = 0; t <= axisMax; t += tickStep) ticks.push(t);

    return { rows, trips, axisMax, ticks, unassigned: (optimization.unassigned_orders || []).length };
  }, [optimization, orders, missions, drones, currentTime]);

  if (!model) {
    return (
      <div className="rounded-lg border border-edge bg-raised/50 px-4 py-6 text-center text-sm text-faint">
        Run Optimize first. The schedule of every drone will appear here.
      </div>
    );
  }

  const { rows, trips, axisMax, ticks, unassigned } = model;
  const pct = (t) => `${(t / axisMax) * 100}%`;
  const width = (from, to) => `${(Math.max(0, to - from) / axisMax) * 100}%`;
  const nowRatio = Math.min(1, (currentTime || 0) / axisMax);

  const h = hover;
  const lateText =
    h && typeof h.deadline === "number"
      ? h.arr <= h.deadline
        ? `on time (${num(h.deadline - h.arr)} min to spare)`
        : `late by ${num(h.arr - h.deadline)} min`
      : "";

  return (
    <div className="flex flex-col gap-4">
      {/* ---- Header ---- */}
      <div>
        <h2 className="text-base font-semibold text-ink">Drone schedule</h2>
        <p className="text-sm text-faint">
          {trips.length} planned trips on {rows.length} drones
          {unassigned > 0 ? `, ${unassigned} orders could not be assigned` : ""}. Time is in simulated minutes.
        </p>
      </div>

      {/* ---- Detail card (shows the trip under the mouse) ---- */}
      <div className="min-h-[52px] rounded-lg border border-edge bg-raised/50 px-4 py-2 text-xs text-mute">
        {h ? (
          <>
            <p className="text-sm font-semibold text-ink">
              {h.orderId} <span className="font-normal text-mute">on {h.droneId}</span>
              {h.destination ? <span className="font-normal text-mute"> to {h.destination}</span> : null}
            </p>
            <p className="mt-0.5">
              {h.priority} priority | departs {num(h.dep)} | arrives {num(h.arr)} | back at depot {num(h.end)} | deadline{" "}
              {num(h.deadline)} | <span className={h.lateByPlan ? "text-bad" : "text-ok"}>{lateText}</span>
              {typeof h.deliveredAt === "number" ? ` | delivered at ${num(h.deliveredAt)}` : ""}
            </p>
          </>
        ) : (
          <p className="pt-2 text-faint">Move the mouse over a bar to see the details of that trip.</p>
        )}
      </div>

      {/* ---- Chart ---- */}
      <div className="overflow-x-auto rounded-lg border border-edge bg-raised/30 p-3">
        <div className="relative min-w-[640px]">
          {/* Time axis */}
          <div className="flex">
            <div style={{ width: LABEL_W }} className="shrink-0" />
            <div className="relative h-6 flex-1">
              {ticks.map((t) => (
                <span
                  key={t}
                  className="absolute -translate-x-1/2 text-[10px] text-faint"
                  style={{ left: pct(t) }}
                >
                  {t}
                </span>
              ))}
            </div>
          </div>

          {/* One row per drone */}
          {rows.map((row) => (
            <div key={row.droneId} className="flex border-t border-edge">
              <div
                style={{ width: LABEL_W }}
                className="flex shrink-0 items-center text-xs font-semibold text-ink"
              >
                {row.droneId}
              </div>

              <div className="relative h-12 flex-1">
                {/* vertical grid lines */}
                {ticks.map((t) => (
                  <span
                    key={t}
                    className="absolute inset-y-0 w-px bg-edge/60"
                    style={{ left: pct(t) }}
                  />
                ))}

                {row.trips.map((t) => (
                  <div key={t.orderId} onMouseEnter={() => setHover(t)} onMouseLeave={() => setHover(null)}>
                    {/* outbound leg */}
                    <div
                      className={`absolute top-3 flex h-6 items-center overflow-hidden rounded-l-md px-1.5 text-[10px] font-semibold text-canvas ${
                        PRIORITY_BAR[t.priority] || PRIORITY_BAR.normal
                      } ${t.lateByPlan ? "ring-1 ring-bad" : ""}`}
                      style={{ left: pct(t.dep), width: width(t.dep, t.arr) }}
                    >
                      {t.orderId}
                    </div>

                    {/* return leg */}
                    <div
                      className="absolute top-3 h-6 rounded-r-md bg-faint/35"
                      style={{ left: pct(t.arr), width: width(t.arr, t.end) }}
                    />

                    {/* deadline marker */}
                    {typeof t.deadline === "number" && (
                      <span
                        className="absolute top-1 h-10 w-0.5 rounded bg-ink/70"
                        style={{ left: pct(t.deadline) }}
                      />
                    )}

                    {/* real delivery time (after the simulation has run) */}
                    {typeof t.deliveredAt === "number" && (
                      <span
                        className="absolute top-[18px] h-3 w-3 -translate-x-1/2 rounded-full border-2 border-canvas bg-ok"
                        style={{ left: pct(t.deliveredAt) }}
                      />
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}

          {/* "Now" line across all rows */}
          <div
            className="pointer-events-none absolute bottom-0 top-6 w-px bg-accent"
            style={{ left: `calc(${LABEL_W}px + (100% - ${LABEL_W}px) * ${nowRatio})` }}
          >
            <span className="absolute -top-5 -translate-x-1/2 rounded bg-accent px-1 text-[9px] font-semibold text-canvas">
              now
            </span>
          </div>
        </div>
      </div>

      {/* ---- Legend ---- */}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[11px] text-mute">
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-5 rounded bg-bad/80" />Critical</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-5 rounded bg-warn/80" />Urgent</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-5 rounded bg-accent/80" />Normal</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-5 rounded bg-faint/35" />Return trip</span>
        <span className="flex items-center gap-1.5"><span className="h-3.5 w-0.5 rounded bg-ink/70" />Deadline</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-ok" />Real delivery</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-5 rounded ring-1 ring-bad" />Planned late</span>
      </div>

      <p className="text-[11px] text-faint">
        This chart shows the plan made by the CSP. If a road is blocked during the run, routes change, but this plan is
        not recalculated, so the green dots can drift away from the bars.
      </p>
    </div>
  );
}