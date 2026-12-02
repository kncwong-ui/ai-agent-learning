import statistics
import pytest
from transfer_sim import simulate, TARGET, LOWER, UPPER


def errors(rows):
    return [r["stop_count"] - TARGET for r in rows]


def test_same_seed_same_shift():
    assert simulate(["thermal"], seed=3) == simulate(["thermal"], seed=3)


def test_healthy_line_is_centered_and_in_window():
    rows = simulate([], seed=1)
    assert abs(statistics.mean(errors(rows))) < 1
    assert all(r["in_window"] for r in rows)


def test_in_window_flag_matches_the_limits():
    for r in simulate(["comms_delay", "bias"], seed=2):
        assert r["in_window"] == int(LOWER <= r["stop_count"] <= UPPER)


def test_bias_shifts_every_stop_but_not_the_scatter():
    healthy, biased = errors(simulate([], seed=1)), errors(simulate(["bias"], seed=1))
    assert statistics.mean(biased) - statistics.mean(healthy) == pytest.approx(12, abs=1)
    assert statistics.stdev(biased) == pytest.approx(statistics.stdev(healthy), abs=0.5)


def test_thermal_drift_grows_during_the_shift():
    e = errors(simulate(["thermal"], seed=1))
    assert statistics.mean(e[-60:]) - statistics.mean(e[:60]) > 10


def test_heavy_bodies_stop_further():
    rows = simulate(["heavy_body"], seed=1)
    suv = [r["stop_count"] for r in rows if r["body_style"] == "SUV"]
    sedan = [r["stop_count"] for r in rows if r["body_style"] == "SEDAN"]
    assert statistics.mean(suv) - statistics.mean(sedan) > 6


def test_late_brake_adds_scatter():
    healthy, brake = errors(simulate([], seed=1)), errors(simulate(["late_brake"], seed=1))
    assert statistics.stdev(brake) > statistics.stdev(healthy) + 1


def test_encoder_slip_is_a_step_change():
    e = errors(simulate(["encoder_slip"], seed=1))
    assert statistics.mean(e[-60:]) - statistics.mean(e[:60]) == pytest.approx(15, abs=2)


def test_unknown_cause_is_refused():
    with pytest.raises(ValueError):
        simulate(["gremlins"])
