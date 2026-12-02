"""Each simulated cause must show its own fingerprint in the numbers."""
import pytest
from transfer_sim import simulate, write_csv
from transfer_stats import analyze, describe_stops


def stats(*causes, seed=1):
    return analyze(simulate(list(causes), seed=seed))


def test_healthy_line_shows_nothing():
    a = stats()
    assert abs(a["mean_error"]) < 1 and a["spread_sd"] < 4
    assert abs(a["trend_per_hour"]) < 0.5 and a["step_at"] is None and a["faults"] == 0


def test_bias_moves_the_center_only():
    a = stats("bias")
    assert a["mean_error"] == pytest.approx(12, abs=1)
    assert a["spread_sd"] < 4 and abs(a["trend_per_hour"]) < 0.5 and a["step_at"] is None


def test_thermal_shows_a_trend_not_a_step():
    a = stats("thermal")
    assert a["trend_per_hour"] > 1.5
    assert a["last_hour_mean"] - a["first_hour_mean"] > 10
    assert a["step_at"] is None


def test_late_brake_is_one_sided():
    a = stats("late_brake")
    assert a["high_tail"] > 1.5 * a["low_tail"]
    healthy = stats()
    assert healthy["high_tail"] < 8 and healthy["low_tail"] < 8      # both sides short and similar
    assert healthy["high_tail"] < 1.6 * healthy["low_tail"]


def test_encoder_slip_is_found_as_a_step():
    a = stats("encoder_slip")
    assert a["step_size"] == pytest.approx(15, abs=3)
    assert a["step_at"] is not None


def test_heavy_bodies_show_by_body_style():
    a = stats("heavy_body")
    assert a["body_means"]["SUV"] - a["body_means"]["SEDAN"] == pytest.approx(9, abs=2)


def test_drift_gives_time_to_limit():
    rows = simulate(["thermal"], seed=1)[:150]          # first 2.5 h, still rising
    a = analyze(rows)
    assert a["hours_to_upper"] is not None and a["hours_to_upper"] > 0


def test_report_reads_the_csv(tmp_path):
    path = tmp_path / "cycles.csv"
    write_csv(simulate(["bias"], seed=1), path)
    text = describe_stops(path)
    assert "Center (average error): +" in text and "Faults" in text


def test_missing_data_is_not_guessed(tmp_path):
    assert "Do not guess" in describe_stops(tmp_path / "none.csv")
