import { useState } from "react";
import { Power, Cpu, Play, Pause, RotateCcw, SkipForward, Zap } from "lucide-react";

// Status chip: label and colors for each phase
const PHASE_INFO = {
  none: { label: "Not started", cls: "bg-faint/15 text-mute" },
  initialized: { label: "Initialized", cls: "bg-accent/15 text-accent" },
  optimized: { label: "Ready", cls: "bg-violet/15 text-violet" },
  running: { label: "Running", cls: "bg-ok/15 text-ok" },
  paused: { label: "Paused", cls: "bg-warn/15 text-warn" },
  finished: { label: "Finished", cls: "bg-accent/15 text-accent" },
};

// Tailwind needs full class names, so each tone is written out
const TONE = {
  accent: "border-accent/30 text-accent hover:bg-accent/10",
  violet: "border-violet/30 text-violet hover:bg-violet/10",
  ok: "border-ok/30 text-ok hover:bg-ok/10",
  warn: "border-warn/30 text-warn hover:bg-warn/10",
  bad: "border-bad/30 text-bad hover:bg-bad/10",
};

function Btn({ icon: Icon, label, onClick, disabled, tone = "accent" }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${TONE[tone]} disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent`}
    >
      <Icon size={14} />
      {label}
    </button>
  );
}

// Show simulated minutes as mm:ss
function formatClock(t) {
  const total = t || 0;
  const m = Math.floor(total);
  const s = Math.floor((total - m) * 60);
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export default function ControlBar({ simulation }) {
  const {
    sim, phase, speed, setSpeed, busy, message,
    initialize, optimize, start, pause, reset, step, runDemo,
  } = simulation;

  const [minutes, setMinutes] = useState(5);

  const info = PHASE_INFO[phase];
  const canStart = phase === "optimized" || phase === "paused";

  return (
    <div className="rounded-xl border border-edge bg-surface px-4 py-2.5">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        {/* ---- Simulation clock ---- */}
        <div className="flex items-baseline gap-2">
          <span className="font-mono text-2xl font-semibold tracking-wider text-ink">
            {formatClock(sim?.current_time)}
          </span>
          <span className="text-[10px] uppercase tracking-wider text-faint">sim time</span>
        </div>

        <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${info.cls}`}>
          {info.label}
        </span>

        {/* ---- Main buttons ---- */}
        <div className="flex flex-wrap items-center gap-2">
          <Btn icon={Zap} label="Run Demo" tone="ok" onClick={runDemo} disabled={busy || phase === "running"} />
          <Btn icon={Power} label="Initialize" onClick={initialize} disabled={busy} />
          <Btn icon={Cpu} label="Optimize" tone="violet" onClick={optimize} disabled={busy || phase !== "initialized"} />
          <Btn icon={Play} label="Start" tone="ok" onClick={start} disabled={busy || !canStart} />
          <Btn icon={Pause} label="Pause" tone="warn" onClick={pause} disabled={busy || phase !== "running"} />
          <Btn
            icon={RotateCcw}
            label="Reset"
            tone="bad"
            onClick={reset}
            disabled={busy || !["optimized", "running", "paused", "finished"].includes(phase)}
          />
        </div>

        {/* ---- Manual step and speed ---- */}
        <div className="ml-auto flex flex-wrap items-center gap-2 text-xs text-mute">
          <input
            type="number"
            min="0.5"
            step="0.5"
            value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))}
            className="w-14 rounded-lg border border-edge bg-raised px-2 py-1.5 text-ink outline-none focus:border-accent/60"
          />
          <span>min</span>
          <Btn
            icon={SkipForward}
            label="Step"
            onClick={() => step(minutes)}
            disabled={busy || !canStart || !(minutes > 0)}
          />
          <span className="ml-2">Speed</span>
          <select
            value={speed}
            onChange={(e) => setSpeed(Number(e.target.value))}
            className="rounded-lg border border-edge bg-raised px-2 py-1.5 text-ink outline-none focus:border-accent/60"
          >
            <option value={1}>1x</option>
            <option value={2}>2x</option>
            <option value={5}>5x</option>
            <option value={10}>10x</option>
          </select>
        </div>
      </div>

      {/* ---- Success / error message ---- */}
      {message && (
        <p
          className={`mt-2 rounded-lg px-3 py-1.5 text-xs ${
            message.type === "error"
              ? "border border-bad/30 bg-bad/10 text-bad"
              : "border border-ok/30 bg-ok/10 text-ok"
          }`}
        >
          {message.text}
        </p>
      )}
    </div>
  );
}