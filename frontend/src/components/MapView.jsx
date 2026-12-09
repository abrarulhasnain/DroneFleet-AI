import { useMemo, useState } from "react";

// Har node type ka rang aur naam (legend mein bhi yehi use hota hai)
const TYPE_STYLE = {
  depot: { color: "#22d3ee", label: "Depot" },
  waypoint: { color: "#64748b", label: "Waypoint" },
  hospital: { color: "#f43f5e", label: "Hospital" },
  clinic: { color: "#a78bfa", label: "Clinic" },
  emergency_center: { color: "#fb923c", label: "Emergency center" },
  rural_health_center: { color: "#34d399", label: "Rural health center" },
  restricted: { color: "#ef4444", label: "Restricted zone" },
};

// Backend ka JSON ko ek jaisi shakal mein badalte hain
function normalizeMap(raw) {
  const nodes = Array.isArray(raw.nodes)
    ? raw.nodes.map((n) => ({ id: n.id ?? n.node_id, x: n.x, y: n.y, type: n.type }))
    : Object.entries(raw.nodes || {}).map(([id, n]) => ({
        id,
        x: n.x,
        y: n.y,
        type: n.type,
      }));

  const toPair = (e) =>
    Array.isArray(e) ? [e[0], e[1]] : [e.from ?? e.a ?? e.source, e.to ?? e.b ?? e.target];

  return {
    nodes,
    edges: (raw.edges || []).map(toPair),
    blocked: (raw.blocked_edges || []).map(toPair),
  };
}

// A-B aur B-A ko ek hi edge samajhne ke liye
const edgeKey = (a, b) => [a, b].sort().join("|");

export default function MapView({ mapData }) {
  const [hoverId, setHoverId] = useState(null);

  const map = useMemo(() => (mapData ? normalizeMap(mapData) : null), [mapData]);

  // Map ko screen mein fit karne ka hisaab (scale aur offset)
  const view = useMemo(() => {
    if (!map || map.nodes.length === 0) return null;
    const xs = map.nodes.map((n) => n.x);
    const ys = map.nodes.map((n) => -n.y); // y ulta: screen par neeche badhta hai
    const pad = 2;
    const minX = Math.min(...xs) - pad;
    const minY = Math.min(...ys) - pad;
    const w = Math.max(...xs) + pad - minX;
    const h = Math.max(...ys) + pad - minY;
    return { minX, minY, w, h };
  }, [map]);

  if (!mapData) return <p className="text-sm text-slate-500">Map load ho raha hai...</p>;
  if (!map || !view) return <p className="text-sm text-red-400">Map ka data samajh nahi aaya.</p>;

  const byId = Object.fromEntries(map.nodes.map((n) => [n.id, n]));
  const blockedSet = new Set(map.blocked.map(([a, b]) => edgeKey(a, b)));
  const hovered = hoverId ? byId[hoverId] : null;

  return (
    <div className="relative h-full min-h-[420px]">
      <svg
        className="absolute inset-0 h-full w-full"
        viewBox={`${view.minX} ${view.minY} ${view.w} ${view.h}`}
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          <pattern id="grid" width="1" height="1" patternUnits="userSpaceOnUse">
            <path d="M1 0H0V1" fill="none" stroke="#1b2842" strokeWidth="0.03" />
          </pattern>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="0.12" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        <rect x={view.minX} y={view.minY} width={view.w} height={view.h} fill="url(#grid)" />

        {/* ---- Edges (raaste) ---- */}
        {map.edges.map(([a, b]) => {
          const p = byId[a];
          const q = byId[b];
          if (!p || !q) return null;
          const blocked = blockedSet.has(edgeKey(a, b));
          return (
            <line
              key={edgeKey(a, b)}
              x1={p.x}
              y1={-p.y}
              x2={q.x}
              y2={-q.y}
              stroke={blocked ? "#ef4444" : "#22d3ee"}
              strokeOpacity={blocked ? 1 : 0.35}
              strokeWidth={blocked ? 0.12 : 0.07}
              strokeDasharray={blocked ? "0.3 0.2" : undefined}
              filter="url(#glow)"
            >
              {blocked && (
                <animate attributeName="opacity" values="1;0.3;1" dur="1.2s" repeatCount="indefinite" />
              )}
            </line>
          );
        })}

        {/* ---- Nodes (jagahein) ---- */}
        {map.nodes.map((n) => {
          const style = TYPE_STYLE[n.type] || { color: "#94a3b8" };
          const isDepot = n.type === "depot";
          const isRestricted = n.type === "restricted";
          return (
            <g key={n.id} onMouseEnter={() => setHoverId(n.id)} onMouseLeave={() => setHoverId(null)}>
              {isRestricted && (
                <circle cx={n.x} cy={-n.y} r="0.8" fill="#ef4444" fillOpacity="0.12" stroke="#ef4444" strokeWidth="0.05" strokeDasharray="0.2 0.15" />
              )}
              {isDepot && (
                <circle cx={n.x} cy={-n.y} r="0.5" fill="none" stroke={style.color} strokeWidth="0.05">
                  <animate attributeName="r" values="0.5;1;0.5" dur="2s" repeatCount="indefinite" />
                  <animate attributeName="opacity" values="0.9;0;0.9" dur="2s" repeatCount="indefinite" />
                </circle>
              )}
              <circle cx={n.x} cy={-n.y} r={isDepot ? 0.45 : 0.32} fill={style.color} filter="url(#glow)" />
              <circle cx={n.x} cy={-n.y} r="0.7" fill="transparent" style={{ cursor: "pointer" }} />
              <text x={n.x} y={-n.y + 0.95} textAnchor="middle" fontSize="0.42" fill="#cbd5e1">
                {n.id}
              </text>
            </g>
          );
        })}
      </svg>

      {/* ---- Hover tooltip ---- */}
      {hovered && (
        <div className="pointer-events-none absolute right-3 top-3 rounded-xl border border-line bg-space/90 px-3 py-2 text-xs">
          <p className="font-semibold text-slate-100">{hovered.id}</p>
          <p className="text-slate-400">{TYPE_STYLE[hovered.type]?.label || hovered.type}</p>
          <p className="text-slate-500">
            x: {hovered.x} km, y: {hovered.y} km
          </p>
        </div>
      )}

      {/* ---- Legend ---- */}
      <div className="absolute bottom-3 left-3 rounded-xl border border-line bg-space/80 px-3 py-2 text-[11px] text-slate-300">
        {Object.entries(TYPE_STYLE).map(([type, s]) => (
          <div key={type} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: s.color }} />
            {s.label}
          </div>
        ))}
        <div className="mt-1 flex items-center gap-2">
          <span className="h-0.5 w-4 bg-red-500" />
          Blocked edge
        </div>
      </div>
    </div>
  );
}