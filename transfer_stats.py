"""Statistics for transfer stop positions.

The agent never does arithmetic itself: this tool does the math and returns
plain numbers, the way the PLC calculates and the HMI only displays.

What it measures (all in encoder counts, error = stop_count - target):
  center   average error            -> is the group of stops off-center? (bias)
  spread   standard deviation, last hour -> how wide is the group now?
  tails    last hour: how far the high side and the low side reach from the middle
           -> one-sided upward = something only ever pushes further (brake)
  trend    change of the average per hour over the shift (thermal drift)
  step     the biggest sudden jump between the 20 stops before and after a moment
           (encoder or coupling slip)
  bodies   average error per body style (heavy bodies coast further)
  margin   distance from the stops to each limit, and hours until the stops
           reach the upper or lower limit at the current trend
"""
import csv
import statistics
from datetime import datetime
from pathlib import Path

CYCLE_FILE = Path(__file__).parent / "transfer_cycles.csv"
STEP_WINDOW = 20          # stops compared before / after a moment
STEP_MIN = 8.0            # counts: a jump at least this big is reported as a step


def load_cycles(path=CYCLE_FILE):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("cycle", "stop_count", "lower", "upper", "in_window"):
            r[k] = int(r[k])
        if "zero_speed_count" in r:
            r["zero_speed_count"] = int(r["zero_speed_count"])
        if "slow_speed" in r:
            r["slow_speed"] = float(r["slow_speed"])
    return rows


def _slope_per_hour(times_h, values):
    """Least-squares slope (counts per hour)."""
    mt, mv = statistics.mean(times_h), statistics.mean(values)
    den = sum((t - mt) ** 2 for t in times_h)
    return 0.0 if den == 0 else sum((t - mt) * (v - mv) for t, v in zip(times_h, values)) / den


def biggest_step(errors, window=STEP_WINDOW):
    """(size, index) of the largest jump between the averages of the stops just before
    and just after one point."""
    best, at = 0.0, None
    for k in range(window, len(errors) - window + 1):
        jump = statistics.mean(errors[k:k + window]) - statistics.mean(errors[k - window:k])
        if abs(jump) > abs(best):
            best, at = jump, k
    return best, at


def analyze(rows):
    """Return a dict of numbers describing the stops. Needs at least 2 x STEP_WINDOW cycles."""
    lower, upper = rows[0]["lower"], rows[0]["upper"]
    target = (lower + upper) / 2
    errors = [r["stop_count"] - target for r in rows]
    t0 = datetime.fromisoformat(rows[0]["timestamp"])
    hours = [(datetime.fromisoformat(r["timestamp"]) - t0).total_seconds() / 3600 for r in rows]
    last = errors[-60:] if len(errors) >= 60 else errors   # the last hour: how the line behaves NOW
    q = statistics.quantiles(last, n=20)              # q[0]=5%, q[9]=50%, q[18]=95%
    p5, p50, p95 = q[0], q[9], q[18]
    mean, sd = statistics.mean(errors), statistics.stdev(last)
    slope = _slope_per_hour(hours, errors)
    step, step_i = biggest_step(errors)
    recent_high = statistics.mean(last) + 2 * statistics.stdev(last)
    recent_low = statistics.mean(last) - 2 * statistics.stdev(last)
    half = (upper - lower) / 2
    by_body = {}
    for r, e in zip(rows, errors):
        by_body.setdefault(r["body_style"], []).append(e)
    result = {
        "station": rows[0]["station"],
        "from": rows[0]["timestamp"], "to": rows[-1]["timestamp"],
        "cycles": len(rows),
        "faults": sum(1 for r in rows if not r["in_window"]),
        "target": target, "lower": lower, "upper": upper,
        "mean_error": round(mean, 1),
        "spread_sd": round(sd, 1),
        "high_tail": round(p95 - p50, 1),           # how far the high side reaches
        "low_tail": round(p50 - p5, 1),             # how far the low side reaches
        "trend_per_hour": round(slope, 1),
        "first_hour_mean": round(statistics.mean(errors[:60]), 1),
        "last_hour_mean": round(statistics.mean(last), 1),
        "step_size": round(step, 1) if abs(step) >= STEP_MIN else 0.0,
        "step_at": rows[step_i]["timestamp"] if abs(step) >= STEP_MIN else None,
        "body_means": {b: round(statistics.mean(v), 1) for b, v in sorted(by_body.items())},
        "margin_upper": round(half - recent_high, 1),   # counts left before ~2.5% of stops fault high
        "margin_lower": round(recent_low + half, 1),
        "hours_to_upper": None, "hours_to_lower": None,
        "far_high": sum(1 for e in errors if e - statistics.median(errors) > 15),
        "far_low": sum(1 for e in errors if statistics.median(errors) - e > 15),
    }
    if "slow_speed" in rows[0]:
        speeds = [r["slow_speed"] for r in rows]
        result["speed_mean"] = round(statistics.mean(speeds), 1)
        result["speed_first_hour"] = round(statistics.mean(speeds[:60]), 1)
        result["speed_last_hour"] = round(statistics.mean(speeds[-60:]), 1)
    if "zero_speed_count" in rows[0]:
        creeps = [r["stop_count"] - r["zero_speed_count"] for r in rows]
        moved = [c for c in creeps if abs(c) >= 3]
        result["creep_stops"] = len(moved)
        result["creep_forward"] = sum(1 for c in moved if c > 0)
        result["creep_back"] = sum(1 for c in moved if c < 0)
        result["creep_max"] = max((abs(c) for c in creeps), default=0)
    if slope > 0.5 and result["margin_upper"] > 0:
        result["hours_to_upper"] = round(result["margin_upper"] / slope, 1)
    if slope < -0.5 and result["margin_lower"] > 0:
        result["hours_to_lower"] = round(result["margin_lower"] / -slope, 1)
    return result


def describe_stops(path=None):
    """Readable report for the agent: numbers only, no diagnosis."""
    if path is None:
        path = CYCLE_FILE        # looked up at call time, so tests and evals can swap the file
    try:
        rows = load_cycles(path)
    except FileNotFoundError:
        return "No transfer cycle data found. Do not guess stop positions."
    if len(rows) < 2 * STEP_WINDOW:
        return f"Only {len(rows)} cycles recorded; at least {2 * STEP_WINDOW} are needed. Do not guess."
    a = analyze(rows)
    bodies = "; ".join(f"{b} {m:+}" for b, m in a["body_means"].items())
    lines = [
        f"Stop statistics for {a['station']}, {a['from']} to {a['to']} ({a['cycles']} cycles). "
        f"Error = stop count minus target {a['target']:.0f}; window {a['lower']}..{a['upper']} "
        f"(+-{(a['upper'] - a['lower']) / 2:.0f} counts).",
        f"- Faults (out of window): {a['faults']}",
        f"- Center (average error): {a['mean_error']:+} counts",
        f"- Spread in the last hour (standard deviation): {a['spread_sd']} counts (a healthy line is about 2)",
        f"- Last hour: high side reaches {a['high_tail']} counts above the middle; low side {a['low_tail']} below "
        f"(equal on a healthy line; a much bigger high side means stops only ever overshoot)",
        f"- Trend: {a['trend_per_hour']:+} counts per hour; first hour average {a['first_hour_mean']:+}, "
        f"last hour average {a['last_hour_mean']:+}",
        (f"- Sudden step: {a['step_size']:+} counts at {a['step_at']}" if a["step_at"]
         else "- Sudden step: none found"),
        f"- Average error by body style: {bodies}",
        f"- Far overshoots (more than 15 counts above the middle): {a['far_high']}; "
        f"far undershoots: {a['far_low']} (a healthy line has none)",
        f"- Margin now: {a['margin_upper']} counts to the upper limit, {a['margin_lower']} to the lower "
        f"(based on the last hour, average +-2 standard deviations; negative = already faulting)",
    ]
    if "speed_mean" in a:
        lines.append(f"- Real slow speed: average {a['speed_mean']} counts/s; first hour {a['speed_first_hour']}, "
                     f"last hour {a['speed_last_hour']} (commissioned at 100)")
    if "creep_stops" in a:
        lines.append(f"- Creep after zero speed (count changed by 3 or more before the window check): "
                     f"{a['creep_stops']} stops ({a['creep_forward']} forward, {a['creep_back']} back), "
                     f"largest {a['creep_max']} counts (a healthy line has none)")
    if a["hours_to_upper"] is not None:
        lines.append(f"- At this trend the stops reach the upper limit in about {a['hours_to_upper']} h")
    if a["hours_to_lower"] is not None:
        lines.append(f"- At this trend the stops reach the lower limit in about {a['hours_to_lower']} h")
    return "\n".join(lines)


if __name__ == "__main__":
    print(describe_stops())
