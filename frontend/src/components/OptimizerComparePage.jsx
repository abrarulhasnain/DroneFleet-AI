import { useCallback, useEffect, useState } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import { Play, RefreshCw } from "lucide-react";
import { compareOptimizers } from "../api";
import { COLORS } from "../constants";

export default function OptimizerComparePage() {
  const [populationSize, setPopulationSize] = useState(40);
  const [generations, setGenerations] = useState(60);
  const [mutationRate, setMutationRate] = useState(0.1);
  const [seed, setSeed] = useState(42);

  const [rows, setRows] = useState([]);
  const [gaHistory, setGaHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const runComparison = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await compareOptimizers({
        population_size: Number(populationSize),
        generations: Number(generations),
        mutation_rate: Number(mutationRate),
        seed: Number(seed),
      });
      setRows(data.results || []);
      setGaHistory(data.ga_history || []);
    } catch (e) {
      setError(e.message || "Failed to compare optimizers");
    } finally {
      setLoading(false);
    }
  }, [populationSize, generations, mutationRate, seed]);

  useEffect(() => {
    runComparison();
    // Run once on mount with default parameters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-ink">Optimizer Comparison</h2>
          <p className="text-xs text-mute">
            CSP + Backtracking vs Hill Climbing refinement vs Genetic Algorithm (shared objective)
          </p>
        </div>

        {/* GA Controls */}
        <div className="flex flex-wrap items-end gap-3 rounded-lg border border-edge bg-canvas p-3 text-xs">
          <label className="flex flex-col gap-1 text-mute">
            <span>Population</span>
            <input
              type="number"
              min={2}
              max={500}
              value={populationSize}
              onChange={(e) => setPopulationSize(e.target.value)}
              className="w-20 rounded border border-edge bg-surface px-2 py-1 font-mono text-ink"
            />
          </label>
          <label className="flex flex-col gap-1 text-mute">
            <span>Generations</span>
            <input
              type="number"
              min={1}
              max={500}
              value={generations}
              onChange={(e) => setGenerations(e.target.value)}
              className="w-20 rounded border border-edge bg-surface px-2 py-1 font-mono text-ink"
            />
          </label>
          <label className="flex flex-col gap-1 text-mute">
            <span>Mutation rate</span>
            <input
              type="number"
              min={0}
              max={1}
              step={0.05}
              value={mutationRate}
              onChange={(e) => setMutationRate(e.target.value)}
              className="w-20 rounded border border-edge bg-surface px-2 py-1 font-mono text-ink"
            />
          </label>
          <label className="flex flex-col gap-1 text-mute">
            <span>Seed</span>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              className="w-20 rounded border border-edge bg-surface px-2 py-1 font-mono text-ink"
            />
          </label>
          <button
            type="button"
            disabled={loading}
            onClick={runComparison}
            className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-xs font-semibold text-canvas transition hover:opacity-90 disabled:opacity-50"
          >
            {loading ? <RefreshCw size={13} className="animate-spin" /> : <Play size={13} />}
            {loading ? "Running..." : "Run"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-bad/40 bg-bad/10 px-4 py-2 text-sm text-bad">
          {error}
        </div>
      )}

      {/* Comparison Table */}
      <div className="overflow-x-auto rounded-xl border border-edge bg-raised/40">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-edge text-[11px] uppercase tracking-wider text-faint">
            <tr>
              <th className="px-4 py-3">Algorithm</th>
              <th className="px-4 py-3">Objective Cost</th>
              <th className="px-4 py-3">Feasible</th>
              <th className="px-4 py-3">Deliveries</th>
              <th className="px-4 py-3">Runtime (ms)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-edge">
            {rows.length === 0 && !loading && (
              <tr>
                <td colSpan={5} className="px-4 py-4 text-center text-faint">
                  No results yet. Click Run to compare optimizers.
                </td>
              </tr>
            )}
            {rows.map((r) => (
              <tr key={r.algorithm} className="hover:bg-surface/60">
                <td className="px-4 py-3 font-medium text-ink">{r.algorithm}</td>
                <td className="px-4 py-3 font-mono text-ink">{r.cost}</td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      r.feasible ? "bg-ok/15 text-ok" : "bg-bad/15 text-bad"
                    }`}
                  >
                    {r.feasible ? "Feasible" : "Infeasible"}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-ink">{r.deliveries_completed}</td>
                <td className="px-4 py-3 font-mono text-mute">{r.runtime_ms}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* GA Fitness Chart */}
      <section className="rounded-xl border border-edge bg-raised/30 p-4">
        <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-mute">
          Genetic Algorithm Fitness per Generation
        </h3>
        <div className="h-72 w-full">
          {gaHistory.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={gaHistory}>
                <CartesianGrid stroke="#252c38" strokeDasharray="3 3" />
                <XAxis dataKey="generation" stroke="#8a96a8" fontSize={11} />
                <YAxis stroke="#8a96a8" fontSize={11} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#141922",
                    borderColor: "#252c38",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Line
                  type="monotone"
                  dataKey="best_fitness"
                  name="Best Fitness"
                  stroke={COLORS.ok}
                  strokeWidth={2}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="avg_fitness"
                  name="Average Fitness"
                  stroke={COLORS.accent}
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-faint">
              {loading ? "Running Genetic Algorithm..." : "No generation data available."}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
