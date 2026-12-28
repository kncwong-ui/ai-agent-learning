import numpy as np

import pump_race as pr
import pump_watch as pw

LINE = (559.8, 110.0)
rng = np.random.default_rng(7)


def _row(speed, sp=9.0, pid=40.0, running=True, auto=True, fault=0):
    return {"flow": sp + rng.normal(0, 0.025), "flow_sp": sp, "speed": speed, "pid": pid,
            "fault": fault, "running": running, "auto": auto}


def _model():
    rows = [{"flow": 9 + rng.normal(0, 0.025), "flow_sp": 9.0, "speed": 1550 + rng.normal(0, 1.6),
             "pid": 40.0, "fault": 0} for _ in range(600)]
    X = pr.window_features(rows, LINE)
    mu, var = pr.fit(X)
    return LINE, mu, var, pr.log_p(X, mu, var).min() - pr.MARGIN


def _feed(w, rows):
    out = []
    for i, r in enumerate(rows):
        out += [(i, m) for m in w.step(r) if m]
    return out


def test_healthy_pump_gives_no_warnings():
    w = pw.Watcher(_model())
    assert _feed(w, [_row(1550 + rng.normal(0, 1.6)) for _ in range(300)]) == []


def test_drift_warns_ml_first_then_rule_a():
    w = pw.Watcher(_model())
    rows = [_row(1550 + rng.normal(0, 1.6)) for _ in range(100)]
    rows += [_row(1550 - 1.84 * i / 12 + rng.normal(0, 1.6)) for i in range(400)]
    msgs = _feed(w, rows)
    ml = next(i for i, m in msgs if "ML" in m)
    rule_a = next(i for i, m in msgs if "Rule A" in m)
    assert 100 < ml < rule_a


def test_setpoint_change_pauses_instead_of_false_alarm():
    w = pw.Watcher(_model())
    rows = [_row(1550 + rng.normal(0, 1.6)) for _ in range(100)]
    rows += [_row(1440 + rng.normal(0, 1.6), sp=8.0) for _ in range(100)]
    msgs = [m for _, m in _feed(w, rows)]
    assert any("setpoint changed" in m for m in msgs)
    assert not any("LAYER" in m for m in msgs)


def test_stopped_pump_pauses_watch():
    w = pw.Watcher(_model())
    msgs = [m for _, m in _feed(w, [_row(0, running=False) for _ in range(5)])]
    assert msgs == ["watch paused: pump not running in Auto"]


def test_plc_bit_14_is_reported_even_when_paused():
    w = pw.Watcher(_model())
    assert "LAYER 0  PLC fault bit 14 (PID at min, flow high)" in w.step(_row(1330, fault=1 << 14, auto=False))


def test_watcher_reads_only_the_logger_nodes():
    nodes = list(pw.COLUMNS.values()) + list(pw.DRIFT_COLUMNS.values())
    for bad in ("Cmd", "PB", "Reset", "DriftEnable", "Rate", "Max"):
        assert not any(bad in n for n in nodes)
