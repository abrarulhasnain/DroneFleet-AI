// The backend address comes from .env
const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Every request goes through here. On failure it throws an Error with a readable message.
async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(BASE + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error("Cannot reach the backend. Is uvicorn running?");
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      // FastAPI sends {"detail": "text"}, or a list of errors for 422
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail))
        message = body.detail.map((d) => d.msg).join(", ");
    } catch {
      /* the body was not JSON, keep the default message */
    }
    const err = new Error(message);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

const post = (path, body = {}) =>
  request(path, { method: "POST", body: JSON.stringify(body) });

// ---- Read data ----
export const getMap = (id) => request(`/api/map${id ? `?simulation_id=${id}` : ""}`);
export const getDrones = () => request("/api/drones");
export const getOrders = () => request("/api/orders");
export const getSimulation = (id) => request(`/api/simulation/${id}`);
export const getAnalytics = (id) =>
  request(`/api/analytics${id ? `?simulation_id=${id}` : ""}`);
export const getSimulations = () => request("/api/simulations");
export const getSimulationAnalytics = (id) =>
  request(`/api/simulations/${id}/analytics`);

// ---- Actions ----
export const initializeSimulation = () => post("/api/simulation/initialize");
export const runOptimization = (id, maxNodes, routeAlgorithm) =>
  post("/api/optimization/run", {
    simulation_id: id,
    ...(maxNodes ? { max_nodes: maxNodes } : {}),
    ...(routeAlgorithm ? { route_algorithm: routeAlgorithm } : {}),
  });
export const startSimulation = (id, speed) =>
  post("/api/simulation/start", { simulation_id: id, ...(speed ? { speed } : {}) });
export const pauseSimulation = (id) =>
  post("/api/simulation/pause", { simulation_id: id });
export const resetSimulation = (id) =>
  post("/api/simulation/reset", { simulation_id: id });
export const stepSimulation = (id, minutes) =>
  post("/api/simulation/step", { simulation_id: id, minutes });
export const blockEdge = (id, from, to) =>
  post("/api/map/block", { simulation_id: id, from, to });

// ---- AI Lab ----
export const compareSearch = (start, goal) =>
  request(
    `/api/ai/search/compare?start=${encodeURIComponent(start)}&goal=${encodeURIComponent(goal)}`
  );

export const runHillClimb = (params = {}) => post("/api/ai/hillclimb", params);

export const runGenetic = (params = {}) => post("/api/ai/genetic", params);

export const compareOptimizers = (params = {}) => {
  const qs = new URLSearchParams();
  if (params.population_size != null) qs.set("population_size", params.population_size);
  if (params.generations != null) qs.set("generations", params.generations);
  if (params.mutation_rate != null) qs.set("mutation_rate", params.mutation_rate);
  if (params.seed != null) qs.set("seed", params.seed);
  const query = qs.toString();
  return request(`/api/ai/optimizers/compare${query ? `?${query}` : ""}`);
};

export const getExpertAdvise = () => request("/api/ai/expert/advise");

export const getExpertKnowledgeBase = () => request("/api/ai/expert/knowledge-base");