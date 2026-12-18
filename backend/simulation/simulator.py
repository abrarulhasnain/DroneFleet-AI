"""Discrete-event / continuous-time drone fleet simulator."""
from copy import deepcopy
from dataclasses import dataclass

from algorithms.csp import Assignment, CSPResult
from algorithms.graph import euclidean_distance
from algorithms.registry import get_route_algorithm
from simulation.battery import BatteryConfig, charging_minutes, leg_energy, travel_minutes
from simulation.drone import Drone, DroneStatus
from simulation.mission import Mission, MissionState
from simulation.order import Order, OrderStatus

EPS = 1e-9


@dataclass
class _MissionRuntime:
    """Internal runtime tracking for one scheduled mission."""

    mission: Mission
    assignment: Assignment
    outbound_route: list[str]
    return_route: list[str]
    delivered_at: float | None = None
    late: bool = False
    energy_used: float = 0.0
    distance_flown: float = 0.0


@dataclass
class _FlightLeg:
    """Active flight state along a node-to-node A* route."""

    route: list[str]
    seg_idx: int
    seg_progress_km: float
    payload_kg: float
    mission_id: str | None  # None when a failed mission's drone is returning empty to DEPOT


def _route_uses_edge(route: list[str], blocked_edge: tuple[str, str]) -> bool:
    """Return True if any consecutive node pair in route matches blocked_edge."""
    for a, b in zip(route, route[1:]):
        if tuple(sorted((a, b))) == blocked_edge:
            return True
    return False


class Simulator:
    """Deterministic, dt-independent simulator for CSP-scheduled drone missions.

    Positions, arrivals, energy consumption, and charging are computed analytically
    over exact event sub-intervals, so step(dt) produces identical outcomes for any dt.
    """

    def __init__(
        self,
        map_data: dict,
        drones: list[Drone],
        orders: list[Order],
        csp_result: CSPResult,
        config: BatteryConfig | None = None,
        route_algorithm: str = "astar",
    ) -> None:
        self._initial_map = deepcopy(map_data)
        self._initial_drones = [d.model_copy(deep=True) for d in drones]
        self._initial_orders = [o.model_copy(deep=True) for o in orders]
        self._csp_result = deepcopy(csp_result)
        self.config = config or BatteryConfig()
        self.route_algorithm = route_algorithm
        self._route_fn = get_route_algorithm(route_algorithm)

        self.map_data: dict = {}
        self.drones: dict[str, Drone] = {}
        self.orders: dict[str, Order] = {}
        self.missions: dict[str, _MissionRuntime] = {}
        self._drone_queues: dict[str, list[str]] = {}
        self._active_flights: dict[str, _FlightLeg] = {}
        self._drone_free_time: dict[str, float] = {}
        self._pre_charging: set[str] = set()
        self.events: list[dict] = []
        self.current_time: float = 0.0
        self.paused: bool = False

        self.reset()

    def reset(self) -> None:
        """Restore the simulator to its initial pre-run state."""
        self.map_data = deepcopy(self._initial_map)
        self.drones = {
            d.drone_id: d.model_copy(deep=True) for d in self._initial_drones
        }
        self.orders = {
            o.order_id: o.model_copy(deep=True) for o in self._initial_orders
        }
        self.missions = {}
        self._drone_queues = {d_id: [] for d_id in self.drones}
        self._active_flights = {}
        self._drone_free_time = {d_id: 0.0 for d_id in self.drones}
        self._pre_charging = set()
        self.events = []
        self.current_time = 0.0
        self.paused = False

        for u in self._csp_result.unassigned_orders:
            if u.order_id in self.orders:
                self.orders[u.order_id].status = OrderStatus.UNASSIGNED
                self.orders[u.order_id].unassigned_reason = u.reason

        sorted_assignments = sorted(
            self._csp_result.assignments,
            key=lambda a: (a.departure_time, a.drone_id, a.order_id),
        )
        for idx, assignment in enumerate(sorted_assignments, start=1):
            mission_id = f"M{idx}"
            mission = Mission(
                mission_id=mission_id,
                order_id=assignment.order_id,
                drone_id=assignment.drone_id,
            )
            mission.move_to(MissionState.ASSIGNED)
            self.missions[mission_id] = _MissionRuntime(
                mission=mission,
                assignment=deepcopy(assignment),
                outbound_route=list(assignment.route),
                return_route=list(assignment.return_route),
            )
            self._drone_queues[assignment.drone_id].append(mission_id)

            order = self.orders[assignment.order_id]
            order.status = OrderStatus.ASSIGNED
            order.assigned_drone_id = assignment.drone_id

        # If a drone's first mission requires pre-charging from initial battery to 100%,
        # start it in CHARGING state at t=0 so it reaches 100% by departure_time.
        for d_id, queue in self._drone_queues.items():
            if not queue:
                continue
            drone = self.drones[d_id]
            first_rt = self.missions[queue[0]]
            if (
                drone.battery - first_rt.assignment.estimated_energy + EPS
                < self.config.safety_reserve
            ):
                drone.status = DroneStatus.CHARGING
                self._pre_charging.add(d_id)

    def pause(self) -> None:
        """Pause simulation stepping."""
        self.paused = True

    def resume(self) -> None:
        """Resume simulation stepping."""
        self.paused = False

    def _log(self, time_val: float, event_type: str, message: str) -> None:
        self.events.append({"time": time_val, "type": event_type, "message": message})
        # Stable sort keeps insertion order for events at the same timestamp.
        self.events.sort(key=lambda e: e["time"])

    def _next_mission_for_drone(self, drone_id: str) -> _MissionRuntime | None:
        for m_id in self._drone_queues[drone_id]:
            rt = self.missions[m_id]
            if rt.mission.state == MissionState.ASSIGNED:
                return rt
        return None

    def _start_mission(self, drone: Drone, rt: _MissionRuntime, t: float) -> None:
        rt.mission.move_to(MissionState.DISPATCHING)
        rt.mission.move_to(MissionState.DELIVERING)
        drone.status = DroneStatus.DELIVERING
        drone.current_mission_id = rt.mission.mission_id

        order = self.orders[rt.mission.order_id]
        order.status = OrderStatus.IN_TRANSIT

        self._active_flights[drone.drone_id] = _FlightLeg(
            route=list(rt.outbound_route),
            seg_idx=0,
            seg_progress_km=0.0,
            payload_kg=order.weight_kg,
            mission_id=rt.mission.mission_id,
        )
        self._log(
            t,
            "dispatch",
            f"Drone {drone.drone_id} departed for {order.order_id} ({order.destination})",
        )

    def _advance_drone(self, drone: Drone, t_start: float, t_end: float) -> None:
        t_curr = t_start
        nodes = self.map_data["nodes"]

        while t_curr < t_end - EPS:
            if drone.status == DroneStatus.UNAVAILABLE:
                break

            if drone.status == DroneStatus.CHARGING:
                charge_dur = charging_minutes(drone.battery, 100.0, config=self.config)
                if t_curr + charge_dur <= t_end + EPS:
                    t_curr += charge_dur
                    drone.battery = 100.0
                    drone.status = DroneStatus.AVAILABLE
                    self._drone_free_time[drone.drone_id] = t_curr
                    self._pre_charging.discard(drone.drone_id)
                    self._log(t_curr, "charged", f"Drone {drone.drone_id} recharged to 100%")
                    continue
                else:
                    dt_charge = t_end - t_curr
                    drone.battery = min(
                        100.0, drone.battery + dt_charge * self.config.charge_rate
                    )
                    break

            if drone.status in (DroneStatus.AVAILABLE, DroneStatus.ASSIGNED):
                nxt = self._next_mission_for_drone(drone.drone_id)
                if nxt is None:
                    break
                dep_time = max(
                    nxt.assignment.departure_time, self._drone_free_time[drone.drone_id]
                )
                if t_end + EPS < dep_time:
                    break
                if t_curr < dep_time:
                    t_curr = dep_time
                self._start_mission(drone, nxt, t_curr)
                continue

            if drone.status in (DroneStatus.DELIVERING, DroneStatus.RETURNING):
                leg = self._active_flights.get(drone.drone_id)
                if leg is None or leg.seg_idx >= len(leg.route) - 1:
                    break

                u = leg.route[leg.seg_idx]
                v = leg.route[leg.seg_idx + 1]
                seg_km = euclidean_distance(nodes, u, v)
                rem_km = max(0.0, seg_km - leg.seg_progress_km)
                seg_time = travel_minutes(rem_km, drone.speed_kmh)

                if t_curr + seg_time <= t_end + EPS:
                    t_curr += seg_time
                    energy = leg_energy(rem_km, weight_kg=leg.payload_kg, config=self.config)
                    drone.battery = max(0.0, drone.battery - energy)
                    drone.current_position = (float(nodes[v]["x"]), float(nodes[v]["y"]))

                    if leg.mission_id is not None:
                        rt = self.missions[leg.mission_id]
                        rt.energy_used += energy
                        rt.distance_flown += rem_km

                    leg.seg_idx += 1
                    leg.seg_progress_km = 0.0

                    if leg.seg_idx == len(leg.route) - 1:
                        self._finish_leg(drone, leg, t_curr)
                    continue
                else:
                    dt_fly = t_end - t_curr
                    dist_moved = drone.speed_kmh * (dt_fly / 60.0)
                    leg.seg_progress_km += dist_moved
                    energy = leg_energy(
                        dist_moved, weight_kg=leg.payload_kg, config=self.config
                    )
                    drone.battery = max(0.0, drone.battery - energy)

                    if leg.mission_id is not None:
                        rt = self.missions[leg.mission_id]
                        rt.energy_used += energy
                        rt.distance_flown += dist_moved

                    frac = leg.seg_progress_km / seg_km if seg_km > 0 else 1.0
                    ux, uy = nodes[u]["x"], nodes[u]["y"]
                    vx, vy = nodes[v]["x"], nodes[v]["y"]
                    drone.current_position = (
                        float(ux + frac * (vx - ux)),
                        float(uy + frac * (vy - uy)),
                    )
                    break

            break

    def _finish_leg(self, drone: Drone, leg: _FlightLeg, t_curr: float) -> None:
        if leg.mission_id is None:
            # Drone finished returning empty to DEPOT after a failed outbound mission.
            self._active_flights.pop(drone.drone_id, None)
            self._drone_free_time[drone.drone_id] = t_curr
            if drone.battery < 100.0 - EPS:
                drone.status = DroneStatus.CHARGING
            else:
                drone.status = DroneStatus.AVAILABLE
            return

        rt = self.missions[leg.mission_id]
        order = self.orders[rt.mission.order_id]

        if drone.status == DroneStatus.DELIVERING:
            rt.delivered_at = t_curr
            rt.late = t_curr > order.deadline + EPS
            order.status = OrderStatus.DELIVERED
            self._log(
                t_curr,
                "delivered",
                f"Order {order.order_id} delivered by {drone.drone_id} at {order.destination}",
            )
            if rt.late:
                self._log(
                    t_curr,
                    "late_delivery",
                    f"Order {order.order_id} delivered late ({t_curr:.2f} > {order.deadline})",
                )

            rt.mission.move_to(MissionState.RETURNING)
            drone.status = DroneStatus.RETURNING
            self._active_flights[drone.drone_id] = _FlightLeg(
                route=list(rt.return_route),
                seg_idx=0,
                seg_progress_km=0.0,
                payload_kg=0.0,
                mission_id=rt.mission.mission_id,
            )
        elif drone.status == DroneStatus.RETURNING:
            rt.mission.move_to(MissionState.COMPLETED)
            drone.current_mission_id = None
            self._active_flights.pop(drone.drone_id, None)
            self._drone_free_time[drone.drone_id] = t_curr
            self._log(
                t_curr,
                "completed",
                f"Mission {rt.mission.mission_id} ({order.order_id}) completed by {drone.drone_id}",
            )
            if drone.battery < 100.0 - EPS:
                drone.status = DroneStatus.CHARGING
            else:
                drone.status = DroneStatus.AVAILABLE

    def step(self, dt_minutes: float) -> dict:
        """Advance simulated time by dt_minutes (no-op if paused)."""
        if dt_minutes <= 0:
            raise ValueError("dt_minutes must be greater than 0")
        if self.paused:
            return self.get_state()

        t_start = self.current_time
        t_end = t_start + float(dt_minutes)
        for d_id in sorted(self.drones):
            self._advance_drone(self.drones[d_id], t_start, t_end)
        self.current_time = t_end
        return self.get_state()

    def is_done(self) -> bool:
        """Return True when all missions are terminal and no drone is flying or charging."""
        terminal = {MissionState.COMPLETED, MissionState.FAILED}
        if any(rt.mission.state not in terminal for rt in self.missions.values()):
            return False
        if self._active_flights:
            return False
        if any(d.status == DroneStatus.CHARGING for d in self.drones.values()):
            return False
        return True

    def run_until_done(self, dt_minutes: float = 0.5, max_steps: int = 10000) -> dict:
        """Step the simulation until all missions finish and drones recharge."""
        if self.paused:
            raise RuntimeError("Cannot run_until_done while simulator is paused")
        steps = 0
        while not self.is_done() and steps < max_steps:
            self.step(dt_minutes)
            steps += 1
        return self.get_state()

    def _replan_from_node(
        self, leg: _FlightLeg
    ) -> tuple[str, list[str], float, float]:
        """Return (replan_node, prefix_nodes, rem_edge_km, rem_edge_energy).

        If the drone is mid-edge, it finishes the current edge to the next node
        and replans from there.
        """
        nodes = self.map_data["nodes"]
        u = leg.route[leg.seg_idx]
        v = leg.route[leg.seg_idx + 1]
        if leg.seg_progress_km <= EPS:
            return u, [], 0.0, 0.0
        seg_km = euclidean_distance(nodes, u, v)
        rem_km = max(0.0, seg_km - leg.seg_progress_km)
        rem_energy = leg_energy(rem_km, weight_kg=leg.payload_kg, config=self.config)
        return v, [u, v], rem_km, rem_energy

    def _fail_outbound_and_recover_drone(
        self, drone: Drone, rt: _MissionRuntime, leg: _FlightLeg, reason: str
    ) -> None:
        """Fail an active outbound mission and send the drone home if a route exists.

        If no route back to DEPOT exists, mark the drone UNAVAILABLE (stranded).
        """
        order = self.orders[rt.mission.order_id]
        rt.mission.move_to(MissionState.FAILED, reason=reason)
        order.status = OrderStatus.FAILED
        drone.current_mission_id = None
        self._log(
            self.current_time,
            "mission_failed",
            f"Mission {rt.mission.mission_id} ({order.order_id}) failed: {reason}",
        )

        next_node, prefix, _, _ = self._replan_from_node(leg)
        home_res = self._route_fn(self.map_data, next_node, "DEPOT")
        if home_res.found:
            ret_route = (prefix + home_res.route[1:]) if prefix else list(home_res.route)
            if len(ret_route) == 1:
                # Already at DEPOT
                self._active_flights.pop(drone.drone_id, None)
                self._drone_free_time[drone.drone_id] = self.current_time
                drone.status = (
                    DroneStatus.CHARGING
                    if drone.battery < 100.0 - EPS
                    else DroneStatus.AVAILABLE
                )
            else:
                drone.status = DroneStatus.RETURNING
                self._active_flights[drone.drone_id] = _FlightLeg(
                    route=ret_route,
                    seg_idx=0,
                    seg_progress_km=leg.seg_progress_km if prefix else 0.0,
                    payload_kg=0.0,
                    mission_id=None,
                )
        else:
            self._active_flights.pop(drone.drone_id, None)
            drone.status = DroneStatus.UNAVAILABLE
            self._log(
                self.current_time,
                "drone_stranded",
                f"Drone {drone.drone_id} stranded at {next_node}: no route to DEPOT",
            )

    def block_edge(self, node_a: str, node_b: str) -> None:
        """Block an edge and replan affected active and pending missions with A*."""
        nodes = self.map_data["nodes"]
        if node_a not in nodes or node_b not in nodes:
            raise ValueError(f"Unknown node in blocked edge: ({node_a}, {node_b})")

        blocked_key = tuple(sorted((node_a, node_b)))
        blocked_list = self.map_data.setdefault("blocked_edges", [])
        if not any(tuple(sorted((e[0], e[1]))) == blocked_key for e in blocked_list):
            blocked_list.append([node_a, node_b])
        self._log(
            self.current_time, "edge_blocked", f"Edge {node_a}-{node_b} blocked"
        )

        # 1. Replan active flying missions (DELIVERING and RETURNING).
        for d_id in sorted(list(self._active_flights)):
            leg = self._active_flights.get(d_id)
            if leg is None:
                continue
            drone = self.drones[d_id]

            if leg.mission_id is None:
                # Empty return after a failed mission.
                if _route_uses_edge(leg.route[leg.seg_idx :], blocked_key):
                    next_node, prefix, _, _ = self._replan_from_node(leg)
                    home_res = self._route_fn(self.map_data, next_node, "DEPOT")
                    if home_res.found:
                        new_ret = (
                            prefix + home_res.route[1:]
                            if prefix
                            else list(home_res.route)
                        )
                        leg.route = new_ret
                        leg.seg_idx = 0
                        if not prefix:
                            leg.seg_progress_km = 0.0
                    else:
                        self._active_flights.pop(d_id, None)
                        drone.status = DroneStatus.UNAVAILABLE
                        self._log(
                            self.current_time,
                            "drone_stranded",
                            f"Drone {d_id} stranded at {next_node}: no route to DEPOT",
                        )
                continue

            rt = self.missions[leg.mission_id]
            order = self.orders[rt.mission.order_id]

            if rt.mission.state in (MissionState.DISPATCHING, MissionState.DELIVERING):
                out_affected = _route_uses_edge(leg.route[leg.seg_idx :], blocked_key)
                ret_affected = _route_uses_edge(rt.return_route, blocked_key)
                if not out_affected and not ret_affected:
                    continue

                next_node, prefix, _, rem_edge_energy = self._replan_from_node(leg)
                out_res = (
                    self._route_fn(self.map_data, next_node, order.destination)
                    if out_affected
                    else None
                )
                if out_affected and not out_res.found:
                    self._fail_outbound_and_recover_drone(
                        drone, rt, leg, f"no route to {order.destination} after edge block"
                    )
                    continue

                if out_affected:
                    new_out = (
                        prefix + out_res.route[1:] if prefix else list(out_res.route)
                    )
                    out_tail_cost = out_res.cost
                else:
                    # Keep remaining outbound route intact.
                    new_out = list(leg.route[leg.seg_idx :])
                    out_tail_cost = sum(
                        euclidean_distance(nodes, a, b)
                        for a, b in zip(new_out, new_out[1:])
                    )
                    if prefix:
                        # Subtract already flown progress on the first edge.
                        out_tail_cost -= leg.seg_progress_km

                ret_res = (
                    self._route_fn(self.map_data, order.destination, "DEPOT")
                    if ret_affected
                    else None
                )
                if ret_affected and not ret_res.found:
                    self._fail_outbound_and_recover_drone(
                        drone, rt, leg, "no return route to DEPOT after edge block"
                    )
                    continue

                new_ret = list(ret_res.route) if ret_affected else list(rt.return_route)
                ret_cost = (
                    ret_res.cost
                    if ret_affected
                    else sum(
                        euclidean_distance(nodes, a, b)
                        for a, b in zip(new_ret, new_ret[1:])
                    )
                )

                needed_energy = (
                    (rem_edge_energy if out_affected else 0.0)
                    + leg_energy(out_tail_cost, weight_kg=order.weight_kg, config=self.config)
                    + leg_energy(ret_cost, weight_kg=0.0, config=self.config)
                )
                if drone.battery - needed_energy + EPS < self.config.safety_reserve:
                    self._fail_outbound_and_recover_drone(
                        drone,
                        rt,
                        leg,
                        "insufficient battery for detour while preserving safety reserve",
                    )
                    continue

                leg.route = new_out
                leg.seg_idx = 0
                if out_affected and not prefix:
                    leg.seg_progress_km = 0.0
                rt.return_route = new_ret
                self._log(
                    self.current_time,
                    "replanned",
                    f"Replanned active mission {rt.mission.mission_id} ({order.order_id})",
                )

            elif rt.mission.state == MissionState.RETURNING:
                if not _route_uses_edge(leg.route[leg.seg_idx :], blocked_key):
                    continue
                next_node, prefix, _, rem_edge_energy = self._replan_from_node(leg)
                ret_res = self._route_fn(self.map_data, next_node, "DEPOT")
                if not ret_res.found:
                    reason = "no return route to DEPOT after edge block"
                    rt.mission.move_to(MissionState.FAILED, reason=reason)
                    drone.current_mission_id = None
                    self._active_flights.pop(d_id, None)
                    drone.status = DroneStatus.UNAVAILABLE
                    self._log(
                        self.current_time,
                        "mission_failed",
                        f"Mission {rt.mission.mission_id} failed: {reason}",
                    )
                    self._log(
                        self.current_time,
                        "drone_stranded",
                        f"Drone {d_id} stranded at {next_node}: no route to DEPOT",
                    )
                    continue

                needed_energy = rem_edge_energy + leg_energy(
                    ret_res.cost, weight_kg=0.0, config=self.config
                )
                if drone.battery - needed_energy + EPS < self.config.safety_reserve:
                    reason = "insufficient battery for return detour while preserving safety reserve"
                    rt.mission.move_to(MissionState.FAILED, reason=reason)
                    drone.current_mission_id = None
                    self._active_flights.pop(d_id, None)
                    drone.status = DroneStatus.UNAVAILABLE
                    self._log(
                        self.current_time,
                        "mission_failed",
                        f"Mission {rt.mission.mission_id} failed: {reason}",
                    )
                    self._log(
                        self.current_time,
                        "drone_stranded",
                        f"Drone {d_id} stranded at {next_node}: insufficient battery for return detour",
                    )
                    continue

                leg.route = prefix + ret_res.route[1:] if prefix else list(ret_res.route)
                leg.seg_idx = 0
                if not prefix:
                    leg.seg_progress_km = 0.0
                rt.return_route = list(leg.route)
                self._log(
                    self.current_time,
                    "replanned",
                    f"Replanned return route for mission {rt.mission.mission_id}",
                )

        # 2. Replan ASSIGNED missions that have not yet started.
        for d_id, queue in self._drone_queues.items():
            drone = self.drones[d_id]
            for m_id in queue:
                rt = self.missions[m_id]
                if rt.mission.state != MissionState.ASSIGNED:
                    continue
                out_affected = _route_uses_edge(rt.outbound_route, blocked_key)
                ret_affected = _route_uses_edge(rt.return_route, blocked_key)
                if not out_affected and not ret_affected:
                    continue

                order = self.orders[rt.mission.order_id]
                out_res = self._route_fn(self.map_data, "DEPOT", order.destination)
                ret_res = self._route_fn(self.map_data, order.destination, "DEPOT")
                if not out_res.found or not ret_res.found:
                    reason = f"no route to {order.destination} after edge block"
                    rt.mission.move_to(MissionState.FAILED, reason=reason)
                    order.status = OrderStatus.FAILED
                    self._log(
                        self.current_time,
                        "mission_failed",
                        f"Mission {m_id} ({order.order_id}) failed before dispatch: {reason}",
                    )
                    continue

                needed_energy = leg_energy(
                    out_res.cost, weight_kg=order.weight_kg, config=self.config
                ) + leg_energy(ret_res.cost, weight_kg=0.0, config=self.config)
                # Scheduled trips after the first (or pre-charged first trips) depart at 100%.
                is_first = queue[0] == m_id
                avail_battery = (
                    drone.battery
                    if (is_first and d_id not in self._pre_charging and drone.status != DroneStatus.CHARGING)
                    else 100.0
                )
                if avail_battery - needed_energy + EPS < self.config.safety_reserve:
                    reason = "insufficient battery for detour while preserving safety reserve"
                    rt.mission.move_to(MissionState.FAILED, reason=reason)
                    order.status = OrderStatus.FAILED
                    self._log(
                        self.current_time,
                        "mission_failed",
                        f"Mission {m_id} ({order.order_id}) failed before dispatch: {reason}",
                    )
                    continue

                rt.outbound_route = list(out_res.route)
                rt.return_route = list(ret_res.route)
                self._log(
                    self.current_time,
                    "replanned",
                    f"Replanned queued mission {m_id} ({order.order_id})",
                )

    def get_state(self) -> dict:
        """Return a plain JSON-serializable snapshot of the simulation state."""
        nodes = self.map_data["nodes"]
        drones_out = []
        for d_id in sorted(self.drones):
            d = self.drones[d_id]
            assigned_order = (
                self.missions[d.current_mission_id].mission.order_id
                if d.current_mission_id in self.missions
                else None
            )
            leg = self._active_flights.get(d_id)
            if leg is not None and leg.seg_idx < len(leg.route) - 1:
                u, v = leg.route[leg.seg_idx], leg.route[leg.seg_idx + 1]
                seg_km = euclidean_distance(nodes, u, v)
                progress = min(1.0, leg.seg_progress_km / seg_km) if seg_km > 0 else 0.0
                remaining_route = list(leg.route[leg.seg_idx + 1 :])
            else:
                progress = 0.0
                remaining_route = []

            drones_out.append(
                {
                    "drone_id": d.drone_id,
                    "battery": d.battery,
                    "status": d.status.value,
                    "current_position": [d.current_position[0], d.current_position[1]],
                    "assigned_order": assigned_order,
                    "remaining_route": remaining_route,
                    "progress": progress,
                }
            )

        missions_out = []
        for m_id, rt in self.missions.items():
            missions_out.append(
                {
                    "mission_id": m_id,
                    "order_id": rt.mission.order_id,
                    "drone_id": rt.mission.drone_id,
                    "state": rt.mission.state.value,
                    "delivered_at": rt.delivered_at,
                    "late": rt.late,
                    "energy_used": rt.energy_used,
                    "distance_flown": rt.distance_flown,
                    "failure_reason": rt.mission.failure_reason,
                }
            )

        orders_out = []
        for o_id in sorted(self.orders):
            o = self.orders[o_id]
            orders_out.append(
                {
                    "order_id": o.order_id,
                    "status": o.status.value,
                    "assigned_drone_id": o.assigned_drone_id,
                    "unassigned_reason": o.unassigned_reason,
                }
            )

        return {
            "current_time": self.current_time,
            "paused": self.paused,
            "drones": drones_out,
            "missions": missions_out,
            "orders": orders_out,
            "events": list(self.events),
            "late_deliveries": [
                rt.mission.order_id for rt in self.missions.values() if rt.late
            ],
        }
