"""Turns the sidebar controls into a simulated venue, a heatmap, a risk score and directives.

The factors below are assumptions for the demo. They are kept together so that measured
values can replace them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .simulation import (
    GRID_SIZE,
    Zone,
    apply_recommendations,
    initial_zones,
    recommend,
    simulate,
)

EVENTS = ["None", "Low", "Medium", "High"]
BEHAVIOURS = ["Normal", "Family Groups", "High Movement", "Panic-like"]
HORIZONS = {"Now": 0, "5 min": 5, "10 min": 10, "15 min": 15}

HEAT_SIZE = 20
CELLS_PER_ZONE = HEAT_SIZE // GRID_SIZE

EVENT_INFLOW = {"None": 0.8, "Low": 1.0, "Medium": 1.15, "High": 1.3}
EVENT_START = {"None": 0.75, "Low": 0.9, "Medium": 1.05, "High": 1.2}
# How fast people leave compared with a normal crowd.
BEHAVIOUR_OUTFLOW = {"Normal": 1.0, "Family Groups": 0.9, "High Movement": 1.05, "Panic-like": 0.8}
WEEKEND_START = 1.08

DIRECTIVES = {
    "CRITICAL": [
        "Plan C: restrict inflow for 10–15 minutes",
        "Deploy units to top hotspots + open alternative exits",
        "Activate dynamic signage + enforce diversion corridors",
    ],
    "HIGH": [
        "Plan B: stagger entry + soft diversion",
        "Deploy units to predicted bottlenecks",
        "Increase monitoring frequency (30s)",
    ],
    "MEDIUM": [
        "Plan A: guided flow + keep exits clear",
        "Pre-stage barriers near hotspots",
        "Prepare escalation if inflow increases",
    ],
    "LOW": [
        "Normal operations — continue monitoring",
        "Keep exits ready and paths clear",
    ],
}


@dataclass(frozen=True)
class Controls:
    hour: int
    weekend: bool
    event: str
    entry: int
    exit: int
    behaviour: str
    horizon: str


def hour_factor(hour: int) -> float:
    """Share of the usual evening crowd that is present at this hour."""
    if 18 <= hour <= 22:
        return 1.0
    if 9 <= hour < 18 or hour == 23:
        return 0.8
    return 0.45


def starting_zones(controls: Controls) -> dict[str, Zone]:
    """The venue as it is now, before looking ahead."""
    # A panic is modelled as the sudden surge: people rush zones A, E and J.
    scenario = "Sudden surge" if controls.behaviour == "Panic-like" else "Gradual buildup"
    crowd = hour_factor(controls.hour)
    start = crowd * EVENT_START[controls.event] * (WEEKEND_START if controls.weekend else 1)
    inflow = crowd * EVENT_INFLOW[controls.event] * controls.entry / 100
    outflow = crowd * BEHAVIOUR_OUTFLOW[controls.behaviour] * controls.exit / 100
    return {
        zone_id: replace(
            zone,
            people=min(zone.people * start, zone.capacity),
            inflow=zone.inflow * inflow,
            outflow=zone.outflow * outflow,
        )
        for zone_id, zone in initial_zones(scenario).items()
    }


def heatmap(zones: dict[str, Zone], seed: int = 7) -> np.ndarray:
    """Spread each zone's people over 5x5 cells. Row 0 is the south edge, values run 0 to 1.

    People gather unevenly, so a fixed random pattern decides which cells are fuller. It does
    not change the average density of a zone, except where a cell reaches the maximum of 1.
    """
    density = np.array([zone.density for zone in zones.values()]).reshape(GRID_SIZE, GRID_SIZE)
    cells = np.kron(density, np.ones((CELLS_PER_ZONE, CELLS_PER_ZONE)))
    pattern = np.random.default_rng(seed).uniform(
        0.6, 1.4, (GRID_SIZE, GRID_SIZE, CELLS_PER_ZONE**2)
    )
    pattern /= pattern.mean(axis=2, keepdims=True)
    blocks = pattern.reshape(GRID_SIZE, GRID_SIZE, CELLS_PER_ZONE, CELLS_PER_ZONE)
    uneven = blocks.transpose(0, 2, 1, 3).reshape(HEAT_SIZE, HEAT_SIZE)
    return np.clip(cells * uneven, 0, 1)[::-1]


def zone_of(row: int, col: int) -> str:
    """The zone letter of a heatmap cell."""
    from_top = HEAT_SIZE - 1 - row
    return chr(ord("A") + from_top // CELLS_PER_ZONE * GRID_SIZE + col // CELLS_PER_ZONE)


def top_hotspots(heat: np.ndarray, count: int = 3) -> list[tuple[int, int, float]]:
    order = np.argsort(heat, axis=None, kind="stable")[::-1][:count]
    return [(int(i // heat.shape[1]), int(i % heat.shape[1]), float(heat.flat[i])) for i in order]


def risk_score(heat: np.ndarray, chance_of_high: float, controls: Controls) -> int:
    """0 to 100. Density gives up to 50 points and the forecast up to 25; conditions add the rest."""
    score = float(np.mean(heat)) * 50 + chance_of_high * 25
    score += 12 if 18 <= controls.hour <= 22 else 0
    score += 6 if controls.weekend else 0
    score += {"None": 0, "Low": 5, "Medium": 10, "High": 15}[controls.event]
    score += 12 if controls.entry < 90 or controls.exit < 90 else 0
    score += 15 if controls.behaviour == "Panic-like" else 0
    score += 5 if controls.horizon != "Now" else 0
    return min(100, max(0, round(score)))


def severity(score: int) -> str:
    if score >= 85:
        return "CRITICAL"
    if score >= 65:
        return "HIGH"
    if score >= 40:
        return "MEDIUM"
    return "LOW"


def effect_of_actions(start: dict[str, Zone], minutes: int) -> str | None:
    """What the suggested actions change in the simulation, or None when none are needed."""
    minutes = minutes or 10
    actions = recommend(start)
    gates = [a.zone for a in actions if a.action == "Open gate"]
    if not gates:
        return None
    diverted = [a.zone for a in actions if a.action == "Reroute flow"]

    def peak(zones: dict[str, Zone]) -> str:
        return f"{max(z.density for z in simulate(zones, minutes).values()):.0%}"

    before, after = peak(start), peak(apply_recommendations(start, actions))
    steps = f"opening gates in {_zones(gates)}"
    if diverted:
        steps += f" and diverting arrivals in {_zones(diverted)}"
    if before == after:
        return f"In the simulation, {steps} is not enough: peak density is still {after} after {minutes} min."
    return f"In the simulation, {steps} takes peak density after {minutes} min from {before} to {after}."


def _zones(names: list[str]) -> str:
    return f"zone {names[0]}" if len(names) == 1 else f"{len(names)} zones"
