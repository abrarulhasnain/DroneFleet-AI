import { useMemo, useState } from "react";
import { ShieldAlert } from "lucide-react";

// Edge kisi bhi shakal mein ho (["A","B"] ya {from,to}), dono ko pair bana lo
const toPair = (e) =>
  Array.isArray(e) ? [e[0], e[1]] : [e.from ?? e.a ?? e.source, e.to ?? e.b ?? e.target];

// Backend list de ya sirf ginti, dono ko dikhane layak bana do
function show(v) {
  if (Array.isArray(v)) return v.length === 0 ? "none" : v.map((x) => (typeof x === "object" ? JSON.stringify(x) : x)).join(", ");
  if (v === undefined || v === null) return "none";
  return String(v);
}

export default function BlockEdgePanel({ mapData, simId, busy, onBlock, result }) {
  const [choice, setChoice] = useState("");

  // Map ki asli edges ki list (jo pehle se block hain unhe hata do)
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
    <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/5 p-3">
      <p className="flex items-center gap-2 text-xs font-semibold text-red-300">
        <ShieldAlert size={14} />
        Block edge
      </p>
      <p className="mt-1 text-[11px] text-slate-500">
        Raaste par tala lagao. Chalti missions naya raasta dhoondengi.
      </p>

      <select
        value={choice}
        onChange={(e) => setChoice(e.target.value)}
        disabled={!simId || busy}
        className="mt-2 w-full rounded-lg border border-line bg-space px-2 py-1.5 text-xs text-slate-200 disabled:opacity-40"
      >
        <option value="">{simId ? "Edge chuno..." : "Pehle Initialize karo"}</option>
        {edges.map(([a, b]) => (
          <option key={a + b} value={`${a}|${b}`}>
            {a} - {b}
          </option>
        ))}
      </select>

      <button
        onClick={handleBlock}
        disabled={!choice || busy}
        className="mt-2 w-full rounded-lg border border-red-500/40 px-3 py-1.5 text-xs font-semibold text-red-300 transition hover:bg-red-500/10 disabled:cursor-not-allowed disabled:opacity-30"
      >
        Block this edge
      </button>

      {result && (
        <div className="mt-3 rounded-lg border border-line bg-space/60 p-2 text-[11px] text-slate-300">
          <p>Replanned: <span className="text-amber-300">{show(result.replanned_missions)}</span></p>
          <p>Failed: <span className="text-red-300">{show(result.failed_missions)}</span></p>
          <p>Stranded drones: <span className="text-red-300">{show(result.stranded_drones)}</span></p>
        </div>
      )}
    </div>
  );
}