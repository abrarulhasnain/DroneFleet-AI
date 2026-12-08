# Test Report

- **Date**: `2026-12-08 18:03:36`
- **Python version**: `3.14.2` (`.venv\Scripts\python.exe` from `backend/`)
- **Result**: `84 passed, 1 warning in 8.01s` (timings are machine-dependent)

## Required Scenario Coverage Map

All 10 required scenarios were already covered by existing tests; no new tests were added.

| # | Required Scenario | Exact Test Function(s) | Added? | Reason / Failure Check |
| --- | --- | --- | :---: | --- |
| 1 | Normal feasible delivery | `test_csp_feasible_delivery`, `test_normal_feasible_delivery`, `test_simulation_normal_full_mission_matches_csp` | No | Verifies feasible assignment, `unassigned_orders == []`, and completed delivery |
| 2 | Package exceeds drone capacity | `test_csp_overweight_unassigned`, `test_overweight_order_rejected` | No | Asserts `"too heavy"` in `unassigned_orders[0].reason` |
| 3 | Insufficient battery | `test_csp_insufficient_battery_unassigned`, `test_insufficient_battery_rejected` | No | Asserts `"battery"` in `unassigned_orders[0].reason` |
| 4 | Direct route blocked | `test_astar_direct_edge_blocked_forces_detour`, `test_ucs_direct_edge_blocked_forces_detour`, `test_simulation_block_edge_detour_and_late_by_detour` | No | Verifies detour route is used and `late_by_detour` event is emitted if delayed |
| 5 | Destination unreachable | `test_csp_unreachable_unassigned`, `test_astar_rural_3_unreachable`, `test_ucs_rural_3_unreachable` | No | Asserts `"unreachable"` in `unassigned_orders[0].reason` and `failure_reason is not None` |
| 6 | Multiple critical orders | `test_csp_multiple_critical_orders_competing`, `test_csp_conflict_reason_feasible_alone_schedule_full` | No | Asserts exact `"feasible alone ... schedule is full"` `reason` for displaced order |
| 7 | All drones unavailable | `test_csp_all_drones_unavailable` | No | Asserts `"no available drones"` in `unassigned_orders[0].reason` |
| 8 | Deadline cannot be met | `test_csp_impossible_deadline_unassigned`, `test_deadline_missed_rejected` | No | Asserts `"deadline alone impossible"` / `"deadline"` in rejection reason |
| 9 | Drone already has an active mission | `test_csp_drone_with_active_mission_excluded`, `test_unavailable_drone_and_active_mission_rejected`, `test_simulation_no_two_active_missions_per_drone` | No | Asserts `"no available drones"` / `"active mission"` in rejection reason |
| 10 | All possible routes blocked | `test_astar_all_routes_from_depot_blocked`, `test_ucs_all_routes_from_depot_blocked`, `test_simulation_block_edge_no_route_fails_and_returns_home`, `test_simulation_block_edge_stranded_drone` | No | Asserts `failure_reason is not None` and `drone_stranded` when no return path exists |

## Full `pytest -v` Output

Command run from `backend/`:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

```text
============================= test session starts =============================
platform win32 -- Python 3.14.2, pytest-9.2.0, pluggy-1.7.0 -- E:\DroneFleet-AI\backend\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: E:\DroneFleet-AI\backend
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.16.0, timeout-2.4.0
timeout: 30.0s
timeout method: thread
timeout func_only: False
collecting ... collected 84 items

tests/test_api.py::test_initial_get_endpoints_without_simulation PASSED  [  1%]
tests/test_api.py::test_call_order_409_and_404_and_422_errors PASSED     [  2%]
tests/test_api.py::test_map_block_validation_and_pre_vs_live_behavior PASSED [  3%]
tests/test_api.py::test_full_flow_initialize_optimize_step_analytics PASSED [  4%]
tests/test_api.py::test_start_pause_reset_and_concurrent_gets PASSED     [  5%]
tests/test_api.py::test_analytics_honesty_before_step_after_completion_and_after_reset PASSED [  7%]
tests/test_astar.py::test_astar_normal_route PASSED                      [  8%]
tests/test_astar.py::test_astar_start_equals_goal PASSED                 [  9%]
tests/test_astar.py::test_astar_direct_edge_blocked_forces_detour PASSED [ 10%]
tests/test_astar.py::test_astar_rural_3_unreachable PASSED               [ 11%]
tests/test_astar.py::test_astar_all_routes_from_depot_blocked PASSED     [ 13%]
tests/test_astar.py::test_astar_restricted_node_never_in_route PASSED    [ 14%]
tests/test_astar.py::test_astar_unknown_node_raises_value_error PASSED   [ 15%]
tests/test_astar.py::test_astar_cost_matches_ucs_for_every_delivery_node PASSED [ 16%]
tests/test_astar.py::test_astar_skips_stale_heap_entries PASSED          [ 17%]
tests/test_battery.py::test_battery_formulas_and_timing PASSED           [ 19%]
tests/test_battery.py::test_battery_rejects_invalid_inputs PASSED        [ 20%]
tests/test_battery.py::test_normal_feasible_delivery PASSED              [ 21%]
tests/test_battery.py::test_start_before_release_time_waits_without_failure PASSED [ 22%]
tests/test_battery.py::test_overweight_order_rejected PASSED             [ 23%]
tests/test_battery.py::test_insufficient_battery_rejected PASSED         [ 25%]
tests/test_battery.py::test_exact_reserve_boundary PASSED                [ 26%]
tests/test_battery.py::test_deadline_missed_rejected PASSED              [ 27%]
tests/test_battery.py::test_unavailable_drone_and_active_mission_rejected PASSED [ 28%]
tests/test_battery.py::test_collects_all_failure_reasons PASSED          [ 29%]
tests/test_csp.py::test_csp_feasible_delivery PASSED                     [ 30%]
tests/test_csp.py::test_csp_overweight_unassigned PASSED                 [ 32%]
tests/test_csp.py::test_csp_insufficient_battery_unassigned PASSED       [ 33%]
tests/test_csp.py::test_csp_unreachable_unassigned PASSED                [ 34%]
tests/test_csp.py::test_csp_multiple_critical_orders_competing PASSED    [ 35%]
tests/test_csp.py::test_csp_all_drones_unavailable PASSED                [ 36%]
tests/test_csp.py::test_csp_impossible_deadline_unassigned PASSED        [ 38%]
tests/test_csp.py::test_csp_drone_with_active_mission_excluded PASSED    [ 39%]
tests/test_csp.py::test_csp_no_overlapping_trips PASSED                  [ 40%]
tests/test_csp.py::test_csp_no_order_assigned_twice PASSED               [ 41%]
tests/test_csp.py::test_csp_max_nodes_limit_respected PASSED             [ 42%]
tests/test_csp.py::test_csp_conflict_reason_feasible_alone_schedule_full PASSED [ 44%]
tests/test_csp.py::test_csp_search_limit_reason PASSED                   [ 45%]
tests/test_csp.py::test_csp_matches_bruteforce_on_real_subsets[order_ids0] PASSED [ 46%]
tests/test_csp.py::test_csp_matches_bruteforce_on_real_subsets[order_ids1] PASSED [ 47%]
tests/test_csp.py::test_csp_real_data_maximality_for_feasible_unassigned PASSED [ 48%]
tests/test_csp.py::test_csp_real_data_and_validate_every_constraint PASSED [ 50%]
tests/test_data.py::test_real_data_counts_and_constraints PASSED         [ 51%]
tests/test_data.py::test_edge_cases_present PASSED                       [ 52%]
tests/test_data.py::test_duplicate_drone_id_rejected PASSED              [ 53%]
tests/test_data.py::test_duplicate_order_id_rejected PASSED              [ 54%]
tests/test_data.py::test_unknown_destination_rejected PASSED             [ 55%]
tests/test_data.py::test_non_delivery_destination_rejected[DEPOT] PASSED [ 57%]
tests/test_data.py::test_non_delivery_destination_rejected[N1] PASSED    [ 58%]
tests/test_data.py::test_non_delivery_destination_rejected[RZ_1] PASSED  [ 59%]
tests/test_data.py::test_edge_with_unknown_node_rejected PASSED          [ 60%]
tests/test_data.py::test_blocked_edge_with_unknown_node_rejected PASSED  [ 61%]
tests/test_data.py::test_blocked_edge_must_match_existing_edge PASSED    [ 63%]
tests/test_data.py::test_blocked_edge_accepts_either_direction PASSED    [ 64%]
tests/test_data.py::test_invalid_model_field_rejected PASSED             [ 65%]
tests/test_database.py::test_tables_created PASSED                       [ 66%]
tests/test_database.py::test_simulation_id_continues_after_restart PASSED [ 67%]
tests/test_database.py::test_full_run_round_trip_and_history_endpoints PASSED [ 69%]
tests/test_database.py::test_reset_saves_pre_reset_snapshot_only_when_progress_made PASSED [ 70%]
tests/test_database.py::test_db_write_error_does_not_break_simulation_endpoints PASSED [ 71%]
tests/test_models.py::test_payload_limit PASSED                          [ 72%]
tests/test_models.py::test_invalid_battery_rejected PASSED               [ 73%]
tests/test_models.py::test_deadline_must_follow_release PASSED           [ 75%]
tests/test_models.py::test_mission_follows_allowed_states PASSED         [ 76%]
tests/test_models.py::test_failure_needs_reason PASSED                   [ 77%]
tests/test_simulation.py::test_simulation_normal_full_mission_matches_csp PASSED [ 78%]
tests/test_simulation.py::test_simulation_dt_independence PASSED         [ 79%]
tests/test_simulation.py::test_simulation_late_delivery_flagged PASSED   [ 80%]
tests/test_simulation.py::test_simulation_block_edge_detour_and_late_by_detour PASSED [ 82%]
tests/test_simulation.py::test_simulation_block_edge_no_route_fails_and_returns_home PASSED [ 83%]
tests/test_simulation.py::test_simulation_block_edge_stranded_drone PASSED [ 84%]
tests/test_simulation.py::test_simulation_block_edge_on_assigned_and_returning_missions PASSED [ 85%]
tests/test_simulation.py::test_simulation_reset_and_pause_resume PASSED  [ 86%]
tests/test_simulation.py::test_simulation_no_two_active_missions_per_drone PASSED [ 88%]
tests/test_simulation.py::test_simulation_real_data_csp_run PASSED       [ 89%]
tests/test_simulation.py::test_simulation_events_sorted_non_decreasing PASSED [ 90%]
tests/test_ucs.py::test_ucs_normal_route PASSED                          [ 91%]
tests/test_ucs.py::test_ucs_start_equals_goal PASSED                     [ 92%]
tests/test_ucs.py::test_ucs_direct_edge_blocked_forces_detour PASSED     [ 94%]
tests/test_ucs.py::test_ucs_rural_3_unreachable PASSED                   [ 95%]
tests/test_ucs.py::test_ucs_all_routes_from_depot_blocked PASSED         [ 96%]
tests/test_ucs.py::test_ucs_restricted_node_never_in_route PASSED        [ 97%]
tests/test_ucs.py::test_ucs_unknown_node_raises_value_error PASSED       [ 98%]
tests/test_ucs.py::test_ucs_skips_stale_heap_entries PASSED              [100%]

============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  E:\DroneFleet-AI\backend\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 84 passed, 1 warning in 8.01s ========================
```
