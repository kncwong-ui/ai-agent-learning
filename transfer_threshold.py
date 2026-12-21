"""Step 3 of ML vs rules: choose epsilon with a labeled validation set and F1 (course 3).

Validation set (separate seeds from training and from the step 4 race):
- negatives: 30 healthy shifts (seeds 301-330)
- positives: each of the 8 single causes x 3 shifts (seeds 301-303)
A shift is FLAGGED if any window's log p(x) < epsilon (that is when a tech would be called).
"""
import numpy as np

import transfer_sim
from transfer_anomaly import train, feature_matrix, log_p

CAUSES = ["slow_speed_high", "ramp_longer", "thermal_slip", "heavy_body",
          "dh_busy", "comms_delay", "weak_brake", "encoder_slip"]
# Chosen from the validation run (see choose_epsilon): every epsilon from about -10.3 (worst
# healthy shift) down to -49.6 (mildest fault) gives F1 = 1.0. F1 alone cannot pick inside that
# plateau, so engineering judgement does: -20 is about twice the worst healthy score (margin for
# messier real data) while staying well above the faults, so warnings come earlier than at -30.
EPSILON = -20.0
HEALTHY_SEEDS = range(301, 331)
FAULT_SEEDS = range(301, 304)


def shift_min_log_p(causes, seed, mu, var):
    """The most unusual moment of a shift: the lowest log p over all its windows."""
    return float(log_p(feature_matrix(transfer_sim.simulate(causes, seed=seed)), mu, var).min())


def validation_set(mu, var):
    """List of (min log p, label, name); label 1 = faulty shift, 0 = healthy."""
    data = [(shift_min_log_p((), s, mu, var), 0, "healthy") for s in HEALTHY_SEEDS]
    data += [(shift_min_log_p((c,), s, mu, var), 1, c) for c in CAUSES for s in FAULT_SEEDS]
    return data


def f1_at(eps, data):
    tp = sum(1 for v, y, _ in data if v < eps and y == 1)
    fp = sum(1 for v, y, _ in data if v < eps and y == 0)
    fn = sum(1 for v, y, _ in data if v >= eps and y == 1)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return f1, prec, rec, tp, fp, fn


def choose_epsilon(data):
    """Try every gap between sorted scores, keep the best F1 (ties: the lowest epsilon = fewest false alarms)."""
    vals = sorted(v for v, _, _ in data)
    cands = [(a + b) / 2 for a, b in zip(vals, vals[1:])]
    best = max(cands, key=lambda e: (f1_at(e, data)[0], -e))
    return best, f1_at(best, data)
