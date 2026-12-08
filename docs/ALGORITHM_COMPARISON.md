# Algorithm Comparison

- **Generated at**: `2026-12-08 18:09:36`
- **Python version**: `3.14.2`
- **Timing method**: Median of `200` repetitions per search (`time.perf_counter()`, in ms). Timings are machine-dependent.

## 1. `DEPOT` to Every Delivery Node

| Goal | Found | UCS Cost (km) | A* Cost (km) | UCS Expanded | A* Expanded | UCS Median (ms) | A* Median (ms) | Route / Failure |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `HOSP_1` | True | 6.434 | 6.434 | 8 | 3 | 0.1798 | 0.1623 | `DEPOT -> N1 -> HOSP_1` |
| `HOSP_2` | True | 6.434 | 6.434 | 9 | 3 | 0.2338 | 0.1513 | `DEPOT -> N2 -> HOSP_2` |
| `HOSP_3` | True | 8.078 | 8.078 | 14 | 3 | 0.2692 | 0.1536 | `DEPOT -> N1 -> HOSP_3` |
| `CLINIC_1` | True | 7.729 | 7.729 | 12 | 3 | 0.2547 | 0.2624 | `DEPOT -> N1 -> CLINIC_1` |
| `CLINIC_2` | True | 7.211 | 7.211 | 11 | 3 | 0.2935 | 0.2701 | `DEPOT -> N2 -> CLINIC_2` |
| `EMER_1` | True | 6.434 | 6.434 | 6 | 3 | 0.2193 | 0.2335 | `DEPOT -> N3 -> EMER_1` |
| `EMER_2` | True | 6.434 | 6.434 | 7 | 3 | 0.2191 | 0.2385 | `DEPOT -> N4 -> EMER_2` |
| `RURAL_1` | True | 7.848 | 7.848 | 13 | 3 | 0.2641 | 0.2483 | `DEPOT -> N3 -> RURAL_1` |
| `RURAL_2` | True | 6.434 | 6.434 | 10 | 3 | 0.2321 | 0.2073 | `DEPOT -> N2 -> RURAL_2` |
| `RURAL_3` | False | N/A | N/A | 14 | 14 | 0.1751 | 0.2161 | `no valid route from DEPOT to RURAL_3` |

- **UCS expanded nodes**: mean `10.40`, min `6`, max `14`
- **A\* expanded nodes**: mean `4.10`, min `3`, max `14`

## 2. All Unordered Pairs of Delivery Nodes

Evaluated over all `45` unordered pairs of the `10` delivery nodes (`36` reachable, `9` unreachable).

| Metric | UCS | A* |
| --- | ---: | ---: |
| Expanded nodes (mean) | 10.09 | 6.09 |
| Expanded nodes (min) | 2 | 2 |
| Expanded nodes (max) | 14 | 14 |
| Mean of 200-run median times (ms) | 0.1519 | 0.1640 |

- **Expanded-node comparison (all 45 pairs)**: A\* < UCS in `34` pairs, A\* == UCS in `11` pairs, A\* > UCS in `0` pairs.
- **Cost equality**: Verified `A* cost == UCS cost` for all `36` reachable pairs (max difference `0.0e+00` km).

## 3. Extra Blocked Edges and Unreachable Scenarios

| Scenario | Found | UCS Cost (km) | A* Cost (km) | UCS Expanded | A* Expanded | UCS Median (ms) | A* Median (ms) | Route / Failure |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| DEPOT -> HOSP_1 (block DEPOT-N1) | True | 10.434 | 10.434 | 13 | 4 | 0.1453 | 0.1571 | `DEPOT -> N4 -> N1 -> HOSP_1` |
| DEPOT -> CLINIC_1 (block DEPOT-N1, N4-N1) | True | 17.340 | 17.340 | 14 | 10 | 0.1208 | 0.1841 | `DEPOT -> N2 -> RURAL_2 -> HOSP_3 -> HOSP_1 -> CLINIC_1` |
| DEPOT -> RURAL_3 (unreachable) | False | N/A | N/A | 14 | 14 | 0.1606 | 0.1936 | `no valid route from DEPOT to RURAL_3` |
| DEPOT -> HOSP_1 (all DEPOT edges blocked) | False | N/A | N/A | 1 | 1 | 0.1124 | 0.1147 | `no valid route from DEPOT to HOSP_1` |

## 4. CSP + Backtracking + A* on Real Data

| Metric | Value |
| --- | --- |
| Algorithm | `CSP + Backtracking + A*` |
| Total orders | `20` |
| Assigned orders | `13` |
| Unassigned orders | `7` |
| Expanded nodes | `1941` |
| Execution time (ms) | `292.818` |
| Search completed | `True` |

## 5. Honest Reading

- Cost optimality: A* and UCS produced identical path costs on all 47 reachable searches (max absolute difference = 0.0e+00 km).
- DEPOT -> delivery nodes (10 total: 9 reachable, 1 unreachable): A* expanded fewer nodes than UCS on 9 targets, equal nodes on 1 targets, and more nodes on 0 targets (reachable-only: 9 fewer, 0 equal, 0 more).
- Unordered delivery pairs (45 total: 36 reachable, 9 unreachable): across reachable pairs, A* expanded fewer nodes on 34, equal nodes on 2 (e.g., HOSP_2 <-> RURAL_2, HOSP_3 <-> RURAL_2), and more nodes on 0.
- Unreachable targets: on all 9 unreachable delivery pairs and both unreachable scenarios (RURAL_3 and all-DEPOT-blocked), A* expanded the exact same number of nodes as UCS (9/9 equal on pairs) because both must exhaust the entire reachable component.
- Runtime: across the 45 unordered pairs (200-run medians), A* had a lower median runtime in 9 pairs and UCS was faster in 36 pairs (mean of medians: A* 0.1640 ms vs UCS 0.1519 ms). On a small graph, Euclidean heuristic computation can offset fewer node expansions.
