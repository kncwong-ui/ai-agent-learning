"""Each simulated cause must show its own fingerprint in the numbers."""
import pytest
from transfer_sim import simulate, write_csv
from transfer_stats import analyze, describe_stops


def stats(*causes, seed=1):
    return analyze(simulate(list(causes), seed=seed))


def test_healthy_line_shows_nothing():
    a = stats()
    assert abs(a["mean_error"]) < 1 and a["spread_sd"] < 3
    assert abs(a["trend_per_hour"]) < 0.5 and a["step_at"] is None and a["faults"] == 0
    assert a["creep_stops"] == 0 and a["far_high"] == 0
    assert a["speed_mean"] == pytest.approx(100, abs=1)


def test_slow_speed_high_center_up_with_high_speed():
    a = stats("slow_speed_high")
    assert a["mean_error"] > 8 and a["speed_mean"] > 150 and abs(a["trend_per_hour"]) < 0.5


def test_ramp_longer_center_up_with_normal_speed():
    a = stats("ramp_longer")
    assert a["mean_error"] > 8 and a["speed_mean"] == pytest.approx(100, abs=1)
    assert a["spread_sd"] < 3


def test_thermal_slip_trend_with_rising_speed():
    a = stats("thermal_slip")
    assert a["trend_per_hour"] > 0.8 and a["step_at"] is None
    assert a["speed_last_hour"] - a["speed_first_hour"] > 30


def test_dh_busy_one_sided_at_normal_speed():
    a = stats("dh_busy")
    assert a["high_tail"] > 1.3 * a["low_tail"]
    assert a["speed_mean"] == pytest.approx(100, abs=1) and a["mean_error"] > 4


def test_comms_delay_few_far_overshoots():
    a = stats("comms_delay")
    assert a["far_high"] >= 5 and a["far_low"] == 0 and abs(a["mean_error"]) < 2


def test_weak_brake_shows_creep_both_ways():
    a = stats("weak_brake")
    assert a["creep_stops"] > 100 and a["creep_forward"] > 30 and a["creep_back"] > 30


def test_encoder_slip_is_found_as_a_step():
    a = stats("encoder_slip")
    assert a["step_size"] == pytest.approx(15, abs=3) and a["step_at"] is not None


def test_heavy_bodies_show_by_body_style():
    a = stats("heavy_body")
    assert a["body_means"]["SUV"] - a["body_means"]["SEDAN"] > 4


def test_drift_gives_time_to_limit():
    a = analyze(simulate(["thermal_slip"], seed=1)[:150])       # first 2.5 h, still rising
    assert a["hours_to_upper"] is not None and a["hours_to_upper"] > 0


def test_report_reads_the_csv(tmp_path):
    path = tmp_path / "cycles.csv"
    write_csv(simulate(["weak_brake"], seed=1), path)
    text = describe_stops(path)
    assert "Creep after zero speed" in text and "Real slow speed" in text


def test_missing_data_is_not_guessed(tmp_path):
    assert "Do not guess" in describe_stops(tmp_path / "none.csv")
