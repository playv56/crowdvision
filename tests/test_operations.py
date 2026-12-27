from dataclasses import replace

import numpy as np
import pytest

from crowdvision.operations import (
    DIRECTIVES,
    HEAT_SIZE,
    Controls,
    effect_of_actions,
    heatmap,
    risk_score,
    severity,
    starting_zones,
    top_hotspots,
    zone_of,
)
from crowdvision.simulation import simulate

EVENING = Controls(
    hour=20, weekend=True, event="High", entry=100, exit=100, behaviour="Normal", horizon="10 min"
)
NIGHT = replace(EVENING, hour=3, weekend=False, event="None", horizon="Now")


def average_density(controls, minutes=10):
    return heatmap(simulate(starting_zones(controls), minutes)).mean()


def test_heatmap_is_repeatable_and_in_range():
    zones = starting_zones(EVENING)
    heat = heatmap(zones)
    assert heat.shape == (HEAT_SIZE, HEAT_SIZE)
    assert 0 <= heat.min() <= heat.max() <= 1
    assert np.array_equal(heat, heatmap(zones))


def test_heatmap_puts_a_crowded_zone_where_its_label_says():
    zones = {k: replace(z, people=0) for k, z in starting_zones(EVENING).items()}
    zones["H"] = replace(zones["H"], people=zones["H"].capacity / 2)
    assert {zone_of(row, col) for row, col, _ in top_hotspots(heatmap(zones), 5)} == {"H"}


@pytest.mark.parametrize(
    "busier",
    [
        {"event": "High"},
        {"hour": 20},
        {"weekend": True},
        {"entry": 120},
        {"exit": 50},
        {"behaviour": "Panic-like"},
    ],
)
def test_each_control_moves_the_crowd_the_expected_way(busier):
    quiet = replace(EVENING, hour=3, weekend=False, event="None")
    assert average_density(replace(quiet, **busier)) > average_density(quiet)


def test_risk_score_stays_between_0_and_100_and_follows_the_forecast():
    empty, full = np.zeros((20, 20)), np.ones((20, 20))
    assert risk_score(empty, 0, NIGHT) == 0
    assert risk_score(full, 1, replace(EVENING, behaviour="Panic-like")) == 100
    assert risk_score(empty, 1, NIGHT) == 25


@pytest.mark.parametrize(
    ("score", "level"),
    [(100, "CRITICAL"), (85, "CRITICAL"), (84, "HIGH"), (65, "HIGH"), (64, "MEDIUM"), (39, "LOW")],
)
def test_severity_bands_have_directives(score, level):
    assert severity(score) == level
    assert DIRECTIVES[level]


def test_effect_of_actions_is_honest():
    assert effect_of_actions(starting_zones(NIGHT), 10) is None
    assert "takes peak density" in effect_of_actions(starting_zones(EVENING), 5)
    panic = starting_zones(replace(EVENING, behaviour="Panic-like"))
    assert "is not enough" in effect_of_actions(panic, 15)
