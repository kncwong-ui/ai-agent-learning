import statistics
import pytest
from transfer_sim import simulate, TARGET, NARROW, WIDE


def err(rows, key="stop_count"):
    return [r[key] - TARGET for r in rows]


def test_same_seed_same_shift():
    assert simulate(["thermal_slip"], seed=3) == simulate(["thermal_slip"], seed=3)


def test_healthy_line_is_centered_and_in_window():
    rows = simulate([], seed=1)
    assert abs(statistics.mean(err(rows))) < 1
    assert all(r["in_window"] for r in rows)


def test_window_flags_match_the_limits():
    for r in simulate(["comms_delay", "slow_speed_high"], seed=2):
        e = abs(r["stop_count"] - TARGET)
        assert r["in_window"] == int(e <= NARROW) and r["in_wide"] == int(e <= WIDE)


def test_slow_speed_high_shows_in_speed_and_position():
    rows = simulate(["slow_speed_high"], seed=1)
    assert statistics.mean(r["slow_speed"] for r in rows) > 150
    assert statistics.mean(err(rows)) > 8


def test_ramp_longer_moves_stops_at_normal_speed():
    rows = simulate(["ramp_longer"], seed=1)
    assert statistics.mean(r["slow_speed"] for r in rows) == pytest.approx(100, abs=1)
    assert statistics.mean(err(rows)) > 8


def test_thermal_slip_raises_the_real_slow_speed_during_the_shift():
    rows = simulate(["thermal_slip"], seed=1)
    first = statistics.mean(r["slow_speed"] for r in rows[:60])
    last = statistics.mean(r["slow_speed"] for r in rows[-60:])
    assert last - first > 30
    assert statistics.mean(err(rows[-60:])) - statistics.mean(err(rows[:60])) > 6


def test_dh_busy_is_late_only():
    healthy, busy = err(simulate([], seed=1)), err(simulate(["dh_busy"], seed=1))
    assert statistics.mean(busy) > statistics.mean(healthy) + 4
    assert min(busy) > min(healthy) - 3                     # the low side does not grow


def test_heavy_bodies_stop_further():
    rows = simulate(["heavy_body"], seed=1)
    suv = statistics.mean(r["stop_count"] for r in rows if r["body_style"] == "SUV")
    sedan = statistics.mean(r["stop_count"] for r in rows if r["body_style"] == "SEDAN")
    assert suv - sedan > 4


def test_weak_brake_creeps_after_zero_speed():
    rows = simulate(["weak_brake"], seed=1)
    creeps = [abs(r["stop_count"] - r["zero_speed_count"]) for r in rows]
    assert sum(1 for c in creeps if c >= 3) > 100
    healthy = simulate([], seed=1)
    assert all(r["stop_count"] == r["zero_speed_count"] for r in healthy)


def test_encoder_slip_is_a_step_change():
    e = err(simulate(["encoder_slip"], seed=1))
    assert statistics.mean(e[-60:]) - statistics.mean(e[:60]) == pytest.approx(15, abs=2)


def test_unknown_cause_is_refused():
    with pytest.raises(ValueError):
        simulate(["gremlins"])
