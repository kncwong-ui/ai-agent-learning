"""Step 4 of ML vs rules: race the Gaussian anomaly model against the rule-based drift detector.

For every fault scenario, both detectors see the same shift one stop at a time:
- rules: transfer_watch.check_once (plain rules, needs 60 stops before judging)
- ML:    log p(x) of the last 20 stops < EPSILON (judges from stop 20)
Recorded: first warning time of each, and the first fault (stop outside the window).
False alarms: 20 fresh healthy shifts (seeds 401-420) never used in training or validation.

Usage: python transfer_race.py
"""
import tempfile
from datetime import datetime
from pathlib import Path

import transfer_sim
import transfer_watch as tw
from transfer_anomaly import train, feature_matrix, log_p
from transfer_features import WINDOW
from transfer_scenarios import SCENARIOS
from transfer_threshold import EPSILON

HEALTHY_TEST_SEEDS = range(401, 421)


def rules_first_warning(rows):
    state = {}
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(tw.MIN_CYCLES, len(rows) + 1):
            new, _ = tw.check_once(state, rows[:n], out_dir=Path(tmp))
            if new:
                return rows[n - 1]["timestamp"], [c for c, _ in new]
    return None, []


def ml_first_warning(rows, mu, var):
    lp = log_p(feature_matrix(rows), mu, var)
    for i, v in enumerate(lp):
        if v < EPSILON:
            return rows[i + WINDOW - 1]["timestamp"]
    return None


def first_fault(rows):
    return next((r["timestamp"] for r in rows if not r["in_window"]), None)


def minutes(a, b):
    """Minutes from a to b (positive = a before b)."""
    return round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60)


def run():
    mu, var = train()
    results = []
    for name, (causes, seed) in SCENARIOS.items():
        if not causes:
            continue
        rows = transfer_sim.simulate(causes, seed=seed)
        r, codes = rules_first_warning(rows)
        m = ml_first_warning(rows, mu, var)
        results.append({"scenario": name, "rules": r, "rule_codes": codes, "ml": m, "fault": first_fault(rows)})
    fa_rules = sum(1 for s in HEALTHY_TEST_SEEDS if rules_first_warning(transfer_sim.simulate((), seed=s))[0])
    fa_ml = sum(1 for s in HEALTHY_TEST_SEEDS if ml_first_warning(transfer_sim.simulate((), seed=s), mu, var))
    return results, fa_rules, fa_ml


def main():
    results, fa_rules, fa_ml = run()
    hm = lambda t: t[11:16] if t else "none"
    print(f"{'scenario':20} {'rules':>7} {'ML':>7} {'1st fault':>10}   ML vs rules")
    for r in results:
        if r["rules"] and r["ml"]:
            d = minutes(r["ml"], r["rules"])
            note = f"ML {d} min earlier" if d > 0 else (f"rules {-d} min earlier" if d < 0 else "same time")
        else:
            note = "only " + ("rules" if r["rules"] else "ML" if r["ml"] else "neither")
        print(f"{r['scenario']:20} {hm(r['rules']):>7} {hm(r['ml']):>7} {hm(r['fault']):>10}   {note}")
    n = len(HEALTHY_TEST_SEEDS)
    print(f"\nFalse alarms on {n} new healthy shifts: rules {fa_rules}/{n}, ML {fa_ml}/{n}")


if __name__ == "__main__":
    main()
