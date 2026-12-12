import { STATUS_STYLE } from "../constants";

// Battery bar color by level
function batteryColor(b) {
  if (b > 50) return "bg-ok";
  if (b > 30) return "bg-warn";
  return "bg-bad";
}

export default function DronePanel({ drones = [], selectedId, onSelect }) {
  if (drones.length === 0) {
    return <p className="text-sm text-faint">Loading drones...</p>;
  }

  return (
    <div className="flex flex-col gap-2.5">
      {drones.map((d) => {
        const st = STATUS_STYLE[d.status] || { color: "#6b7686", label: d.status };
        const battery = Math.max(0, Math.min(100, Number(d.battery) || 0));
        const selected = d.drone_id === selectedId;

        // progress can be 0-1 or 0-100, handle both
        const progress =
          typeof d.progress === "number"
            ? Math.round(d.progress <= 1 ? d.progress * 100 : d.progress)
            : null;

        return (
          <button
            key={d.drone_id}
            onClick={() => onSelect?.(selected ? null : d.drone_id)}
            className={`rounded-lg border p-3 text-left transition ${
              selected
                ? "border-accent/60 bg-accent/10"
                : "border-edge bg-raised/50 hover:border-faint"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-ink">{d.name || d.drone_id}</span>
              <span
                className="flex items-center gap-1.5 text-[11px] font-medium"
                style={{ color: st.color }}
              >
                <span className="h-1.5 w-1.5 rounded-full" style={{ background: st.color }} />
                {st.label}
              </span>
            </div>

            {/* Battery bar */}
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-[11px] text-mute">
                <span>Battery</span>
                <span className="font-mono text-ink">{battery.toFixed(0)}%</span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-canvas">
                <div
                  className={`h-full rounded-full transition-all duration-700 ${batteryColor(battery)}`}
                  style={{ width: `${battery}%` }}
                />
              </div>
            </div>

            {/* Current order and progress */}
            <div className="mt-3 flex items-center justify-between text-[11px] text-mute">
              <span>Order</span>
              <span className="font-medium text-ink">{d.assigned_order || "none"}</span>
            </div>
            {d.assigned_order && progress !== null && (
              <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-canvas">
                <div
                  className="h-full rounded-full bg-accent transition-all duration-700"
                  style={{ width: `${progress}%` }}
                />
              </div>
            )}
          </button>
        );
      })}
    </div>
  );
}