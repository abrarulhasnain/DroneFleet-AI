"""Backtracking CSP solver with MRV, priority ordering, and branch-and-bound pruning."""
import time

from algorithms.csp import (
    PRIORITY_RANK,
    Assignment,
    CSPResult,
    UnassignedOrder,
    build_csp_problem,
    explain_conflict_failure,
    schedule_drone_trips,
)
from simulation.battery import BatteryConfig
from simulation.drone import Drone
from simulation.order import Order, Priority


def _score_counts(assigned_orders: list[Order]) -> tuple[int, int, int]:
    """Objective tuple: (critical_count, urgent_count, normal_count)."""
    critical = sum(1 for o in assigned_orders if o.priority == Priority.CRITICAL)
    urgent = sum(1 for o in assigned_orders if o.priority == Priority.URGENT)
    normal = sum(1 for o in assigned_orders if o.priority == Priority.NORMAL)
    return (critical, urgent, normal)


def solve_csp(
    map_data: dict,
    drones: list[Drone],
    orders: list[Order],
    start_time: float = 0.0,
    config: BatteryConfig | None = None,
    max_nodes: int = 50000,
    extra_blocked_edges: list[list[str]] | list[tuple[str, str]] | None = None,
    route_algorithm: str = "astar",
) -> CSPResult:
    """Solve order-to-drone assignment using CSP + Backtracking + A*.

    Note: when search_completed is True, the solution is optimal only under the
    deadline-ordered trip scheduling heuristic and the lexicographic
    (critical, urgent, normal) count objective.

    ``route_algorithm`` selects the routing function used to compute order
    routes (bfs, dfs, iddfs, ucs, astar). Defaults to A* so existing behaviour
    is unchanged. Uninformed algorithms may produce longer routes, which can
    cause more missed deadlines and different (or fewer) assignments; that is
    expected and never crashes the solver.
    """
    if max_nodes <= 0:
        raise ValueError("max_nodes must be greater than 0")

    t0 = time.perf_counter()
    problem = build_csp_problem(
        map_data,
        drones,
        orders,
        start_time=start_time,
        config=config,
        extra_blocked_edges=extra_blocked_edges,
        route_algorithm=route_algorithm,
    )

    drone_map: dict[str, Drone] = problem["drone_map"]
    domains: dict[str, list[str]] = problem["domains"]
    standalone_reasons: dict[str, str] = problem["standalone_reasons"]
    routes_by_dest = problem["routes_by_dest"]
    cfg: BatteryConfig = problem["config"]
    t_start: float = problem["start_time"]

    # Orders with at least one feasible drone in their domain.
    active_orders = [o for o in orders if len(domains[o.order_id]) > 1]

    drone_orders: dict[str, list[Order]] = {d_id: [] for d_id in drone_map}
    best_drone_orders: dict[str, list[Order]] = {d_id: [] for d_id in drone_map}
    best_score: tuple[int, int, int] = (0, 0, 0)
    expanded_nodes = 0
    hit_limit = False

    # Memoize schedule feasibility checks by (drone_id, sorted_order_ids).
    schedule_cache: dict[tuple[str, tuple[str, ...]], list[Assignment] | None] = {}

    def check_drone_schedule(drone_id: str, candidate_orders: list[Order]) -> bool:
        key = (drone_id, tuple(sorted(o.order_id for o in candidate_orders)))
        if key not in schedule_cache:
            schedule_cache[key] = schedule_drone_trips(
                drone_map[drone_id],
                candidate_orders,
                routes_by_dest,
                start_time=t_start,
                config=cfg,
            )
        return schedule_cache[key] is not None

    def backtrack(remaining: list[Order], cur_score: tuple[int, int, int]) -> None:
        nonlocal best_score, best_drone_orders, expanded_nodes, hit_limit

        if hit_limit:
            return
        if expanded_nodes >= max_nodes:
            hit_limit = True
            return

        expanded_nodes += 1

        # Forward-check valid drones for every remaining order to get true MRV
        # and filter out orders that have 0 valid drones left in this subtree.
        valid_drones_map: dict[str, list[str]] = {}
        assignable_remaining: list[Order] = []
        for order in remaining:
            valid = [
                d_id
                for d_id in domains[order.order_id][:-1]
                if check_drone_schedule(d_id, drone_orders[d_id] + [order])
            ]
            if valid:
                valid_drones_map[order.order_id] = valid
                assignable_remaining.append(order)

        if not assignable_remaining:
            if cur_score > best_score:
                best_score = cur_score
                best_drone_orders = {d_id: list(lst) for d_id, lst in drone_orders.items()}
            return

        # Branch-and-bound upper bound: cur_score + all remaining assignable orders.
        rem_c, rem_u, rem_n = _score_counts(assignable_remaining)
        upper_bound = (cur_score[0] + rem_c, cur_score[1] + rem_u, cur_score[2] + rem_n)
        if upper_bound <= best_score:
            return

        # Variable selection: priority first, then MRV, then deadline, then order_id.
        chosen = min(
            assignable_remaining,
            key=lambda o: (
                PRIORITY_RANK[o.priority],
                len(valid_drones_map[o.order_id]),
                o.deadline,
                o.order_id,
            ),
        )
        next_remaining = [o for o in assignable_remaining if o.order_id != chosen.order_id]

        # Deterministic value ordering: try least-loaded feasible drones first, then unassigned.
        ordered_drones = sorted(
            valid_drones_map[chosen.order_id],
            key=lambda d_id: (len(drone_orders[d_id]), d_id),
        )

        add_c = 1 if chosen.priority == Priority.CRITICAL else 0
        add_u = 1 if chosen.priority == Priority.URGENT else 0
        add_n = 1 if chosen.priority == Priority.NORMAL else 0

        for d_id in ordered_drones:
            drone_orders[d_id].append(chosen)
            backtrack(
                next_remaining,
                (cur_score[0] + add_c, cur_score[1] + add_u, cur_score[2] + add_n),
            )
            drone_orders[d_id].pop()
            if hit_limit:
                return

        # Try "unassigned" last, only if remaining orders can still beat best_score.
        without_chosen_bound = (
            upper_bound[0] - add_c,
            upper_bound[1] - add_u,
            upper_bound[2] - add_n,
        )
        if without_chosen_bound > best_score:
            backtrack(next_remaining, cur_score)

    backtrack(active_orders, (0, 0, 0))

    # Build final Assignment objects from best_drone_orders.
    assignments: list[Assignment] = []
    assigned_order_ids: set[str] = set()
    for d_id in sorted(best_drone_orders):
        chosen_orders = best_drone_orders[d_id]
        if not chosen_orders:
            continue
        schedule = schedule_drone_trips(
            drone_map[d_id],
            chosen_orders,
            routes_by_dest,
            start_time=t_start,
            config=cfg,
        )
        if schedule is None:
            raise RuntimeError(f"Internal error: best schedule for {d_id} became invalid")
        assignments.extend(schedule)
        for item in schedule:
            assigned_order_ids.add(item.order_id)

    assignments.sort(key=lambda a: (a.departure_time, a.drone_id, a.order_id))

    unassigned_orders: list[UnassignedOrder] = []
    for order in orders:
        if order.order_id in assigned_order_ids:
            continue
        if order.order_id in standalone_reasons:
            reason = standalone_reasons[order.order_id]
        else:
            feasible_drones = domains[order.order_id][:-1]
            reason = explain_conflict_failure(feasible_drones, hit_limit=hit_limit)
        unassigned_orders.append(UnassignedOrder(order_id=order.order_id, reason=reason))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return CSPResult(
        assignments=assignments,
        unassigned_orders=unassigned_orders,
        algorithm="CSP + Backtracking + A*",
        execution_time_ms=elapsed_ms,
        expanded_nodes=expanded_nodes,
        search_completed=not hit_limit,
    )
