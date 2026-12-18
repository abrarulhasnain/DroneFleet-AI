import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, RefreshCw, XCircle } from "lucide-react";
import { getExpertAdvise, getExpertKnowledgeBase } from "../api";

const PRIORITY_BADGE = {
  critical: "bg-bad/15 text-bad border-bad/30",
  urgent: "bg-warn/15 text-warn border-warn/30",
  normal: "bg-accent/15 text-accent border-accent/30",
};

export default function ExpertSystemPage() {
  const [advise, setAdvise] = useState(null);
  const [kb, setKb] = useState(null);
  const [expandedOrder, setExpandedOrder] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [advData, kbData] = await Promise.all([
        getExpertAdvise(),
        getExpertKnowledgeBase(),
      ]);
      setAdvise(advData);
      setKb(kbData);
    } catch (e) {
      setError(e.message || "Failed to load Expert System data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const recommendations = advise?.recommendations || [];
  const rules = kb?.rules || [];
  const facts = kb?.facts || {};

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">
            Advisory Expert System &amp; Prolog Knowledge Base
          </h2>
          <p className="text-xs text-mute">
            Forward-chaining rule evaluation per order (advisory only; does not alter the CSP pipeline)
            {advise?.engine ? ` • Engine: ${advise.engine}` : ""}
          </p>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={loadData}
          className="flex items-center gap-1.5 rounded-md border border-edge bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-accent/50 disabled:opacity-50"
        >
          <RefreshCw size={13} className={loading ? "animate-spin" : ""} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-bad/40 bg-bad/10 px-4 py-2 text-sm text-bad">
          {error}
        </div>
      )}

      {loading && !advise && (
        <p className="text-xs text-faint">Evaluating expert system rules...</p>
      )}

      {/* Order Recommendations with Expandable Rule Trace */}
      <section className="flex flex-col gap-2">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-mute">
          Order Recommendations (Click an order to inspect drone rule trace)
        </h3>

        <div className="flex flex-col gap-2">
          {recommendations.map((rec) => {
            const isOpen = expandedOrder === rec.order_id;
            const badge = PRIORITY_BADGE[rec.priority] || PRIORITY_BADGE.normal;
            return (
              <div
                key={rec.order_id}
                className="rounded-xl border border-edge bg-raised/40"
              >
                <button
                  type="button"
                  onClick={() => setExpandedOrder(isOpen ? null : rec.order_id)}
                  className="flex w-full flex-wrap items-center justify-between gap-3 px-4 py-3 text-left text-xs hover:bg-surface/60"
                >
                  <div className="flex items-center gap-2.5">
                    {isOpen ? (
                      <ChevronDown size={14} className="text-mute" />
                    ) : (
                      <ChevronRight size={14} className="text-mute" />
                    )}
                    <span className="font-mono font-semibold text-ink">{rec.order_id}</span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${badge}`}
                    >
                      {rec.priority}
                    </span>
                    <span className="text-mute">
                      Dest: <span className="text-ink">{rec.destination}</span> • {rec.weight_kg} kg • Deadline {rec.deadline} min
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-faint">Recommended:</span>
                    {rec.recommended_drone ? (
                      <span className="rounded bg-ok/15 px-2 py-0.5 font-mono font-semibold text-ok">
                        {rec.recommended_drone}
                      </span>
                    ) : (
                      <span className="rounded bg-bad/15 px-2 py-0.5 font-medium text-bad">
                        None eligible
                      </span>
                    )}
                  </div>
                </button>

                {isOpen && (
                  <div className="border-t border-edge bg-canvas/50 px-4 py-3">
                    <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                      {(rec.trace || []).map((entry) => (
                        <div
                          key={entry.drone_id}
                          className="rounded-lg border border-edge bg-surface p-3 text-xs"
                        >
                          <div className="mb-1.5 flex items-center justify-between">
                            <span className="flex items-center gap-1.5 font-mono font-semibold text-ink">
                              {entry.eligible ? (
                                <CheckCircle2 size={14} className="text-ok" />
                              ) : (
                                <XCircle size={14} className="text-bad" />
                              )}
                              {entry.drone_id}
                            </span>
                            {entry.recommended && (
                              <span className="rounded bg-ok/15 px-1.5 py-0.5 text-[10px] font-semibold text-ok">
                                RECOMMENDED
                              </span>
                            )}
                            {!entry.eligible && entry.needs_recharge && (
                              <span className="rounded bg-warn/15 px-1.5 py-0.5 text-[10px] font-semibold text-warn">
                                NEEDS RECHARGE
                              </span>
                            )}
                          </div>
                          <p className="mb-2 text-[11px] text-mute">{entry.summary}</p>
                          <ul className="space-y-1">
                            {(entry.rules || []).map((r) => (
                              <li key={r.rule} className="flex items-start gap-1.5 text-[11px]">
                                {r.passed ? (
                                  <CheckCircle2 size={12} className="mt-0.5 shrink-0 text-ok" />
                                ) : (
                                  <XCircle size={12} className="mt-0.5 shrink-0 text-bad" />
                                )}
                                <span>
                                  <span className="font-mono text-ink">{r.rule}:</span>{" "}
                                  <span className="text-mute">{r.reason}</span>
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Knowledge Base Section */}
      <section className="flex flex-col gap-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-mute">
          Knowledge Base ({kb?.prolog_file || "expert/rules.pl"})
        </h3>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-edge bg-raised/40 px-3 py-2 text-xs">
            <p className="text-faint">Drone Facts</p>
            <p className="font-mono text-lg font-semibold text-ink">
              {facts.drones?.length ?? 0}
            </p>
          </div>
          <div className="rounded-lg border border-edge bg-raised/40 px-3 py-2 text-xs">
            <p className="text-faint">Order Facts</p>
            <p className="font-mono text-lg font-semibold text-ink">
              {facts.orders?.length ?? 0}
            </p>
          </div>
          <div className="rounded-lg border border-edge bg-raised/40 px-3 py-2 text-xs">
            <p className="text-faint">Node Type Facts</p>
            <p className="font-mono text-lg font-semibold text-ink">
              {facts.node_types?.length ?? 0}
            </p>
          </div>
          <div className="rounded-lg border border-edge bg-raised/40 px-3 py-2 text-xs">
            <p className="text-faint">Blocked Edge Facts</p>
            <p className="font-mono text-lg font-semibold text-ink">
              {facts.blocked_edges?.length ?? 0}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {rules.map((rule) => (
            <div
              key={rule.name}
              className="rounded-xl border border-edge bg-raised/30 p-3 text-xs"
            >
              <p className="font-mono font-semibold text-accent">{rule.name}</p>
              <p className="mt-1 text-mute">{rule.explanation}</p>
              <pre className="mt-2 overflow-x-auto rounded-lg border border-edge bg-canvas p-2.5 font-mono text-[11px] text-ink">
                {rule.prolog}
              </pre>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
