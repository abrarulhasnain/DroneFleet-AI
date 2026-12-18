import { useEffect, useMemo, useState } from "react";
import { Eye, EyeOff, Route } from "lucide-react";
import { compareSearch } from "../api";

const ALGORITHMS = [
  { id: "bfs", label: "BFS" },
  { id: "dfs", label: "DFS" },
  { id: "iddfs", label: "IDDFS" },
  { id: "ucs", label: "UCS" },
  { id: "astar", label: "A*" },
];

export default function AlgorithmBar({
  mapData,
  algorithm,
  busy,
  onChangeAlgorithm,
  onOverlayChange,
}) {
  const nodeIds = useMemo(() => {
    if (!mapData?.nodes) return [];
    const entries = Array.isArray(mapData.nodes)
      ? mapData.nodes.map((n) => n.id ?? n.node_id)
      : Object.keys(mapData.nodes);
    return entries;
  }, [mapData]);

  const [startNode, setStartNode] = useState("DEPOT");
  const [goalNode, setGoalNode] = useState("HOSP_1");
  const [compareResults, setCompareResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showSearch, setShowSearch] = useState(false);

  // Keep start/goal valid if mapData loads asynchronously.
  useEffect(() => {
    if (nodeIds.length === 0) return;
    if (!nodeIds.includes(startNode)) setStartNode(nodeIds[0]);
    if (!nodeIds.includes(goalNode)) {
      setGoalNode(nodeIds.find((id) => id !== startNode) || nodeIds[0]);
    }
  }, [nodeIds, startNode, goalNode]);

  // Fetch search comparison stats whenever start or goal changes.
  useEffect(() => {
    if (!startNode || !goalNode) return;
    let cancelled = false;
    setLoading(true);
    setError("");
    compareSearch(startNode, goalNode)
      .then((data) => {
        if (!cancelled) setCompareResults(data.results || []);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message || "Failed to load search stats");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [startNode, goalNode]);

  const selectedStats = useMemo(
    () => compareResults.find((r) => r.algorithm === algorithm) || null,
    [compareResults, algorithm]
  );

  // Animate explored_order on the map when "Show search" is toggled on.
  useEffect(() => {
    if (!showSearch || !selectedStats) {
      onOverlayChange?.(null);
      return;
    }

    const order = selectedStats.explored_order || [];
    const finalRoute = selectedStats.route || [];
    if (order.length === 0) {
      onOverlayChange?.({ exploredNodes: [], activeNode: null, finalPath: finalRoute });
      return;
    }

    let step = 0;
    onOverlayChange?.({
      exploredNodes: [order[0]],
      activeNode: order[0],
      finalPath: order.length === 1 ? finalRoute : [],
    });

    const timer = setInterval(() => {
      step += 1;
      if (step < order.length) {
        onOverlayChange?.({
          exploredNodes: order.slice(0, step + 1),
          activeNode: order[step],
          finalPath: [],
        });
      } else {
        onOverlayChange?.({
          exploredNodes: order,
          activeNode: null,
          finalPath: finalRoute,
        });
        clearInterval(timer);
      }
    }, 320);

    return () => clearInterval(timer);
  }, [showSearch, selectedStats, onOverlayChange]);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-edge bg-surface px-4 py-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex items-center gap-1.5 font-semibold uppercase tracking-wider text-mute">
          <Route size={14} className="text-accent" />
          Route Search
        </span>

        <div className="flex gap-1 rounded-lg bg-canvas p-1">
          {ALGORITHMS.map((a) => (
            <button
              key={a.id}
              type="button"
              disabled={busy}
              onClick={() => onChangeAlgorithm(a.id)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                algorithm === a.id
                  ? "bg-accent text-canvas"
                  : "text-mute hover:text-ink disabled:opacity-50"
              }`}
            >
              {a.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5 text-mute">
          <span>From</span>
          <select
            value={startNode}
            onChange={(e) => setStartNode(e.target.value)}
            className="rounded border border-edge bg-canvas px-2 py-1 text-xs text-ink"
          >
            {nodeIds.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
          <span>to</span>
          <select
            value={goalNode}
            onChange={(e) => setGoalNode(e.target.value)}
            className="rounded border border-edge bg-canvas px-2 py-1 text-xs text-ink"
          >
            {nodeIds.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={() => setShowSearch((v) => !v)}
          disabled={!selectedStats}
          className={`flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-medium transition ${
            showSearch
              ? "border-warn/50 bg-warn/15 text-warn"
              : "border-edge bg-canvas text-mute hover:text-ink disabled:opacity-50"
          }`}
        >
          {showSearch ? <EyeOff size={13} /> : <Eye size={13} />}
          Show search
        </button>
      </div>

      {/* Stats strip for the selected algorithm */}
      <div className="flex flex-wrap items-center gap-4 text-xs">
        {loading && <span className="text-faint">Loading search stats...</span>}
        {error && <span className="text-bad">{error}</span>}
        {!loading && !error && selectedStats && (
          <>
            <span>
              <span className="text-faint">Cost: </span>
              <span className="font-mono font-semibold text-ink">
                {selectedStats.found ? `${selectedStats.cost} km` : "N/A"}
              </span>
            </span>
            <span>
              <span className="text-faint">Hops: </span>
              <span className="font-mono font-semibold text-ink">{selectedStats.hops}</span>
            </span>
            <span>
              <span className="text-faint">Explored: </span>
              <span className="font-mono font-semibold text-accent">
                {selectedStats.expanded_nodes}
              </span>
            </span>
            <span>
              <span className="text-faint">Time: </span>
              <span className="font-mono font-semibold text-ink">
                {selectedStats.execution_time_ms} ms
              </span>
            </span>
          </>
        )}
      </div>
    </div>
  );
}
