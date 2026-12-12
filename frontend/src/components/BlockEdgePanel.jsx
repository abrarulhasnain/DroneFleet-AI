import { useMemo, useState } from "react";
import { ShieldAlert } from "lucide-react";

// An edge can be ["A","B"] or {from,to}; turn both into a pair
const toPair = (e) =>
  Array.isArray(e) ? [e[0], e[1]] : [e.from ?? e.a ?? e.source, e.to ?? e.b ?? e.target];

// The backend may send a list or just a count; show either one
function show(v) {
  if (Array.isArray(v))
    return v.length === 0 ? "none" : v.map((x) => (typeof x === "object" ? JSON.stringify(x) : x)).join(", ");
  if (v === undefined || v === null) return "none";
  return String(v);
}

export default function BlockEdgePanel({ mapData, simId, busy, onBlock, result }) {
  const [choice, setChoice] = useState("");

  // Real edges of the map (roads that are already blocked are removed)
  const edges = useMemo(() => {
    if (!mapData) return [];
    const blocked = new Set((mapData.blocked_edges || []).map((e) => toPair(e).slice().sort().join("|")));
    return (mapData.edges || [])
      .map(toPair)
      .filter(([a, b]) => !blocked.has([a, b].sort().join("|")));
  }, [mapData]);

  const handleBlock = () => {
    if (!choice) return;
    const [from, to] = choice.split("|");
    onBlock(from, to);
    setChoice("");
  };

  return (
    <div className="mt-4 rounded-lg border border-edge bg-raised/40 p-3">
      <p className="flex items-center gap-2 text-xs font-semibold text-ink">
        <ShieldAlert size={14} className="text-bad" />
        Block a road
      </p>
      <p className="mt-1 text-[11px] text-faint">
        Active missions will look for a new route.
      </p>

      <select
        value={choice}
        onChange={(e) => setChoice(e.target.value)}
        disabled={!simId || busy}
        className="mt-2 w-full rounded-lg border border-edge bg-canvas px-2 py-1.5 text-xs text-ink outline-none focus:border-accent/60 disabled:opacity-40"
      >
        <option value="">{simId ? "Choose a road..." : "Initialize first"}</option>
        {edges.map(([a, b]) => (
          <option key={a + b} value={`${a}|${b}`}>
            {a} - {b}
          </option>
        ))}
      </select>

      <button
        onClick={handleBlock}
        disabled={!choice || busy}
        className="mt-2 w-full rounded-lg border border-bad/30 px-3 py-1.5 text-xs font-semibold text-bad transition hover:bg-bad/10 disabled:cursor-not-allowed disabled:opacity-30"
      >
        Block this road
      </button>

      {result && (
        <div className="mt-3 space-y-0.5 rounded-lg border border-edge bg-canvas p-2.5 text-[11px] text-mute">
          <p>Replanned: <span className="text-warn">{show(result.replanned_missions)}</span></p>
          <p>Failed: <span className="text-bad">{show(result.failed_missions)}</span></p>
          <p>Stranded drones: <span className="text-bad">{show(result.stranded_drones)}</span></p>
        </div>
      )}
    </div>
  );
}