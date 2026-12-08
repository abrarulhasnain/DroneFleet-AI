"""Simulated battery and timing calculations.

NOTE: These formulas are simplified educational assumptions for software
simulation only and do not model real-world drone physics.
"""
from dataclasses import dataclass


@dataclass
class BatteryConfig:
    """Educational battery and charging constants (simulated values)."""

    base_rate: float = 2.0       # % battery used per km
    payload_factor: float = 0.4  # extra % battery per km per kg of payload
    safety_reserve: float = 20.0 # minimum % battery reserve required after round trip
    charge_rate: float = 4.0     # % battery recharged per minute


def leg_energy(
    distance_km: float,
    weight_kg: float = 0.0,
    config: BatteryConfig | None = None,
) -> float:
    """Return simulated % battery used for a single flight leg."""
    if distance_km < 0:
        raise ValueError("distance_km cannot be negative")
    if weight_kg < 0:
        raise ValueError("weight_kg cannot be negative")

    cfg = config or BatteryConfig()
    # Educational linear assumption: distance * (base_rate + weight * payload_factor)
    return distance_km * (cfg.base_rate + weight_kg * cfg.payload_factor)


def round_trip_energy(
    outbound_km: float,
    return_km: float,
    weight_kg: float,
    config: BatteryConfig | None = None,
) -> float:
    """Return simulated % battery for outbound (loaded) + return (empty) legs."""
    outbound = leg_energy(outbound_km, weight_kg=weight_kg, config=config)
    returning = leg_energy(return_km, weight_kg=0.0, config=config)
    return outbound + returning


def travel_minutes(distance_km: float, speed_kmh: float) -> float:
    """Return flight duration in simulated minutes for a given distance and speed."""
    if distance_km < 0:
        raise ValueError("distance_km cannot be negative")
    if speed_kmh <= 0:
        raise ValueError("speed_kmh must be greater than 0")
    return (distance_km / speed_kmh) * 60.0


def charging_minutes(
    current_battery: float,
    target_battery: float = 100.0,
    config: BatteryConfig | None = None,
) -> float:
    """Return simulated minutes needed to charge from current_battery to target_battery."""
    if not 0 <= current_battery <= 100:
        raise ValueError("current_battery must be between 0 and 100")
    if not 0 <= target_battery <= 100:
        raise ValueError("target_battery must be between 0 and 100")

    cfg = config or BatteryConfig()
    if cfg.charge_rate <= 0:
        raise ValueError("charge_rate must be greater than 0")
    needed = max(0.0, target_battery - current_battery)
    return needed / cfg.charge_rate
