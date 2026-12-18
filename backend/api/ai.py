"""AI technique endpoints for DroneFleet AI.

These endpoints are read-only and advisory: they never write to the database and
never modify the active simulation session.
"""
from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, Field

from algorithms.backtracking import solve_csp
from algorithms.csp import build_csp_problem
from algorithms.genetic import run_genetic_algorithm
from algorithms.hillclimb import run_hill_climbing
from algorithms.objective import evaluate_assignment
from algorithms.registry import ROUTE_ALGORITHMS, get_route_algorithm
from expert.engine import advise_orders, get_knowledge_base
from simulation.loader import load_drones, load_map, load_orders

router = APIRouter(prefix="/api", tags=["ai"])


class HillClimbRequest(BaseModel):
    """Parameters for Hill Climbing schedule refinement."""

    max_iterations: int = Field(default=200, ge=0, le=5000)
    seed: int = 42
    route_algorithm: str = "astar"


class GeneticRequest(BaseModel):
    """Parameters for the Genetic Algorithm optimizer."""

    population_size: int = Field(default=40, ge=2, le=500)
    generations: int = Field(default=60, ge=1, le=500)
    crossover_rate: float = Field(default=0.8, ge=0.0, le=1.0)
    mutation_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    seed: int = 42
    route_algorithm: str = "astar"


@router.get("/ai/search/compare")
async def search_compare(start: str, goal: str):
    """Run all five routing algorithms on one (start, goal) pair.

    Returns, for each algorithm: name, found, route, cost, hops,
    expanded_nodes, execution_time_ms and explored_order (for animation).
    """
    map_data = load_map()
    try:
        # Validate the node ids up front so unknown nodes give a clear 400.
        get_route_algorithm("astar")  # noqa: registry sanity check
        nodes = map_data["nodes"]
        if start not in nodes:
            raise ValueError(f"Unknown node ID: {start}")
        if goal not in nodes:
            raise ValueError(f"Unknown node ID: {goal}")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    results = []
    for name in sorted(ROUTE_ALGORITHMS):
        fn = ROUTE_ALGORITHMS[name]
        res = fn(map_data, start, goal)
        results.append(
            {
                "algorithm": name,
                "found": res.found,
                "route": res.route,
                "cost": res.cost,
                "hops": len(res.route) - 1 if res.found else 0,
                "expanded_nodes": res.expanded_nodes,
                "execution_time_ms": res.execution_time_ms,
                "explored_order": res.explored_order,
            }
        )

    return {"start": start, "goal": goal, "results": results}


@router.post("/ai/hillclimb")
async def ai_hillclimb(payload: HillClimbRequest = Body(default_factory=HillClimbRequest)):
    """Run Hill Climbing refinement starting from the CSP + Backtracking solution."""
    try:
        get_route_algorithm(payload.route_algorithm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    map_data = load_map()
    drones = load_drones()
    orders = load_orders()
    result = run_hill_climbing(
        map_data,
        drones,
        orders,
        max_iterations=payload.max_iterations,
        seed=payload.seed,
        route_algorithm=payload.route_algorithm,
    )
    return result.to_dict()


@router.post("/ai/genetic")
async def ai_genetic(payload: GeneticRequest = Body(default_factory=GeneticRequest)):
    """Run the Genetic Algorithm optimizer on the default dataset."""
    try:
        get_route_algorithm(payload.route_algorithm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    map_data = load_map()
    drones = load_drones()
    orders = load_orders()
    result = run_genetic_algorithm(
        map_data,
        drones,
        orders,
        population_size=payload.population_size,
        generations=payload.generations,
        crossover_rate=payload.crossover_rate,
        mutation_rate=payload.mutation_rate,
        seed=payload.seed,
        route_algorithm=payload.route_algorithm,
    )
    return result.to_dict()


@router.get("/ai/optimizers/compare")
async def ai_optimizers_compare(
    population_size: int = Query(default=40, ge=2, le=500),
    generations: int = Query(default=60, ge=1, le=500),
    mutation_rate: float = Query(default=0.1, ge=0.0, le=1.0),
    seed: int = Query(default=42),
):
    """Compare CSP + Backtracking, Hill Climbing, and Genetic Algorithm."""
    map_data = load_map()
    drones = load_drones()
    orders = load_orders()

    problem = build_csp_problem(map_data, drones, orders)
    csp_res = solve_csp(map_data, drones, orders)
    csp_map = {o.order_id: "unassigned" for o in orders}
    for item in csp_res.assignments:
        csp_map[item.order_id] = item.drone_id
    csp_eval = evaluate_assignment(csp_map, problem)

    hc_res = run_hill_climbing(map_data, drones, orders, seed=seed)
    ga_res = run_genetic_algorithm(
        map_data,
        drones,
        orders,
        population_size=population_size,
        generations=generations,
        mutation_rate=mutation_rate,
        seed=seed,
    )

    return {
        "results": [
            {
                "algorithm": "CSP + Backtracking",
                "cost": csp_eval.cost,
                "feasible": csp_eval.feasible,
                "deliveries_completed": len(csp_res.assignments),
                "runtime_ms": round(csp_res.execution_time_ms, 3),
            },
            {
                "algorithm": "Hill Climbing",
                "cost": hc_res.objective_after,
                "feasible": hc_res.feasible,
                "deliveries_completed": len(hc_res.assignments),
                "runtime_ms": hc_res.execution_time_ms,
            },
            {
                "algorithm": "Genetic Algorithm",
                "cost": ga_res.best_cost,
                "feasible": ga_res.feasible,
                "deliveries_completed": len(ga_res.best_assignment),
                "runtime_ms": ga_res.execution_time_ms,
            },
        ],
        "ga_history": ga_res.history,
    }


@router.get("/ai/expert/advise")
async def ai_expert_advise():
    """Return advisory expert-system recommendations and rule traces per order."""
    return advise_orders()


@router.get("/ai/expert/knowledge-base")
async def ai_expert_knowledge_base():
    """Return the expert-system facts and Prolog/English rules as JSON."""
    return get_knowledge_base()
