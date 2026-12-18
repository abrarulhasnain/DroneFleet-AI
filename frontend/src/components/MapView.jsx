import { useMemo, useState } from "react";
import { COLORS, NODE_STYLE, STATUS_STYLE, ACTIVE_MISSION_STATES } from "../constants";

// Convert the backend map JSON into one simple shape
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

// A-B and B-A are the same road
const edgeKey = (a, b) => [a, b].sort().join("|");

export default function MapView({ mapData, drones = [], missions = [], selectedId, onSelectDrone, searchOverlay = null }) {
  const [hoverId, setHoverId] = useState(null);

  const map = useMemo(() => (mapData ? normalizeMap(mapData) : null), [mapData]);

  // Scale and offset so the whole map fits the panel (coordinates can be negative)
  const view = useMemo(() => {
    if (!map || map.nodes.length === 0) return null;
    const xs = map.nodes.map((n) => n.x);
    const ys = map.nodes.map((n) => -n.y); // flip y: the screen grows downwards
    const pad = 1.8;
    const minX = Math.min(...xs) - pad;
    const minY = Math.min(...ys) - pad;
    const w = Math.max(...xs) + pad - minX;
    const h = Math.max(...ys) + pad - minY;
    return { minX, minY, w, h };
  }, [map]);

  if (!mapData) return <p className="p-4 text-sm text-faint">Loading map...</p>;
  if (!map || !view) return <p className="p-4 text-sm text-bad">The map data could not be read.</p>;

  const byId = Object.fromEntries(map.nodes.map((n) => [n.id, n]));
  const blockedSet = new Set(map.blocked.map(([a, b]) => edgeKey(a, b)));
  const hovered = hoverId ? byId[hoverId] : null;

  // Routes of missions that are in the air (outbound route, or return route when returning)
  const routes = missions
    .filter((m) => ACTIVE_MISSION_STATES.includes(m.state ?? m.status))
    .map((m) => {
      const state = m.state ?? m.status;
      const ids = state === "returning" ? m.return_route : m.route;
      const pts = (ids || []).map((id) => byId[id]).filter(Boolean);
      return { key: m.mission_id ?? `${m.drone_id}-${m.order_id}`, droneId: m.drone_id, pts };
    })
    .filter((r) => r.pts.length > 1);

  return (
    <div className="flex h-full flex-col">
      {/* ---- Map area ---- */}
      <div className="relative min-h-0 flex-1">
        <svg
          className="h-full w-full"
          viewBox={`${view.minX} ${view.minY} ${view.w} ${view.h}`}
          preserveAspectRatio="xMidYMid meet"
        >
          <defs>
            {/* Quiet dot grid, one dot per km */}
            <pattern id="dots" width="1" height="1" patternUnits="userSpaceOnUse">
              <circle cx="0.5" cy="0.5" r="0.025" fill="#2a3340" />
            </pattern>
          </defs>

          <rect x={view.minX} y={view.minY} width={view.w} height={view.h} fill="url(#dots)" />

          {/* ---- Roads ---- */}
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
                stroke={blocked ? COLORS.bad : COLORS.road}
                strokeWidth={blocked ? 0.09 : 0.06}
                strokeDasharray={blocked ? "0.25 0.18" : undefined}
                strokeLinecap="round"
              />
            );
          })}

          {/* ---- Routes of active missions ---- */}
          {routes.map((r) => {
            const selected = r.droneId === selectedId;
            return (
              <polyline
                key={r.key}
                points={r.pts.map((p) => `${p.x},${-p.y}`).join(" ")}
                fill="none"
                stroke={selected ? COLORS.warn : COLORS.accent}
                strokeOpacity={selected ? 0.95 : 0.55}
                strokeWidth={selected ? 0.13 : 0.09}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            );
          })}

          {/* ---- Search exploration overlay (when "Show search" is active) ---- */}
          {searchOverlay && searchOverlay.finalPath?.length > 1 && (
            <polyline
              points={searchOverlay.finalPath
                .map((id) => byId[id])
                .filter(Boolean)
                .map((p) => `${p.x},${-p.y}`)
                .join(" ")}
              fill="none"
              stroke={COLORS.ok}
              strokeOpacity="0.9"
              strokeWidth="0.16"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* ---- Locations ---- */}
          {map.nodes.map((n) => {
            const style = NODE_STYLE[n.type] || { color: "#6b7686" };
            const isDepot = n.type === "depot";
            const isRestricted = n.type === "restricted";
            const isExplored = searchOverlay?.exploredNodes?.includes(n.id);
            const isActiveSearch = searchOverlay?.activeNode === n.id;
            return (
              <g key={n.id} onMouseEnter={() => setHoverId(n.id)} onMouseLeave={() => setHoverId(null)}>
                {(isExplored || isActiveSearch) && (
                  <circle
                    cx={n.x}
                    cy={-n.y}
                    r={isActiveSearch ? 0.68 : 0.52}
                    fill={isActiveSearch ? COLORS.warn : COLORS.accent}
                    fillOpacity={isActiveSearch ? 0.35 : 0.2}
                    stroke={isActiveSearch ? COLORS.warn : COLORS.accent}
                    strokeWidth="0.06"
                  />
                )}
                {isRestricted && (
                  <circle
                    cx={n.x}
                    cy={-n.y}
                    r="0.85"
                    fill={COLORS.bad}
                    fillOpacity="0.08"
                    stroke={COLORS.bad}
                    strokeOpacity="0.6"
                    strokeWidth="0.04"
                    strokeDasharray="0.2 0.15"
                  />
                )}
                {isDepot && (
                  <circle
                    cx={n.x}
                    cy={-n.y}
                    r="0.7"
                    fill="none"
                    stroke={COLORS.accent}
                    strokeOpacity="0.45"
                    strokeWidth="0.04"
                  />
                )}
                <circle
                  cx={n.x}
                  cy={-n.y}
                  r={isDepot ? 0.34 : 0.26}
                  fill={style.color}
                  stroke={COLORS.canvas}
                  strokeWidth="0.06"
                />
                {/* Larger invisible circle makes hovering easier */}
                <circle cx={n.x} cy={-n.y} r="0.7" fill="transparent" style={{ cursor: "default" }} />
                <text
                  x={n.x}
                  y={-n.y + 0.82}
                  textAnchor="middle"
                  fontSize="0.36"
                  fill={COLORS.label}
                >
                  {n.id}
                </text>
              </g>
            );
          })}

          {/* ---- Drones (drawn last, so they sit on top) ---- */}
          {drones.map((d, i) => {
            const pos = d.current_position;
            if (!Array.isArray(pos)) return null;
            const st = STATUS_STYLE[d.status] || { color: "#6b7686" };
            const selected = d.drone_id === selectedId;
            // At the depot all drones share one spot, so spread them slightly
            const offset = (i - (drones.length - 1) / 2) * 0.32;
            return (
              <g
                key={d.drone_id}
                onClick={() => onSelectDrone?.(selected ? null : d.drone_id)}
                style={{
                  transform: `translate(${pos[0] + offset}px, ${-pos[1]}px)`,
                  transition: "transform 1s linear", // glide smoothly between polls
                  cursor: "pointer",
                }}
              >
                {selected && (
                  <circle r="0.62" fill="none" stroke={st.color} strokeWidth="0.05" strokeDasharray="0.14 0.1" />
                )}
                <circle r="0.3" fill={st.color} stroke={COLORS.canvas} strokeWidth="0.07" />
                <circle r="0.11" fill={COLORS.canvas} />
                <text
                  y="-0.52"
                  textAnchor="middle"
                  fontSize="0.34"
                  fontWeight="600"
                  fill={COLORS.ink}
                >
                  {d.drone_id}
                </text>
              </g>
            );
          })}
        </svg>

        {/* ---- Hover card ---- */}
        {hovered && (
          <div className="pointer-events-none absolute right-3 top-3 rounded-lg border border-edge bg-raised px-3 py-2 text-xs shadow-lg">
            <p className="font-semibold text-ink">{hovered.id}</p>
            <p className="text-mute">{NODE_STYLE[hovered.type]?.label || hovered.type}</p>
            <p className="text-faint">
              x {hovered.x} km, y {hovered.y} km
            </p>
          </div>
        )}
      </div>

      {/* ---- Legend strip under the map ---- */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-edge px-4 py-2 text-[11px] text-mute">
        {Object.entries(NODE_STYLE).map(([type, s]) => (
          <span key={type} className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
        <span className="flex items-center gap-1.5">
          <span className="h-0 w-4 border-t-2 border-dashed border-bad" />
          Blocked road
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-0.5 w-4 rounded bg-accent/60" />
          Active route
        </span>
      </div>
    </div>
  );
}