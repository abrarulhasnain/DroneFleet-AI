import { STATUS_STYLE } from "../constants";

// Battery ke hisaab se rang: hara, peela, laal
function batteryColor(b) {
  if (b > 50) return "bg-emerald-400";
  if (b > 30) return "bg-amber-400";
  return "bg-red-500";
}

export default function DronePanel({ drones = [], selectedId, onSelect }) {
  if (drones.length === 0) {
    return <p className="text-sm text-slate-500">Drones load ho rahe hain...</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      {drones.map((d) => {
        const st = STATUS_STYLE[d.status] || { color: "#94a3b8", label: d.status };
        const battery = Math.max(0, Math.min(100, Number(d.battery) || 0));
        const selected = d.drone_id === selectedId;

        // progress 0-1 ho ya 0-100, dono sambhal lete hain
        const progress =
          typeof d.progress === "number"
            ? Math.round(d.progress <= 1 ? d.progress * 100 : d.progress)
            : null;

        return (
          <button
            key={d.drone_id}
            onClick={() => onSelect?.(selected ? null : d.drone_id)}
            className={`rounded-xl border p-3 text-left transition ${
              selected
                ? "border-cyan-400/70 bg-cyan-500/10"
                : "border-line bg-space/50 hover:border-slate-500"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-semibold text-slate-100">{d.name || d.drone_id}</span>
              <span
                className="rounded-full px-2 py-0.5 text-[11px] font-semibold"
                style={{ background: st.color + "22", color: st.color }}
              >
                {st.label}
              </span>
            </div>

            {/* Battery bar */}
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                <span>Battery</span>
                <span>{battery.toFixed(0)}%</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full transition-all duration-700 ${batteryColor(battery)}`}
                  style={{ width: `${battery}%` }}
                />
              </div>
            </div>

            {/* Order aur progress */}
            <div className="mt-3 text-[11px] text-slate-400">
              Order:{" "}
              <span className="font-semibold text-slate-200">{d.assigned_order || "none"}</span>
            </div>
            {d.assigned_order && progress !== null && (
              <div className="mt-1 h-1 overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-cyan-400 transition-all duration-700"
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