"""Genetic Algorithm optimizer for drone delivery scheduling."""
from dataclasses import asdict, dataclass
import random
import time

from algorithms.csp import Assignment, build_csp_problem
from algorithms.objective import EvaluationResult, evaluate_assignment
from simulation.battery import BatteryConfig
from simulation.drone import Drone
from simulation.order import Order


@dataclass
class GeneticResult:
    """Output of the Genetic Algorithm optimizer."""

    best_assignment: list[Assignment]
    unassigned_orders: list[str]
    best_cost: float
    best_fitness: float
    feasible: bool
    history: list[dict]
    execution_time_ms: float

    def to_dict(self) -> dict:
        """Convert the result to a JSON-serializable dictionary."""
        return {
            "best_assignment": [asdict(a) for a in self.best_assignment],
            "unassigned_orders": list(self.unassigned_orders),
            "best_cost": self.best_cost,
            "best_fitness": self.best_fitness,
            "feasible": self.feasible,
            "history": list(self.history),
            "execution_time_ms": self.execution_time_ms,
        }


def _fitness_from_eval(eval_res: EvaluationResult) -> float:
    """Compute fitness = 1 / (1 + cost)."""
    return 1.0 / (1.0 + max(0.0, eval_res.cost))


def _tournament_select(
    population: list[list[str]],
    fitnesses: list[float],
    rng: random.Random,
    tournament_size: int = 3,
) -> list[str]:
    """Select one chromosome using tournament selection."""
    k = min(tournament_size, len(population))
    indices = rng.sample(range(len(population)), k)
    best_idx = max(indices, key=lambda idx: fitnesses[idx])
    return list(population[best_idx])


def _one_point_crossover(
    parent_a: list[str],
    parent_b: list[str],
    rng: random.Random,
) -> tuple[list[str], list[str]]:
    """Perform one-point crossover on two chromosomes."""
    if len(parent_a) <= 1:
        return list(parent_a), list(parent_b)
    point = rng.randint(1, len(parent_a) - 1)
    child_a = parent_a[:point] + parent_b[point:]
    child_b = parent_b[:point] + parent_a[point:]
    return child_a, child_b


def _mutate(
    chromosome: list[str],
    gene_choices: list[list[str]],
    mutation_rate: float,
    rng: random.Random,
) -> list[str]:
    """Apply random-reset mutation per gene according to mutation_rate."""
    mutated = list(chromosome)
    for idx, choices in enumerate(gene_choices):
        if rng.random() < mutation_rate:
            mutated[idx] = rng.choice(choices)
    return mutated


def run_genetic_algorithm(
    map_data: dict,
    drones: list[Drone],
    orders: list[Order],
    population_size: int = 40,
    generations: int = 60,
    crossover_rate: float = 0.8,
    mutation_rate: float = 0.1,
    seed: int = 42,
    start_time: float = 0.0,
    config: BatteryConfig | None = None,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
    route_algorithm: str = "astar",
) -> GeneticResult:
    """Optimize order-to-drone assignment using a Genetic Algorithm.

    Chromosome representation: a list of length len(orders), where gene i is the
    assigned drone_id (or 'unassigned') for orders[i].
    """
    if population_size < 2:
        raise ValueError("population_size must be at least 2")
    if generations < 1:
        raise ValueError("generations must be at least 1")
    if not 0.0 <= crossover_rate <= 1.0:
        raise ValueError("crossover_rate must be between 0.0 and 1.0")
    if not 0.0 <= mutation_rate <= 1.0:
        raise ValueError("mutation_rate must be between 0.0 and 1.0")

    t0 = time.perf_counter()
    rng = random.Random(seed)

    problem = build_csp_problem(
        map_data,
        drones,
        orders,
        start_time=start_time,
        config=config,
        extra_blocked_edges=extra_blocked_edges,
        route_algorithm=route_algorithm,
    )

    order_ids = [o.order_id for o in orders]
    # Per-gene allowed values: feasible drones for that order plus "unassigned".
    gene_choices: list[list[str]] = [
        list(problem["domains"][oid]) for oid in order_ids
    ]

    def evaluate_chromosome(chrom: list[str]) -> tuple[EvaluationResult, float]:
        mapping = {oid: gene for oid, gene in zip(order_ids, chrom)}
        ev = evaluate_assignment(mapping, problem)
        return ev, _fitness_from_eval(ev)

    # Initialize population randomly from each order's domain.
    population: list[list[str]] = [
        [rng.choice(choices) for choices in gene_choices]
        for _ in range(population_size)
    ]

    evaluated = [evaluate_chromosome(c) for c in population]
    fitnesses = [fit for _, fit in evaluated]

    best_idx = max(range(population_size), key=lambda i: fitnesses[i])
    best_chrom = list(population[best_idx])
    best_eval, best_fitness = evaluated[best_idx]

    history: list[dict] = []
    elitism_count = min(2, population_size)

    for gen in range(1, generations + 1):
        # Elitism: carry forward the top chromosomes unchanged.
        ranked_indices = sorted(
            range(population_size), key=lambda i: fitnesses[i], reverse=True
        )
        next_population: list[list[str]] = [
            list(population[i]) for i in ranked_indices[:elitism_count]
        ]

        while len(next_population) < population_size:
            parent_a = _tournament_select(population, fitnesses, rng)
            parent_b = _tournament_select(population, fitnesses, rng)

            if rng.random() < crossover_rate:
                child_a, child_b = _one_point_crossover(parent_a, parent_b, rng)
            else:
                child_a, child_b = list(parent_a), list(parent_b)

            child_a = _mutate(child_a, gene_choices, mutation_rate, rng)
            next_population.append(child_a)

            if len(next_population) < population_size:
                child_b = _mutate(child_b, gene_choices, mutation_rate, rng)
                next_population.append(child_b)

        population = next_population
        evaluated = [evaluate_chromosome(c) for c in population]
        fitnesses = [fit for _, fit in evaluated]

        gen_best_idx = max(range(population_size), key=lambda i: fitnesses[i])
        if fitnesses[gen_best_idx] > best_fitness:
            best_chrom = list(population[gen_best_idx])
            best_eval, best_fitness = evaluated[gen_best_idx]

        avg_fitness = sum(fitnesses) / len(fitnesses)
        history.append(
            {
                "generation": gen,
                "best_fitness": round(best_fitness, 6),
                "avg_fitness": round(avg_fitness, 6),
                "best_cost": best_eval.cost,
            }
        )

    unassigned = [
        oid for oid, gene in zip(order_ids, best_chrom) if gene == "unassigned"
    ]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return GeneticResult(
        best_assignment=best_eval.assignments,
        unassigned_orders=unassigned,
        best_cost=best_eval.cost,
        best_fitness=round(best_fitness, 6),
        feasible=best_eval.feasible,
        history=history,
        execution_time_ms=elapsed_ms,
    )
