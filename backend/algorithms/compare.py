"""Compare UCS and A* on the simulated map and report CSP + Backtracking metrics.

Usage (from backend/):
    py -m algorithms.compare          # Print comparison report to stdout
    py -m algorithms.compare --write  # Print and write docs/ALGORITHM_COMPARISON.md
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from itertools import combinations
import math
from pathlib import Path
import platform
import statistics
import time

from algorithms.astar import astar
from algorithms.bfs import bfs
from algorithms.dfs import dfs
from algorithms.iddfs import iddfs, MAX_DEPTH
from algorithms.backtracking import solve_csp
from algorithms.graph import RouteResult
from algorithms.ucs import ucs
from simulation.loader import NON_DELIVERY_NODE_TYPES, load_all, load_map

REPEATS = 200
REPO_ROOT = Path(__file__).resolve().parents[2]
REPORT_PATH = REPO_ROOT / "docs" / "ALGORITHM_COMPARISON.md"


@dataclass
class PairBenchmark:
    label: str
    start: str
    goal: str
    found: bool
    ucs_cost: float
    astar_cost: float
    ucs_expanded: int
    astar_expanded: int
    ucs_median_ms: float
    astar_median_ms: float
    ucs_hops: int
    astar_hops: int
    route_str: str
    # Uninformed search results (BFS / DFS / IDDFS) on the same pair.
    bfs_found: bool
    bfs_cost: float
    bfs_hops: int
    bfs_expanded: int
    bfs_median_ms: float
    dfs_found: bool
    dfs_cost: float
    dfs_hops: int
    dfs_expanded: int
    dfs_median_ms: float
    iddfs_found: bool
    iddfs_cost: float
    iddfs_hops: int
    iddfs_expanded: int
    iddfs_median_ms: float


def _time_median_ms(fn, *args, repeats: int = REPEATS, **kwargs) -> float:
    samples_ms: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn(*args, **kwargs)
        samples_ms.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(samples_ms)


def benchmark_pair(
    map_data: dict,
    start: str,
    goal: str,
    label: str | None = None,
    extra_blocked_edges: list[list[str]] | None = None,
    repeats: int = REPEATS,
) -> PairBenchmark:
    """Run UCS, A*, BFS, DFS and IDDFS on (start, goal), time each, and report all results.

    UCS and A* are cost-optimal so their costs must agree when reachable.
    BFS, DFS and IDDFS are not cost-optimal; they are reported for comparison
    only (BFS gives fewest hops, DFS/IDDFS may give longer routes).
    """
    ucs_res = ucs(map_data, start, goal, extra_blocked_edges=extra_blocked_edges)
    astar_res = astar(map_data, start, goal, extra_blocked_edges=extra_blocked_edges)
    bfs_res = bfs(map_data, start, goal, extra_blocked_edges=extra_blocked_edges)
    dfs_res = dfs(map_data, start, goal, extra_blocked_edges=extra_blocked_edges)
    iddfs_res = iddfs(map_data, start, goal, extra_blocked_edges=extra_blocked_edges)

    assert ucs_res.found == astar_res.found, (
        f"Reachability mismatch for {start} -> {goal}: "
        f"UCS={ucs_res.found}, A*={astar_res.found}"
    )
    if ucs_res.found:
        assert math.isclose(ucs_res.cost, astar_res.cost, rel_tol=1e-9, abs_tol=1e-9), (
            f"Cost mismatch for {start} -> {goal}: "
            f"UCS={ucs_res.cost}, A*={astar_res.cost}"
        )

    ucs_median_ms = _time_median_ms(
        ucs, map_data, start, goal, repeats=repeats, extra_blocked_edges=extra_blocked_edges
    )
    astar_median_ms = _time_median_ms(
        astar, map_data, start, goal, repeats=repeats, extra_blocked_edges=extra_blocked_edges
    )
    bfs_median_ms = _time_median_ms(
        bfs, map_data, start, goal, repeats=repeats, extra_blocked_edges=extra_blocked_edges
    )
    dfs_median_ms = _time_median_ms(
        dfs, map_data, start, goal, repeats=repeats, extra_blocked_edges=extra_blocked_edges
    )
    iddfs_median_ms = _time_median_ms(
        iddfs, map_data, start, goal, repeats=repeats, extra_blocked_edges=extra_blocked_edges
    )

    route_str = (
        " -> ".join(astar_res.route)
        if astar_res.found
        else str(astar_res.failure_reason)
    )

    def _hops(res: RouteResult) -> int:
        return len(res.route) - 1 if res.found else 0

    return PairBenchmark(
        label=label or f"{start} -> {goal}",
        start=start,
        goal=goal,
        found=astar_res.found,
        ucs_cost=ucs_res.cost,
        astar_cost=astar_res.cost,
        ucs_expanded=ucs_res.expanded_nodes,
        astar_expanded=astar_res.expanded_nodes,
        ucs_median_ms=ucs_median_ms,
        astar_median_ms=astar_median_ms,
        ucs_hops=_hops(ucs_res),
        astar_hops=_hops(astar_res),
        route_str=route_str,
        bfs_found=bfs_res.found,
        bfs_cost=bfs_res.cost,
        bfs_hops=_hops(bfs_res),
        bfs_expanded=bfs_res.expanded_nodes,
        bfs_median_ms=bfs_median_ms,
        dfs_found=dfs_res.found,
        dfs_cost=dfs_res.cost,
        dfs_hops=_hops(dfs_res),
        dfs_expanded=dfs_res.expanded_nodes,
        dfs_median_ms=dfs_median_ms,
        iddfs_found=iddfs_res.found,
        iddfs_cost=iddfs_res.cost,
        iddfs_hops=_hops(iddfs_res),
        iddfs_expanded=iddfs_res.expanded_nodes,
        iddfs_median_ms=iddfs_median_ms,
    )


def _node_stats(values: list[int]) -> tuple[float, int, int]:
    return statistics.mean(values), min(values), max(values)


def _comparison_counts(rows: list[PairBenchmark]) -> tuple[int, int, int]:
    fewer = sum(1 for r in rows if r.astar_expanded < r.ucs_expanded)
    equal = sum(1 for r in rows if r.astar_expanded == r.ucs_expanded)
    more = sum(1 for r in rows if r.astar_expanded > r.ucs_expanded)
    return fewer, equal, more


def build_report() -> tuple[str, str]:
    """Run all benchmarks and return (console_text, markdown_text)."""
    run_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    py_version = platform.python_version()

    map_data, drones, orders = load_all()
    delivery_nodes = [
        node_id
        for node_id, info in map_data["nodes"].items()
        if info["type"] not in NON_DELIVERY_NODE_TYPES
    ]

    # 1. DEPOT to every delivery node
    depot_rows = [
        benchmark_pair(map_data, "DEPOT", goal, label=goal)
        for goal in delivery_nodes
    ]

    # 2. All unordered pairs of delivery nodes
    unordered_pairs = list(combinations(delivery_nodes, 2))
    pair_rows = [
        benchmark_pair(map_data, u, v, label=f"{u} <-> {v}")
        for u, v in unordered_pairs
    ]

    # 3. Extra blocked edges & unreachable scenarios
    scenario_rows = [
        benchmark_pair(
            map_data,
            "DEPOT",
            "HOSP_1",
            label="DEPOT -> HOSP_1 (block DEPOT-N1)",
            extra_blocked_edges=[["DEPOT", "N1"]],
        ),
        benchmark_pair(
            map_data,
            "DEPOT",
            "CLINIC_1",
            label="DEPOT -> CLINIC_1 (block DEPOT-N1, N4-N1)",
            extra_blocked_edges=[["DEPOT", "N1"], ["N4", "N1"]],
        ),
        benchmark_pair(
            map_data,
            "DEPOT",
            "RURAL_3",
            label="DEPOT -> RURAL_3 (unreachable)",
        ),
        benchmark_pair(
            map_data,
            "DEPOT",
            "HOSP_1",
            label="DEPOT -> HOSP_1 (all DEPOT edges blocked)",
            extra_blocked_edges=[
                ["DEPOT", "N1"],
                ["DEPOT", "N2"],
                ["DEPOT", "N3"],
                ["DEPOT", "N4"],
            ],
        ),
    ]

    # 4. CSP + Backtracking + A* on real data
    csp_res = solve_csp(map_data, drones, orders)

    # Computed summary statistics
    depot_reach = [r for r in depot_rows if r.found]
    depot_unreach = [r for r in depot_rows if not r.found]
    depot_ucs_mean, depot_ucs_min, depot_ucs_max = _node_stats(
        [r.ucs_expanded for r in depot_rows]
    )
    depot_astar_mean, depot_astar_min, depot_astar_max = _node_stats(
        [r.astar_expanded for r in depot_rows]
    )
    depot_fewer, depot_equal, depot_more = _comparison_counts(depot_rows)
    depot_reach_fewer, depot_reach_equal, depot_reach_more = _comparison_counts(depot_reach)

    pair_reach = [r for r in pair_rows if r.found]
    pair_unreach = [r for r in pair_rows if not r.found]
    pair_ucs_mean, pair_ucs_min, pair_ucs_max = _node_stats(
        [r.ucs_expanded for r in pair_rows]
    )
    pair_astar_mean, pair_astar_min, pair_astar_max = _node_stats(
        [r.astar_expanded for r in pair_rows]
    )
    pair_fewer, pair_equal, pair_more = _comparison_counts(pair_rows)
    pair_reach_fewer, pair_reach_equal, pair_reach_more = _comparison_counts(pair_reach)
    pair_unreach_fewer, pair_unreach_equal, pair_unreach_more = _comparison_counts(pair_unreach)

    all_reach = depot_reach + pair_reach + [r for r in scenario_rows if r.found]
    max_cost_diff = max(abs(r.ucs_cost - r.astar_cost) for r in all_reach)

    pair_ucs_med_mean = statistics.mean(r.ucs_median_ms for r in pair_rows)
    pair_astar_med_mean = statistics.mean(r.astar_median_ms for r in pair_rows)
    pair_astar_faster = sum(1 for r in pair_rows if r.astar_median_ms < r.ucs_median_ms)
    pair_ucs_faster = len(pair_rows) - pair_astar_faster

    equal_cost_pairs = [r for r in pair_reach if r.astar_expanded == r.ucs_expanded]
    equal_cost_examples = ", ".join(r.label for r in equal_cost_pairs[:3])

    # Build plain-text console output
    con: list[str] = []
    con.append(f"DroneFleet AI — Algorithm Comparison ({run_timestamp})")
    con.append(f"Python {py_version} | Repeats per search: {REPEATS} (median ms; timings are machine-dependent)")
    con.append("")
    con.append("1. DEPOT -> Every Delivery Node")
    header = (
        f"{'Goal':<10} {'Found':<6} {'UCS Cost':>9} {'A* Cost':>9} "
        f"{'UCS Exp':>8} {'A* Exp':>7} {'UCS ms':>8} {'A* ms':>8}  Route"
    )
    con.append(header)
    con.append("-" * len(header))
    for r in depot_rows:
        u_cost = f"{r.ucs_cost:.3f}" if r.found else "N/A"
        a_cost = f"{r.astar_cost:.3f}" if r.found else "N/A"
        con.append(
            f"{r.label:<10} {str(r.found):<6} {u_cost:>9} {a_cost:>9} "
            f"{r.ucs_expanded:>8} {r.astar_expanded:>7} "
            f"{r.ucs_median_ms:>8.4f} {r.astar_median_ms:>8.4f}  {r.route_str}"
        )
    con.append(
        f"Summary (all {len(depot_rows)} targets): "
        f"UCS expanded mean={depot_ucs_mean:.2f} (min={depot_ucs_min}, max={depot_ucs_max}) | "
        f"A* expanded mean={depot_astar_mean:.2f} (min={depot_astar_min}, max={depot_astar_max})"
    )
    con.append("")
    con.append(f"2. All Unordered Pairs of Delivery Nodes ({len(pair_rows)} pairs: {len(pair_reach)} reachable, {len(pair_unreach)} unreachable)")
    con.append(
        f"UCS expanded: mean={pair_ucs_mean:.2f}, min={pair_ucs_min}, max={pair_ucs_max} | "
        f"mean of 200-run medians={pair_ucs_med_mean:.4f} ms"
    )
    con.append(
        f"A*  expanded: mean={pair_astar_mean:.2f}, min={pair_astar_min}, max={pair_astar_max} | "
        f"mean of 200-run medians={pair_astar_med_mean:.4f} ms"
    )
    con.append(
        f"Expanded comparison (all {len(pair_rows)} pairs): "
        f"A* < UCS: {pair_fewer}, A* == UCS: {pair_equal}, A* > UCS: {pair_more}"
    )
    con.append("")
    con.append("3. Extra Blocked Edges & Unreachable Scenarios")
    s_header = (
        f"{'Scenario':<42} {'Found':<6} {'UCS Cost':>9} {'A* Cost':>9} "
        f"{'UCS Exp':>8} {'A* Exp':>7} {'UCS ms':>8} {'A* ms':>8}"
    )
    con.append(s_header)
    con.append("-" * len(s_header))
    for r in scenario_rows:
        u_cost = f"{r.ucs_cost:.3f}" if r.found else "N/A"
        a_cost = f"{r.astar_cost:.3f}" if r.found else "N/A"
        con.append(
            f"{r.label:<42} {str(r.found):<6} {u_cost:>9} {a_cost:>9} "
            f"{r.ucs_expanded:>8} {r.astar_expanded:>7} "
            f"{r.ucs_median_ms:>8.4f} {r.astar_median_ms:>8.4f}"
        )
    con.append("")
    con.append("4. CSP + Backtracking + A* on Real Data")
    con.append(
        f"Algorithm: {csp_res.algorithm} | "
        f"Assigned: {len(csp_res.assignments)}/{len(orders)} | "
        f"Unassigned: {len(csp_res.unassigned_orders)} | "
        f"Expanded nodes: {csp_res.expanded_nodes} | "
        f"Time: {csp_res.execution_time_ms:.3f} ms | "
        f"Search completed: {csp_res.search_completed}"
    )
    con.append("")
    con.append("5. All Five Algorithms: Cost, Hops, Expanded Nodes, Runtime")
    con.append("")

    def _mean(xs: list[float]) -> float:
        return statistics.mean(xs) if xs else 0.0

    t_header = (
        f"{'Algorithm':<16} {'Found pairs':>12} {'Avg cost':>10} {'Avg hops':>9} "
        f"{'Avg expanded':>13} {'Mean ms':>9} {'Optimal':>9} {'Complete':>10}"
    )
    con.append(t_header)
    con.append("-" * len(t_header))

    reachable = pair_reach
    all_pairs = pair_rows

    def summarize(
        name: str,
        found_rows: list[PairBenchmark],
        costs: list[float],
        hops: list[int],
        expanded_list: list[int],
        median_list: list[float],
        optimal: str,
        complete: str,
    ) -> None:
        con.append(
            f"{name:<16} {len(found_rows):>12} "
            f"{_mean(costs):>10.3f} {_mean(hops):>9.1f} "
            f"{_mean(expanded_list):>13.1f} {_mean(median_list):>9.4f} "
            f"{optimal:>9} {complete:>10}"
        )

    summarize(
        "UCS", reachable,
        [r.ucs_cost for r in reachable], [r.ucs_hops for r in reachable],
        [r.ucs_expanded for r in all_pairs], [r.ucs_median_ms for r in all_pairs],
        "Yes", "Yes",
    )
    summarize(
        "A\\*", reachable,
        [r.astar_cost for r in reachable], [r.astar_hops for r in reachable],
        [r.astar_expanded for r in all_pairs], [r.astar_median_ms for r in all_pairs],
        "Yes", "Yes",
    )
    summarize(
        "BFS", [r for r in reachable if r.bfs_found],
        [r.bfs_cost for r in reachable if r.bfs_found], [r.bfs_hops for r in reachable if r.bfs_found],
        [r.bfs_expanded for r in all_pairs], [r.bfs_median_ms for r in all_pairs],
        "No", "Yes",
    )
    summarize(
        "DFS", [r for r in reachable if r.dfs_found],
        [r.dfs_cost for r in reachable if r.dfs_found], [r.dfs_hops for r in reachable if r.dfs_found],
        [r.dfs_expanded for r in all_pairs], [r.dfs_median_ms for r in all_pairs],
        "No", "Yes",
    )
    summarize(
        "IDDFS", [r for r in reachable if r.iddfs_found],
        [r.iddfs_cost for r in reachable if r.iddfs_found],
        [r.iddfs_hops for r in reachable if r.iddfs_found],
        [r.iddfs_expanded for r in all_pairs], [r.iddfs_median_ms for r in all_pairs],
        "No", f"Yes (<= {MAX_DEPTH})",
    )
    con.append("")
    con.append("Notes on optimality and completeness:")
    con.append("- UCS: cost-optimal (expands by lowest accumulated cost) and complete on finite graphs.")
    con.append("- A\\*: cost-optimal with an admissible, consistent heuristic; complete on finite graphs.")
    con.append("- BFS: not cost-optimal, but finds the fewest hops; complete on finite graphs.")
    con.append("- DFS: not cost-optimal; complete on finite graphs (visited set prevents cycles).")
    con.append("- IDDFS: not cost-optimal; complete up to MAX_DEPTH; re-expands nodes across depth limits.")
    con.append("")
    con.append("6. Honest Reading (computed from results)")
    honest_lines = [
        f"- Cost optimality: A* and UCS produced identical path costs on all {len(all_reach)} reachable searches (max absolute difference = {max_cost_diff:.1e} km).",
        f"- DEPOT -> delivery nodes ({len(depot_rows)} total: {len(depot_reach)} reachable, {len(depot_unreach)} unreachable): A* expanded fewer nodes than UCS on {depot_fewer} targets, equal nodes on {depot_equal} targets, and more nodes on {depot_more} targets (reachable-only: {depot_reach_fewer} fewer, {depot_reach_equal} equal, {depot_reach_more} more).",
        f"- Unordered delivery pairs ({len(pair_rows)} total: {len(pair_reach)} reachable, {len(pair_unreach)} unreachable): across reachable pairs, A* expanded fewer nodes on {pair_reach_fewer}, equal nodes on {pair_reach_equal}"
        + (f" (e.g., {equal_cost_examples})" if equal_cost_examples else "")
        + f", and more nodes on {pair_reach_more}.",
        f"- Unreachable targets: on all {len(pair_unreach)} unreachable delivery pairs and both unreachable scenarios (RURAL_3 and all-DEPOT-blocked), A* expanded the exact same number of nodes as UCS ({pair_unreach_equal}/{len(pair_unreach)} equal on pairs) because both must exhaust the entire reachable component.",
        f"- Runtime: across the {len(pair_rows)} unordered pairs (200-run medians), A* had a lower median runtime in {pair_astar_faster} pairs and UCS was faster in {pair_ucs_faster} pairs (mean of medians: A* {pair_astar_med_mean:.4f} ms vs UCS {pair_ucs_med_mean:.4f} ms). On a small graph, Euclidean heuristic computation can offset fewer node expansions.",
    ]
    con.extend(honest_lines)

    # Build Markdown report
    md: list[str] = []
    md.append("# Algorithm Comparison")
    md.append("")
    md.append(f"- **Generated at**: `{run_timestamp}`")
    md.append(f"- **Python version**: `{py_version}`")
    md.append(f"- **Timing method**: Median of `{REPEATS}` repetitions per search (`time.perf_counter()`, in ms). Timings are machine-dependent.")
    md.append("")
    md.append("## 1. `DEPOT` to Every Delivery Node")
    md.append("")
    md.append("| Goal | Found | UCS Cost (km) | A* Cost (km) | UCS Expanded | A* Expanded | UCS Median (ms) | A* Median (ms) | Route / Failure |")
    md.append("| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for r in depot_rows:
        u_cost = f"{r.ucs_cost:.3f}" if r.found else "N/A"
        a_cost = f"{r.astar_cost:.3f}" if r.found else "N/A"
        md.append(
            f"| `{r.label}` | {r.found} | {u_cost} | {a_cost} | "
            f"{r.ucs_expanded} | {r.astar_expanded} | "
            f"{r.ucs_median_ms:.4f} | {r.astar_median_ms:.4f} | `{r.route_str}` |"
        )
    md.append("")
    md.append(
        f"- **UCS expanded nodes**: mean `{depot_ucs_mean:.2f}`, min `{depot_ucs_min}`, max `{depot_ucs_max}`"
    )
    md.append(
        f"- **A\\* expanded nodes**: mean `{depot_astar_mean:.2f}`, min `{depot_astar_min}`, max `{depot_astar_max}`"
    )
    md.append("")
    md.append("## 2. All Unordered Pairs of Delivery Nodes")
    md.append("")
    md.append(
        f"Evaluated over all `{len(pair_rows)}` unordered pairs of the `{len(delivery_nodes)}` delivery nodes "
        f"(`{len(pair_reach)}` reachable, `{len(pair_unreach)}` unreachable)."
    )
    md.append("")
    md.append("| Metric | UCS | A* |")
    md.append("| --- | ---: | ---: |")
    md.append(f"| Expanded nodes (mean) | {pair_ucs_mean:.2f} | {pair_astar_mean:.2f} |")
    md.append(f"| Expanded nodes (min) | {pair_ucs_min} | {pair_astar_min} |")
    md.append(f"| Expanded nodes (max) | {pair_ucs_max} | {pair_astar_max} |")
    md.append(f"| Mean of 200-run median times (ms) | {pair_ucs_med_mean:.4f} | {pair_astar_med_mean:.4f} |")
    md.append("")
    md.append(
        f"- **Expanded-node comparison (all {len(pair_rows)} pairs)**: "
        f"A\\* < UCS in `{pair_fewer}` pairs, A\\* == UCS in `{pair_equal}` pairs, A\\* > UCS in `{pair_more}` pairs."
    )
    md.append(
        f"- **Cost equality**: Verified `A* cost == UCS cost` for all `{len(pair_reach)}` reachable pairs (max difference `{max_cost_diff:.1e}` km)."
    )
    md.append("")
    md.append("## 3. Extra Blocked Edges and Unreachable Scenarios")
    md.append("")
    md.append("| Scenario | Found | UCS Cost (km) | A* Cost (km) | UCS Expanded | A* Expanded | UCS Median (ms) | A* Median (ms) | Route / Failure |")
    md.append("| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for r in scenario_rows:
        u_cost = f"{r.ucs_cost:.3f}" if r.found else "N/A"
        a_cost = f"{r.astar_cost:.3f}" if r.found else "N/A"
        md.append(
            f"| {r.label} | {r.found} | {u_cost} | {a_cost} | "
            f"{r.ucs_expanded} | {r.astar_expanded} | "
            f"{r.ucs_median_ms:.4f} | {r.astar_median_ms:.4f} | `{r.route_str}` |"
        )
    md.append("")
    md.append("## 4. CSP + Backtracking + A* on Real Data")
    md.append("")
    md.append("| Metric | Value |")
    md.append("| --- | --- |")
    md.append(f"| Algorithm | `{csp_res.algorithm}` |")
    md.append(f"| Total orders | `{len(orders)}` |")
    md.append(f"| Assigned orders | `{len(csp_res.assignments)}` |")
    md.append(f"| Unassigned orders | `{len(csp_res.unassigned_orders)}` |")
    md.append(f"| Expanded nodes | `{csp_res.expanded_nodes}` |")
    md.append(f"| Execution time (ms) | `{csp_res.execution_time_ms:.3f}` |")
    md.append(f"| Search completed | `{csp_res.search_completed}` |")
    md.append("")
    md.append("## 5. All Five Algorithms: Cost, Hops, Expanded Nodes, Runtime")
    md.append("")
    md.append(
        "| Algorithm | Found pairs | Avg cost (km) | Avg hops | Avg expanded | Mean median (ms) | Optimal cost? | Complete? |"
    )
    md.append("| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")

    def _mean(xs: list[float]) -> float:
        return statistics.mean(xs) if xs else 0.0

    reachable = pair_reach
    all_pairs = pair_rows

    def md_row(name, found_rows, costs, hops, expanded_list, median_list, optimal, complete):
        md.append(
            f"| {name} | {len(found_rows)} | {_mean(costs):.3f} | {_mean(hops):.1f} | "
            f"{_mean(expanded_list):.1f} | {_mean(median_list):.4f} | {optimal} | {complete} |"
        )

    md_row(
        "UCS", reachable,
        [r.ucs_cost for r in reachable], [r.ucs_hops for r in reachable],
        [r.ucs_expanded for r in all_pairs], [r.ucs_median_ms for r in all_pairs],
        "Yes", "Yes",
    )
    md_row(
        "A*", reachable,
        [r.astar_cost for r in reachable], [r.astar_hops for r in reachable],
        [r.astar_expanded for r in all_pairs], [r.astar_median_ms for r in all_pairs],
        "Yes", "Yes",
    )
    md_row(
        "BFS", [r for r in reachable if r.bfs_found],
        [r.bfs_cost for r in reachable if r.bfs_found], [r.bfs_hops for r in reachable if r.bfs_found],
        [r.bfs_expanded for r in all_pairs], [r.bfs_median_ms for r in all_pairs],
        "No", "Yes",
    )
    md_row(
        "DFS", [r for r in reachable if r.dfs_found],
        [r.dfs_cost for r in reachable if r.dfs_found], [r.dfs_hops for r in reachable if r.dfs_found],
        [r.dfs_expanded for r in all_pairs], [r.dfs_median_ms for r in all_pairs],
        "No", "Yes",
    )
    md_row(
        "IDDFS", [r for r in reachable if r.iddfs_found],
        [r.iddfs_cost for r in reachable if r.iddfs_found],
        [r.iddfs_hops for r in reachable if r.iddfs_found],
        [r.iddfs_expanded for r in all_pairs], [r.iddfs_median_ms for r in all_pairs],
        "No", f"Yes (<= {MAX_DEPTH})",
    )
    md.append("")
    md.append("**Notes on optimality and completeness.**")
    md.append("- **UCS**: cost-optimal (expands by lowest accumulated cost) and complete on finite graphs.")
    md.append("- **A\\***: cost-optimal with an admissible, consistent heuristic; complete on finite graphs.")
    md.append("- **BFS**: not cost-optimal, but finds the fewest hops; complete on finite graphs.")
    md.append("- **DFS**: not cost-optimal; complete on finite graphs (visited set prevents cycles).")
    md.append("- **IDDFS**: not cost-optimal; complete up to MAX_DEPTH; re-expands nodes across depth limits.")
    md.append("")
    md.append("## 6. Honest Reading")
    md.append("")
    md.extend(honest_lines)
    md.append("")

    return "\n".join(con), "\n".join(md)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare UCS, A*, and CSP + Backtracking.")
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write the markdown report to docs/ALGORITHM_COMPARISON.md",
    )
    args = parser.parse_args()

    console_text, markdown_text = build_report()
    print(console_text)

    if args.write:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(markdown_text, encoding="utf-8")
        print(f"\nWrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
