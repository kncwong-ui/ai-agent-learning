from datetime import datetime, timedelta

import numpy as np

import pump_race as pr


def _rows(n, sp=9.0, speed_fn=lambda i: 1550.0, pid=40.0):
    t0 = datetime(2026, 12, 27, 6, 0, 0)
    return [{"time": t0 + timedelta(seconds=5 * i), "flow": sp, "flow_sp": sp,
             "speed": speed_fn(i), "pid": pid, "fault": 0, "drift_on": False, "offset": 0.0}
            for i in range(n)]


def test_normal_speed_line_matches_the_three_setpoints():
    rows = _rows(10, 8.0, lambda i: 1440.0) + _rows(10, 9.0) + _rows(10, 11.0, lambda i: 1770.0)
    a, b = pr.fit_normal_speed(rows)
    assert abs(a + 9 * b - 1550) < 1 and abs(b - 110) < 1


def test_window_features_one_row_per_sample_after_the_first_window():
    X = pr.window_features(_rows(100), (559.8, 110.0))
    assert X.shape == (100 - pr.WINDOW + 1, 4)


def test_first_run_needs_the_flags_in_a_row():
    assert pr.first_run([True, False, True, True, True], 3) == 4
    assert pr.first_run([True, True, False] * 5, 3) is None


def test_rule_a_fires_only_on_a_big_speed_gap():
    line = (559.8, 110.0)
    rows = _rows(5, speed_fn=lambda i: 1550 - 25 * (i >= 3))
    assert pr.rule_a_flags(rows, line) == [False, False, False, True, True]


def test_plc_flag_reads_bit_14():
    rows = _rows(2)
    rows[1]["fault"] = 1 << 14
    assert pr.plc_flags(rows) == [False, True]


def test_ml_flags_a_slow_speed_fall_but_not_healthy_wobble():
    rng = np.random.default_rng(1)
    healthy = _rows(600, speed_fn=lambda i: 1550 + rng.normal(0, 1.6))
    line = (559.8, 110.0)
    X = pr.window_features(healthy, line)
    mu, var = pr.fit(X)
    eps = pr.log_p(X, mu, var).min() - pr.MARGIN
    model = (line, mu, var, eps)
    drift = _rows(300, speed_fn=lambda i: 1550 - 1.84 * i / 12 + rng.normal(0, 1.6))
    flags, _ = pr.ml_flags(drift, model)
    assert pr.first_run(flags, pr.ML_PERSIST) is not None
    fresh = _rows(300, speed_fn=lambda i: 1550 + rng.normal(0, 1.6))
    flags, _ = pr.ml_flags(fresh, model)
    assert pr.first_run(flags, pr.ML_PERSIST) is None
