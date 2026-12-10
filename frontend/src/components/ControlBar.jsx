import { useState } from "react";
import { Power, Cpu, Play, Pause, RotateCcw, SkipForward } from "lucide-react";

// Phase ka naam aur rang (status chip ke liye)
const PHASE_INFO = {
  none: { label: "Not started", cls: "bg-slate-500/20 text-slate-300" },
  initialized: { label: "Initialized", cls: "bg-sky-500/20 text-sky-300" },
  optimized: { label: "Ready", cls: "bg-violet-500/20 text-violet-300" },
  running: { label: "Running", cls: "bg-emerald-500/20 text-emerald-300" },
  paused: { label: "Paused", cls: "bg-amber-500/20 text-amber-300" },
  finished: { label: "Finished", cls: "bg-cyan-500/20 text-cyan-300" },
};

// Tailwind ko poori class names chahiye, isliye rang yahan likhe hain
const TONE = {
  cyan: "border-cyan-500/40 text-cyan-300 hover:bg-cyan-500/10",
  violet: "border-violet-500/40 text-violet-300 hover:bg-violet-500/10",
  green: "border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10",
  amber: "border-amber-500/40 text-amber-300 hover:bg-amber-500/10",
  red: "border-red-500/40 text-red-300 hover:bg-red-500/10",
};

function Btn({ icon: Icon, label, onClick, disabled, tone = "cyan" }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-medium transition ${TONE[tone]} disabled:cursor-not-allowed disabled:opacity-30 disabled:hover:bg-transparent`}
    >
      <Icon size={16} />
      {label}
    </button>
  );
}

// Simulated minutes ko mm:ss mein dikhao
function formatClock(t) {
  const total = t || 0;
  const m = Math.floor(total);
  const s = Math.floor((total - m) * 60);
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export default function ControlBar({ simulation }) {
  const {
    sim, phase, speed, setSpeed, busy, message,
    initialize, optimize, start, pause, reset, step,
  } = simulation;

  const [minutes, setMinutes] = useState(5);

  const info = PHASE_INFO[phase];
  const canStart = phase === "optimized" || phase === "paused";

  return (
    <div className="rounded-2xl border border-line bg-panel/80 px-4 py-3">
      <div className="flex flex-wrap items-center gap-4">
        {/* ---- Simulation clock ---- */}
        <div className="rounded-xl border border-line bg-space/70 px-4 py-2 text-center">
          <p className="font-mono text-3xl font-bold tracking-widest text-glow">
            {formatClock(sim?.current_time)}
          </p>
          <p className="text-[10px] uppercase tracking-wider text-slate-500">
            simulated time (min:sec)
          </p>
        </div>

        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${info.cls}`}>
          {info.label}
        </span>

        {/* ---- Buttons ---- */}
        <div className="flex flex-wrap items-center gap-2">
          <Btn icon={Power} label="Initialize" onClick={initialize} disabled={busy} />
          <Btn icon={Cpu} label="Optimize" tone="violet" onClick={optimize} disabled={busy || phase !== "initialized"} />
          <Btn icon={Play} label="Start" tone="green" onClick={start} disabled={busy || !canStart} />
          <Btn icon={Pause} label="Pause" tone="amber" onClick={pause} disabled={busy || phase !== "running"} />
          <Btn
            icon={RotateCcw}
            label="Reset"
            tone="red"
            onClick={reset}
            disabled={busy || !["optimized", "running", "paused", "finished"].includes(phase)}
          />
        </div>

        {/* ---- Step aur speed ---- */}
        <div className="ml-auto flex flex-wrap items-center gap-2 text-xs text-slate-400">
          <input
            type="number"
            min="0.5"
            step="0.5"
            value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))}
            className="w-16 rounded-lg border border-line bg-space px-2 py-1.5 text-slate-200"
          />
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
            className="rounded-lg border border-line bg-space px-2 py-1.5 text-slate-200"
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
          className={`mt-3 rounded-lg px-3 py-2 text-sm ${
            message.type === "error"
              ? "border border-red-500/40 bg-red-500/10 text-red-300"
              : "border border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
          }`}
        >
          {message.text}
        </p>
      )}
    </div>
  );
}