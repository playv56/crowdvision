"""Zone simulation and rule-based decision engine.

The venue is a 4x4 grid of zones (A to P). Every simulated minute:

    people(t+1) = clamp(people(t) + inflow - outflow, 0, capacity * 1.2)

A zone is a bottleneck when its density passes 0.85 while it is still filling.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

GRID_SIZE = 4
OVERFLOW_LIMIT = 1.2
BOTTLENECK_DENSITY = 0.85
CRITICAL_DENSITY = 0.90

SCENARIOS = {
    "Gradual buildup": "Normal operation: entrances fill a little faster than exits drain.",
    "Sudden surge": "Inflow at zones A, E and J jumps to 2.5x.",
    "Exit blocked": "Outflow at zones H and P drops by 70%.",
}


@dataclass(frozen=True)
class Zone:
    id: str
    capacity: int
    people: float
    inflow: float
    outflow: float

    @property
    def density(self) -> float:
        return self.people / self.capacity

    @property
    def is_bottleneck(self) -> bool:
        return self.density > BOTTLENECK_DENSITY and self.inflow > self.outflow


@dataclass(frozen=True)
class Recommendation:
    action: str
    zone: str
    reason: str
    confidence: str


# id: (capacity, people, inflow per minute, outflow per minute)
_BASELINE = {
    "A": (500, 310, 24, 16), "B": (450, 230, 15, 14), "C": (450, 210, 13, 13), "D": (500, 260, 17, 16),
    "E": (400, 285, 20, 13), "F": (600, 330, 18, 18), "G": (600, 345, 19, 17), "H": (400, 270, 17, 15),
    "I": (400, 205, 12, 13), "J": (600, 400, 23, 19), "K": (600, 360, 18, 19), "L": (400, 215, 13, 13),
    "M": (500, 225, 12, 14), "N": (450, 220, 13, 14), "O": (450, 235, 14, 14), "P": (500, 340, 19, 18),
}  # fmt: skip


def initial_zones(scenario: str) -> dict[str, Zone]:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario {scenario!r}. Choose from {list(SCENARIOS)}.")
    zones = {zone_id: Zone(zone_id, *values) for zone_id, values in _BASELINE.items()}
    if scenario == "Sudden surge":
        for zone_id in "AEJ":
            zones[zone_id] = replace(zones[zone_id], inflow=zones[zone_id].inflow * 2.5)
    elif scenario == "Exit blocked":
        for zone_id in "HP":
            zones[zone_id] = replace(zones[zone_id], outflow=zones[zone_id].outflow * 0.3)
    return zones


def neighbours(zone_id: str) -> list[str]:
    """Zones sharing an edge with this one."""
    row, col = divmod(ord(zone_id) - ord("A"), GRID_SIZE)
    steps = ((-1, 0), (1, 0), (0, -1), (0, 1))
    return [
        chr(ord("A") + (row + dr) * GRID_SIZE + col + dc)
        for dr, dc in steps
        if 0 <= row + dr < GRID_SIZE and 0 <= col + dc < GRID_SIZE
    ]


def step(zones: dict[str, Zone]) -> dict[str, Zone]:
    """Advance the whole venue by one minute."""
    return {
        zone_id: replace(
            z, people=min(max(z.people + z.inflow - z.outflow, 0.0), z.capacity * OVERFLOW_LIMIT)
        )
        for zone_id, z in zones.items()
    }


def simulate(zones: dict[str, Zone], minutes: int) -> dict[str, Zone]:
    for _ in range(minutes):
        zones = step(zones)
    return zones


def minutes_to_bottleneck(zone: Zone, horizon: int = 15) -> int | None:
    """Minutes until this zone becomes a bottleneck, or None within the horizon."""
    zones = {zone.id: zone}
    for minute in range(horizon + 1):
        if zones[zone.id].is_bottleneck:
            return minute
        zones = step(zones)
    return None


def recommend(zones: dict[str, Zone], horizon: int = 10) -> list[Recommendation]:
    """Rank the interventions worth making, most urgent first."""
    ranked: list[tuple[float, Recommendation]] = []
    urgency: dict[str, float] = {}
    forecast = simulate(zones, horizon)

    for zone in zones.values():
        eta = minutes_to_bottleneck(zone, horizon)
        if eta is None:
            continue
        relief = min(neighbours(zone.id), key=lambda n: forecast[n].density)
        when = "now" if eta == 0 else f"in {eta} min"
        urgency[zone.id] = horizon - eta + zone.density
        ranked.append(
            (
                urgency[zone.id],
                Recommendation(
                    "Open gate",
                    zone.id,
                    f"Bottleneck {when}; send people towards zone {relief} "
                    f"({forecast[relief].density:.0%} full at +{horizon} min).",
                    "High" if eta <= 5 else "Medium",
                ),
            )
        )
        if forecast[zone.id].density > CRITICAL_DENSITY:
            ranked.append(
                (
                    urgency[zone.id] - 0.5,
                    Recommendation(
                        "Reroute flow",
                        zone.id,
                        f"Forecast {forecast[zone.id].density:.0%} full; divert 30% of arrivals.",
                        "High" if eta <= 5 else "Medium",
                    ),
                )
            )

    hot = {z.id for z in forecast.values() if z.density > BOTTLENECK_DENSITY}
    clustered = sorted(z for z in hot if hot & set(neighbours(z)))
    if clustered:
        # Listed just after the actions for the zone in the group that fills first.
        ranked.append(
            (
                max(urgency.get(z, 0.0) for z in clustered) - 0.75,
                Recommendation(
                    "Deploy staff",
                    ", ".join(clustered),
                    "Neighbouring zones are filling together, so one diversion will not be enough.",
                    "Medium",
                ),
            )
        )
    return [item for _, item in sorted(ranked, key=lambda pair: pair[0], reverse=True)]


def apply_recommendations(
    zones: dict[str, Zone], recommendations: list[Recommendation]
) -> dict[str, Zone]:
    """Model the effect: an open gate raises outflow by 50%, rerouting cuts inflow by 30%.

    Sending staff is advice only, so it changes nothing here.
    """
    zones = dict(zones)
    for item in recommendations:
        if item.action == "Open gate":
            zones[item.zone] = replace(zones[item.zone], outflow=zones[item.zone].outflow * 1.5)
        elif item.action == "Reroute flow":
            zones[item.zone] = replace(zones[item.zone], inflow=zones[item.zone].inflow * 0.7)
    return zones


if __name__ == "__main__":
    print("Peak density after 10 minutes")
    for name in SCENARIOS:
        start = initial_zones(name)
        treated = apply_recommendations(start, recommend(start))
        before, after = (
            max(z.density for z in simulate(zones, 10).values()) for zones in (start, treated)
        )
        print(f"{name:16} no action {before:.0%}, with the suggested actions {after:.0%}")
