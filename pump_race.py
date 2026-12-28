"""Week 3: ML vs rules on REAL home-lab data (PUMP-101 transmitter drift).

Train:  Gaussian anomaly detector on 3 healthy runs (SP 8, 9, 11; noise on).
Check:  no false alarms on healthy data it never saw.
Race:   on the drift run, who warns first?
          ML    - log p(x) < epsilon for 3 samples in a row (15 s)
          Rule A - speed 20 rpm below normal for this setpoint, for 1 minute
          Rule B - PID output below 5 % for 1 minute ("PID near limit")
          PLC   - fault word bit 14
Reads CSV files only. Never talks to the PLC.
"""
import csv
from datetime import datetime

import numpy as np

from transfer_anomaly import log_p

LOG = "pump_logs/"
TRAIN_FILES = [LOG + "2026-12-26_1956_PUMP-101_healthy_SP9_noise.csv",
               LOG + "2026-12-26_2144_PUMP-101_healthy_SP8_noise.csv",
               LOG + "2026-12-27_0534_PUMP-101_healthy_SP11_noise.csv"]
HOLDOUT_FILE = LOG + "2026-12-26_1855_PUMP-101_healthy_SP9_noise.csv"
DRIFT_FILE = LOG + "2026-12-27_0644_PUMP-101_drift_SP9.csv"

WINDOW = 60                       # 60 samples x 5 s = 5 minutes
FEATURES = ["mean_error", "spread_error", "mean_speed_gap", "spread_speed_gap"]
FLOOR = np.array([0.005, 0.005, 0.25, 0.25])   # smallest spread allowed per feature
MARGIN = 5.0                      # epsilon = lowest healthy score - MARGIN
ML_PERSIST = 3                    # samples in a row (15 s)
RULE_PERSIST = 12                 # samples in a row (1 min)
RULE_A_RPM = 20.0
RULE_B_PID = 5.0


def load(path):
    rows = []
    for r in csv.DictReader(open(path)):
        if r["flow"] == "":
            continue                                   # blank while disconnected
        rows.append({
            "time": datetime.strptime(r["time"], "%Y-%m-%d %H:%M:%S"),
            "flow": float(r["flow"]), "flow_sp": float(r["flow_sp"]),
            "speed": float(r["speed"]), "pid": float(r["pid_out"]),
            "fault": int(float(r["fault_word"] or 0)),
            "drift_on": r.get("drift_on") == "True",
            "offset": float(r.get("flow_offset") or 0),
        })
    return rows


def fit_normal_speed(rows):
    """Straight line: normal speed for a flow setpoint, learned from healthy data."""
    b, a = np.polyfit([r["flow_sp"] for r in rows], [r["speed"] for r in rows], 1)
    return a, b


def speed_gap(r, line):
    a, b = line
    return r["speed"] - (a + b * r["flow_sp"])


def window_features(rows, line):
    """One row per sample once 60 samples are available (index i = last sample)."""
    err = np.array([r["flow"] - r["flow_sp"] for r in rows])
    gap = np.array([speed_gap(r, line) for r in rows])
    out = []
    for i in range(WINDOW - 1, len(rows)):
        e, g = err[i - WINDOW + 1:i + 1], gap[i - WINDOW + 1:i + 1]
        out.append([e.mean(), e.std(), g.mean(), g.std()])
    return np.array(out)


def fit(X):
    return X.mean(axis=0), np.maximum(X.var(axis=0), FLOOR ** 2)


def first_run(flags, persist):
    """Index of the sample that completes the first run of `persist` True flags."""
    run = 0
    for i, f in enumerate(flags):
        run = run + 1 if f else 0
        if run >= persist:
            return i
    return None


def train():
    healthy = [load(p) for p in TRAIN_FILES]
    line = fit_normal_speed([r for rows in healthy for r in rows])
    X = np.vstack([window_features(rows, line) for rows in healthy])
    mu, var = fit(X)
    epsilon = log_p(X, mu, var).min() - MARGIN
    return line, mu, var, epsilon


def ml_flags(rows, model):
    line, mu, var, eps = model
    scores = log_p(window_features(rows, line), mu, var)
    return [False] * (WINDOW - 1) + list(scores < eps), scores


def rule_a_flags(rows, line):
    return [speed_gap(r, line) < -RULE_A_RPM for r in rows]


def rule_b_flags(rows):
    return [r["pid"] < RULE_B_PID for r in rows]


def plc_flags(rows):
    return [bool(r["fault"] & (1 << 14)) for r in rows]


def report(name, idx, rows, t_on):
    if idx is None:
        return f"  {name:<34} never"
    r = rows[idx]
    mins = (r["time"] - t_on).total_seconds() / 60
    return (f"  {name:<34} {r['time']:%H:%M:%S}  {mins:6.1f} min after drift ON   "
            f"real flow short by {r['offset']:.2f} L/min ({r['offset'] / r['flow_sp'] * 100:.1f} %)")


def main():
    model = train()
    line, mu, var, eps = model
    print(f"Normal speed = {line[0]:.1f} + {line[1]:.2f} x flow SP   (SP 9 -> {line[0] + 9 * line[1]:.0f} rpm)")
    print(f"epsilon = {eps:.1f}")

    hold = load(HOLDOUT_FILE)
    hf, hs = ml_flags(hold, model)
    print(f"\nHealthy hold-out: {len(hs)} windows, lowest score {hs.min():.1f}, "
          f"ML false alarms: {'none' if first_run(hf, ML_PERSIST) is None else 'YES'}, "
          f"rule A: {'none' if first_run(rule_a_flags(hold, line), RULE_PERSIST) is None else 'YES'}, "
          f"rule B: {'none' if first_run(rule_b_flags(hold), RULE_PERSIST) is None else 'YES'}")

    rows = load(DRIFT_FILE)
    t_on = next(r["time"] for r in rows if r["drift_on"])
    pre = [r for r in rows if r["time"] < t_on]
    pf, _ = ml_flags(rows, model)
    early = first_run(pf, ML_PERSIST)
    print(f"Drift file before drift ON: {len(pre)} samples, ML false alarm: "
          f"{'YES' if early is not None and rows[early]['time'] < t_on else 'none'}")

    print(f"\nRace on the drift run (drift ON at {t_on:%H:%M:%S}):")
    print(report("ML (Gaussian, 5-min window)", first_run(pf, ML_PERSIST), rows, t_on))
    print(report(f"Rule A: speed {RULE_A_RPM:.0f} rpm below normal", first_run(rule_a_flags(rows, line), RULE_PERSIST), rows, t_on))
    print(report(f"Rule B: PID output below {RULE_B_PID:.0f} %", first_run(rule_b_flags(rows), RULE_PERSIST), rows, t_on))
    print(report("PLC fault bit 14", first_run(plc_flags(rows), 1), rows, t_on))
    at_min = next((i for i, r in enumerate(rows) if r["speed"] <= 1330.05), None)
    print(report("(pump reaches 1330 rpm minimum)", at_min, rows, t_on))


if __name__ == "__main__":
    main()
