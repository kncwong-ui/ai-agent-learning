"""Step 1 of ML vs rules: features for anomaly detection on transfer stops.

Each stop becomes a few numbers the model judges it by. Two kinds:
- this stop:   error (counts past target), creep (count change after zero speed), slow speed
- recent trend (last WINDOW stops): mean error, spread of error, largest error, mean |creep|, mean slow speed
The rolling ones let a slow drift show up, which a single stop cannot. Step 1 showed that the
single-stop features are too noisy, so the model uses MODEL_FEATURES (the rolling ones) only.
"""
import statistics

WINDOW = 20
MIN_SPREAD = 0.5   # counts: a healthy line has zero creep, and a Gaussian cannot divide by 0
NAMES = ["error", "creep", "slow_speed", "mean_error_20", "spread_20", "max_error_20",
         "mean_abs_creep_20", "mean_speed_20"]
MODEL_FEATURES = ["mean_error_20", "spread_20", "max_error_20", "mean_abs_creep_20", "mean_speed_20"]


def stop_features(rows):
    """One feature list per stop, from the WINDOW-th stop on (earlier stops have no full window)."""
    target = (rows[0]["lower"] + rows[0]["upper"]) / 2
    err = [r["stop_count"] - target for r in rows]
    creep = [r["stop_count"] - r["zero_speed_count"] for r in rows]
    speed = [r["slow_speed"] for r in rows]
    out = []
    for i in range(WINDOW - 1, len(rows)):
        w = slice(i - WINDOW + 1, i + 1)
        out.append([err[i], creep[i], speed[i],
                    statistics.mean(err[w]), statistics.stdev(err[w]), max(err[w]),
                    statistics.mean(abs(c) for c in creep[w]), statistics.mean(speed[w])])
    return out
