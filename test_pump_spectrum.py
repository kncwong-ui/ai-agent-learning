import numpy as np

import pump_spectrum as ps


def _signal(waves, n=720, dt=5.0, noise=0.03, seed=3):
    rng = np.random.default_rng(seed)
    t = np.arange(n) * dt
    y = rng.uniform(-noise, noise, n)
    for period, amp in waves:
        y += amp * np.sin(2 * np.pi * t / period)
    return t, y


def test_finds_two_hidden_waves():
    _, freqs, amp = ps.spectrum(*_signal([(120, 0.03), (40, 0.02)]))
    found, _ = ps.peaks(freqs, amp)
    periods = sorted(round(p) for p, _, _ in found)
    assert periods == [40, 120]


def test_random_noise_has_no_peaks():
    _, freqs, amp = ps.spectrum(*_signal([]))
    found, _ = ps.peaks(freqs, amp)
    assert found == []


def test_a_wave_faster_than_two_samples_is_not_seen_where_it_is():
    # 7 s swing with 5 s samples: below the 10 s limit, it shows up at the WRONG period (aliasing)
    _, freqs, amp = ps.spectrum(*_signal([(7, 0.05)]))
    found, _ = ps.peaks(freqs, amp)
    assert found and all(abs(p - 7) > 3 for p, _, _ in found)


# ---- agent tool: spectrum_report on the newest log ----
import csv
import math
from datetime import datetime, timedelta


def _write_log(path, segments, start=datetime(2026, 12, 31, 20, 0, 0)):
    """segments: list of (n_samples, mode, speed_fn(s), flow_fn(s)) with s = seconds since start."""
    rng = np.random.default_rng(5)
    fields = ["time", "running", "auto", "speed", "flow", "flow_sp", "pid_out"]
    t, rows = start, []
    for n, mode, speed_fn, flow_fn in segments:
        for _ in range(n):
            s = (t - start).total_seconds()
            speed = speed_fn(s) + rng.normal(0, 0.5)
            rows.append({"time": t.strftime("%Y-%m-%d %H:%M:%S"), "running": "True",
                         "auto": "True" if mode == "Auto" else "False",
                         "speed": f"{speed:.3f}", "flow": f"{flow_fn(s) + rng.uniform(-0.05, 0.05):.4f}",
                         "flow_sp": "9.0", "pid_out": f"{(speed - 1330) / 5.5:.3f}"})
            t += timedelta(seconds=5)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    return t


WAVE = lambda s: 3.0 * math.sin(2 * math.pi * s / 120)


def test_report_finds_the_swing_in_auto_and_says_logger_is_running(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2026-12-31_2000_PUMP-101_check.csv",
                     [(360, "Auto", lambda s: 1550 + WAVE(s), lambda s: 9.0)])
    text = ps.spectrum_report("PUMP-101", 30, now=end.timestamp())
    assert "logger running now" in text and "Current mode: Auto" in text
    assert "Speed: peaks at 120 s" in text
    assert "Flow reading: no repeating swing" in text


def test_manual_segment_judged_on_its_own_and_flow_still_swinging(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2026-12-31_2000_PUMP-101_manual_test.csv",
                     [(360, "Auto", lambda s: 1550 + WAVE(s), lambda s: 9.0),
                      (120, "Manual", lambda s: 1550, lambda s: 9.0 + 0.03 * math.sin(2 * math.pi * s / 120))])
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert "Current mode: Manual, for the last 120 samples" in text
    assert "Speed: frozen" in text or "Speed: no repeating swing" in text   # output frozen in Manual
    import re
    assert re.search(r"Flow reading: peaks at 1(19|20|21) s", text)  # the reading still swings
    assert "watch" not in text or "only the flow reading tells" in text


def test_old_log_is_flagged(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2026-12-31_2000_PUMP-101_check.csv", [(120, "Auto", lambda s: 1550, lambda s: 9.0)])
    assert "NO logger is running" in ps.spectrum_report("101", 30, now=end.timestamp() + 3600)


def test_no_log_refuses_to_guess(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    assert "Do not guess" in ps.spectrum_report("101")


def test_short_window_of_pure_noise_still_has_no_peaks(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    for seed in range(5):
        end = _write_log(tmp_path / f"2026-12-31_200{seed}_PUMP-101_noise.csv",
                         [(120, "Manual", lambda s: 1550, lambda s: 9.0)],
                         start=datetime(2026, 12, 31, 20, seed, 0))
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert text.count("only random wobble") == 3


def test_output_swinging_with_flat_flow_is_flagged_as_not_hunting(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2026-12-31_2000_PUMP-101_check.csv",
                     [(360, "Auto", lambda s: 1550 + WAVE(s), lambda s: 9.0)])
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert "NOT loop hunting" in text and "MEASUREMENT_SWING" in text


def test_flow_and_output_swinging_together_points_to_the_loop(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2026-12-31_2000_PUMP-101_check.csv",
                     [(360, "Auto", lambda s: 1550 + WAVE(s), lambda s: 9.0 + 0.04 * math.sin(2 * math.pi * s / 120))])
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert "swing together" in text and "LOOP_HUNTING" in text



def test_manual_setpoint_tracking_does_not_hide_the_swing(tmp_path, monkeypatch):
    # In Manual the PLC copies the flow into the setpoint: flow - setpoint would be ~0 and hide the waves
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    path = tmp_path / "2027-01-01_2000_PUMP-101_manual.csv"
    end = _write_log(path, [(240, "Manual", lambda s: 1550, lambda s: 9.0 + 0.03 * math.sin(2 * math.pi * s / 120))])
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        r["flow_sp"] = r["flow"]                      # setpoint tracking
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    import re
    assert re.search(r"Flow reading: peaks at 1(19|20|21) s", ps.spectrum_report("101", 30, now=end.timestamp()))



def test_frozen_output_is_called_frozen_not_a_peak(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    path = tmp_path / "2027-01-01_2000_PUMP-101_manual.csv"
    end = _write_log(path, [(240, "Manual", lambda s: 1550, lambda s: 9.0)])
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        r["speed"], r["pid_out"] = "1550.0", "40.0"
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert "Speed: frozen" in text and "PID output: frozen" in text



def test_manual_swing_in_flow_gives_outside_the_loop_pattern(tmp_path, monkeypatch):
    monkeypatch.setattr(ps, "LOG_DIR", str(tmp_path))
    end = _write_log(tmp_path / "2027-01-01_2000_PUMP-101_m.csv",
                     [(240, "Manual", lambda s: 1550, lambda s: 9.0 + 0.03 * math.sin(2 * math.pi * s / 120))])
    text = ps.spectrum_report("101", 30, now=end.timestamp())
    assert "PATTERN (Manual)" in text and "OUTSIDE the loop" in text and "REAL flow STEADY = the reading is false" in text
