import pytest

from crowdvision.dataset import LEVELS, make_dataset, rule_based_level
from crowdvision.model import predict, train
from crowdvision.simulation import (
    OVERFLOW_LIMIT,
    SCENARIOS,
    Zone,
    apply_recommendations,
    initial_zones,
    minutes_to_bottleneck,
    neighbours,
    recommend,
    simulate,
)


def peak(zones):
    return max(z.density for z in zones.values())


def rounded_peak(zones):
    return round(peak(zones) * 100)


def test_dataset_is_reproducible_and_noisy():
    a, b = make_dataset(2_000), make_dataset(2_000)
    assert a.equals(b)
    assert set(a["crowd_level"]) == set(LEVELS)
    clean = [rule_based_level(*r) for r in a[["hour", "is_weekend", "is_event"]].to_numpy()]
    disagreement = (a["crowd_level"] != clean).mean()
    assert 0.03 < disagreement < 0.08


@pytest.fixture(scope="module")
def trained():
    return train(rows=6_000)


def test_model_beats_the_majority_class(trained):
    _, accuracy, _ = trained
    majority = make_dataset(6_000)["crowd_level"].value_counts(normalize=True).max()
    assert majority + 0.2 < accuracy < 1.0


@pytest.mark.parametrize(
    ("hour", "weekend", "event", "expected"),
    [(21, True, True, "High"), (8, False, False, "Medium"), (3, False, False, "Low")],
)
def test_predictions_follow_the_pattern(trained, hour, weekend, event, expected):
    result = predict(trained[0], hour, weekend, event)
    assert result.level == expected
    assert 0.5 < result.confidence <= 1.0


def test_people_stay_within_physical_limits():
    filling = simulate({"A": Zone("A", 100, 90, 50, 0)}, 30)["A"]
    draining = simulate({"A": Zone("A", 100, 10, 0, 50)}, 30)["A"]
    assert filling.people == 100 * OVERFLOW_LIMIT
    assert draining.people == 0


def test_grid_neighbours():
    assert sorted(neighbours("A")) == ["B", "E"]
    assert sorted(neighbours("F")) == ["B", "E", "G", "J"]
    assert sorted(neighbours("P")) == ["L", "O"]


def test_bottleneck_needs_high_density_and_net_inflow():
    assert minutes_to_bottleneck(Zone("A", 100, 90, 5, 1)) == 0
    assert minutes_to_bottleneck(Zone("A", 100, 90, 1, 5)) is None


@pytest.mark.parametrize(
    ("scenario", "without", "with_actions"),
    [("Gradual buildup", 89, 78), ("Sudden surge", 120, 110), ("Exit blocked", 99, 80)],
)
def test_peak_density_after_ten_minutes_matches_the_readme(scenario, without, with_actions):
    zones = initial_zones(scenario)
    treated = apply_recommendations(zones, recommend(zones))
    assert rounded_peak(simulate(zones, 10)) == without
    assert rounded_peak(simulate(treated, 10)) == with_actions


def test_the_ceiling_hides_part_of_the_surge(monkeypatch):
    monkeypatch.setattr("crowdvision.simulation.OVERFLOW_LIMIT", 10)
    assert rounded_peak(simulate(initial_zones("Sudden surge"), 10)) == 164


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_gates_open_first_where_the_bottleneck_comes_first(scenario):
    zones = initial_zones(scenario)
    actions = recommend(zones)
    gates = [a.zone for a in actions if a.action == "Open gate"]
    assert gates and actions[0].action == "Open gate"
    waits = [minutes_to_bottleneck(zones[z]) for z in gates]
    assert waits == sorted(waits)


def test_staff_are_suggested_for_neighbouring_zones():
    actions = recommend(initial_zones("Sudden surge"))
    staff = [i for i, a in enumerate(actions) if a.action == "Deploy staff"]
    assert len(staff) == 1
    assert actions[staff[0]].zone == "A, E"
    assert actions[staff[0] - 1].zone == "E"


def test_every_scenario_loads_and_unknown_ones_fail():
    for scenario in SCENARIOS:
        assert len(initial_zones(scenario)) == 16
    with pytest.raises(ValueError):
        initial_zones("nope")
