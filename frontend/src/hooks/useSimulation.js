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

// A mission in one of these states is over
const FINAL_STATES = ["completed", "failed"];

// Is the simulation finished?
// Use the backend "status" field if it exists, otherwise look at the missions.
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
  const [sim, setSim] = useState(null); // latest snapshot from the backend
  const [optimization, setOptimization] = useState(null); // CSP result
  const [phase, setPhase] = useState("none");
  const [speed, setSpeed] = useState(2); // simulated minutes per real second
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [blockResult, setBlockResult] = useState(null); // response of the last block
  const [mapVersion, setMapVersion] = useState(0); // changes when the map must reload
  const [routeAlgorithm, setRouteAlgorithm] = useState("astar"); // bfs | dfs | iddfs | ucs | astar

  const notify = useCallback((type, text) => {
    setMessage({ type, text, id: Date.now() });
  }, []);

  // Hide the message after 4 seconds
  useEffect(() => {
    if (!message) return;
    const t = setTimeout(() => setMessage(null), 4000);
    return () => clearTimeout(t);
  }, [message]);

  // Every button action goes through here: busy flag + error message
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
    }, "New simulation created");

  const optimize = (algoOverride) =>
    run(async () => {
      const algo = algoOverride ?? routeAlgorithm;
      const res = await runOptimization(simId, undefined, algo);
      setOptimization(res);
      setPhase("optimized");
      await refresh(simId);
    }, "Optimization complete");

  // Switch routing algorithm, reset simulation if active, and re-run optimization
  const changeRouteAlgorithm = (nextAlgo) => {
    setRouteAlgorithm(nextAlgo);
    if (!simId) return;
    run(async () => {
      if (phase !== "initialized" && phase !== "none") {
        await resetSimulation(simId);
      }
      const res = await runOptimization(simId, undefined, nextAlgo);
      setOptimization(res);
      setPhase("optimized");
      await refresh(simId);
    }, `Route algorithm set to ${nextAlgo.toUpperCase()}`);
  };

  const start = () =>
    run(async () => {
      await startSimulation(simId, speed);
      setPhase("running");
      await refresh(simId);
    }, "Simulation started");

  const pause = () =>
    run(async () => {
      await pauseSimulation(simId);
      setPhase("paused");
      await refresh(simId);
    }, "Simulation paused");

  const reset = () =>
    run(async () => {
      await resetSimulation(simId);
      setPhase("optimized");
      await refresh(simId);
    }, "Simulation reset");

  const step = (minutes) =>
    run(async () => {
      const s = await stepSimulation(simId, minutes);
      setSim(s);
      setPhase(isFinished(s) ? "finished" : "paused");
    });

  // Block a road
  const block = (from, to) =>
    run(async () => {
      const res = await blockEdge(simId, from, to);
      setBlockResult(res);
      setMapVersion((v) => v + 1); // reload the map so the edge turns red
      try {
        await refresh(simId);
      } catch {
        /* ignore, the next poll will refresh the state */
      }
    }, `Road ${from} - ${to} blocked`);

  // One click demo: initialize, optimize and start in a row
  const runDemo = () =>
    run(async () => {
      const init = await initializeSimulation();
      const id = init.simulation_id;
      setSimId(id);
      setBlockResult(null);
      setMapVersion((v) => v + 1);
      setPhase("initialized");

      const opt = await runOptimization(id, undefined, routeAlgorithm);
      setOptimization(opt);
      setPhase("optimized");

      await startSimulation(id, speed);
      setPhase("running");
      await refresh(id);
    }, "Demo started");

  // ---- Live polling: while running, ask the backend every second ----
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
    // Cleanup: stop the timer when the phase changes or the page closes
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [phase, simId, notify]);

  return {
    simId, sim, optimization, phase,
    speed, setSpeed, busy, message,
    blockResult, mapVersion, routeAlgorithm,
    initialize, optimize, start, pause, reset, step, block, runDemo,
    changeRouteAlgorithm,
  };
}