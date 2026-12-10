import { useCallback, useEffect, useState } from "react";
import {
  getSimulation,
  initializeSimulation,
  runOptimization,
  startSimulation,
  pauseSimulation,
  resetSimulation,
  stepSimulation,
  blockEdge,
} from "../api";

// Mission in states par pahunch jaye to uska kaam khatam samjho
const FINAL_STATES = ["completed", "failed"];

// Simulation khatam hui ya nahi?
// Backend "status" de to wohi use karo, warna missions dekh kar andaza lagao
function isFinished(s) {
  if (!s) return false;
  if (s.status) return s.status === "finished";
  const missions = s.missions || [];
  return (
    missions.length > 0 &&
    missions.every((m) => FINAL_STATES.includes(m.state ?? m.status))
  );
}

// phase: none -> initialized -> optimized -> running <-> paused -> finished
export default function useSimulation() {
  const [simId, setSimId] = useState(null);
  const [sim, setSim] = useState(null); // backend ka latest snapshot
  const [optimization, setOptimization] = useState(null); // CSP ka result
  const [phase, setPhase] = useState("none");
  const [speed, setSpeed] = useState(2); // simulated minutes per real second
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [blockResult, setBlockResult] = useState(null); // aakhri block ka jawab
  const [mapVersion, setMapVersion] = useState(0); // badle to map dobara load hota hai

  const notify = useCallback((type, text) => {
    setMessage({ type, text, id: Date.now() });
  }, []);

  // Message 4 second baad khud hat jaye
  useEffect(() => {
    if (!message) return;
    const t = setTimeout(() => setMessage(null), 4000);
    return () => clearTimeout(t);
  }, [message]);

  // Har button ka kaam isi se guzarta hai: busy flag + error ka message
  const run = useCallback(
    async (fn, okText) => {
      setBusy(true);
      try {
        await fn();
        if (okText) notify("ok", okText);
      } catch (e) {
        notify("error", e.message);
      } finally {
        setBusy(false);
      }
    },
    [notify]
  );

  const refresh = useCallback(async (id) => {
    const s = await getSimulation(id);
    setSim(s);
    return s;
  }, []);

  // ---- Buttons ----
  const initialize = () =>
    run(async () => {
      const res = await initializeSimulation();
      setSimId(res.simulation_id);
      setOptimization(null);
      setBlockResult(null);
      setPhase("initialized");
      setMapVersion((v) => v + 1);
      try {
        await refresh(res.simulation_id);
      } catch {
        setSim({ current_time: res.current_time ?? 0, running: false });
      }
    }, "Naya simulation ban gaya");

  const optimize = () =>
    run(async () => {
      const res = await runOptimization(simId);
      setOptimization(res);
      setPhase("optimized");
      await refresh(simId);
    }, "Optimization poora hua");

  const start = () =>
    run(async () => {
      await startSimulation(simId, speed);
      setPhase("running");
      await refresh(simId);
    }, "Simulation shuru");

  const pause = () =>
    run(async () => {
      await pauseSimulation(simId);
      setPhase("paused");
      await refresh(simId);
    }, "Pause ho gaya");

  const reset = () =>
    run(async () => {
      await resetSimulation(simId);
      setPhase("optimized");
      await refresh(simId);
    }, "Reset ho gaya");

  const step = (minutes) =>
    run(async () => {
      const s = await stepSimulation(simId, minutes);
      setSim(s);
      setPhase(isFinished(s) ? "finished" : "paused");
    });

  // Raaste par tala lagao
  const block = (from, to) =>
    run(async () => {
      const res = await blockEdge(simId, from, to);
      setBlockResult(res);
      setMapVersion((v) => v + 1); // map dobara load ho, taake edge laal ho jaye
      try {
        await refresh(simId);
      } catch {
        /* agar refresh na ho to koi baat nahi */
      }
    }, `Edge ${from} - ${to} block ho gayi`);

  // ---- Live polling: running ke dauran har 1 second backend se poocho ----
  useEffect(() => {
    if (phase !== "running" || !simId) return;
    let cancelled = false;

    const tick = async () => {
      try {
        const s = await getSimulation(simId);
        if (cancelled) return;
        setSim(s);
        if (isFinished(s)) setPhase("finished");
        else if (s.running === false) setPhase("paused");
      } catch (e) {
        if (!cancelled) notify("error", e.message);
      }
    };

    const timer = setInterval(tick, 1000);
    // Cleanup: phase badle ya page band ho to timer ruk jaye
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [phase, simId, notify]);

  return {
    simId, sim, optimization, phase,
    speed, setSpeed, busy, message,
    blockResult, mapVersion,
    initialize, optimize, start, pause, reset, step, block,
  };
}