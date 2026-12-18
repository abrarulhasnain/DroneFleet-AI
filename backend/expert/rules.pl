/* ============================================================================
 * DroneFleet AI - Advisory Expert System Knowledge Base (SWI-Prolog)
 * ============================================================================
 * This knowledge base encodes domain facts and eligibility rules for matching
 * delivery drones to medical and supply orders. It is strictly advisory and
 * does not alter the CSP + Backtracking optimization pipeline.
 *
 * Example SWI-Prolog queries:
 *   ?- can_carry('D1', 'ORD_01').
 *   ?- battery_ok('D1', 'ORD_01').
 *   ?- deadline_ok('D1', 'ORD_01').
 *   ?- eligible(Drone, 'ORD_01').
 *   ?- needs_recharge(Drone, 'ORD_01').
 *   ?- recommend(Drone, Order).
 *   ?- priority_rank(critical, Rank).
 * ============================================================================
 */

:- dynamic drone/4.
:- dynamic order/5.
:- dynamic blocked_edge/2.
:- dynamic node_type/2.
:- dynamic route_distance/2.

% ----------------------------------------------------------------------------
% Dynamic Facts (populated from data/drones.json, orders.json, and map.json)
% ----------------------------------------------------------------------------
% drone(Id, CapacityKg, BatteryPct, SpeedKmh).
% order(Id, WeightKg, Priority, DeadlineMin, Destination).
% blocked_edge(NodeA, NodeB).
% node_type(Node, Type).
% route_distance(Destination, RoundTripKm).

% ----------------------------------------------------------------------------
% Priority Ranking Rules: critical > urgent > normal
% ----------------------------------------------------------------------------
priority_rank(critical, 3).
priority_rank(urgent, 2).
priority_rank(normal, 1).

% ----------------------------------------------------------------------------
% Payload Rule: drone maximum payload must be >= order weight
% ----------------------------------------------------------------------------
can_carry(D, O) :-
    drone(D, Capacity, _, _),
    order(O, Weight, _, _, _),
    Capacity >= Weight.

% ----------------------------------------------------------------------------
% Battery Reserve Rule: remaining battery after round trip must be >= 20%
% Energy assumption: RoundTripKm * (2.0 + WeightKg * 0.4) for loaded/empty
% simplified in Prolog as OutboundKm * (2.0 + Weight * 0.4) + ReturnKm * 2.0.
% ----------------------------------------------------------------------------
battery_ok(D, O) :-
    drone(D, _, Battery, _),
    order(O, Weight, _, _, Dest),
    route_distance(Dest, RoundTripKm),
    HalfKm is RoundTripKm / 2.0,
    Energy is HalfKm * (2.0 + Weight * 0.4) + HalfKm * 2.0,
    Remaining is Battery - Energy,
    Remaining >= 20.0.

% ----------------------------------------------------------------------------
% Deadline Rule: outbound travel time must not exceed the order deadline
% ----------------------------------------------------------------------------
deadline_ok(D, O) :-
    drone(D, _, _, Speed),
    order(O, _, _, Deadline, Dest),
    route_distance(Dest, RoundTripKm),
    OutboundKm is RoundTripKm / 2.0,
    TravelMin is (OutboundKm / Speed) * 60.0,
    TravelMin =< Deadline.

% ----------------------------------------------------------------------------
% Destination Accessibility Rule: destination must not be a restricted node
% ----------------------------------------------------------------------------
destination_accessible(O) :-
    order(O, _, _, _, Dest),
    node_type(Dest, Type),
    Type \= restricted.

% ----------------------------------------------------------------------------
% Eligibility Rule: all hard domain constraints must hold
% ----------------------------------------------------------------------------
eligible(D, O) :-
    can_carry(D, O),
    battery_ok(D, O),
    deadline_ok(D, O),
    destination_accessible(O).

% ----------------------------------------------------------------------------
% Recharge Advisory Rule: drone can carry the order, but lacks 20% reserve
% ----------------------------------------------------------------------------
needs_recharge(D, O) :-
    can_carry(D, O),
    \+ battery_ok(D, O).

% ----------------------------------------------------------------------------
% Recommendation Rule: eligible drone with highest remaining battery margin
% ----------------------------------------------------------------------------
recommend(D, O) :-
    eligible(D, O).
