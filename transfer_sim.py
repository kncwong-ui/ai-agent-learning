"""Transfer line simulator (lift-and-transfer rail, one stop position per cycle).

It writes the kind of record a historian would keep for every transfer:
when it stopped, which body style it carried, and the encoder count where it
stopped, checked against the PLC window (LIM lower/upper).

Causes can be switched on to reproduce real problems. Each cause changes WHERE
the carriage stops, the way it does on the line:
  bias          stop point no longer matches the carriage: every stop lands high
  thermal       gearbox oil and brake warm up during the shift: stops drift high
  heavy_body    heavier body styles coast further before stopping
  late_brake    brake sets late or slips on some stops: they slide further, never shorter
  encoder_slip  coupling slips once: every stop after it is shifted
  comms_delay   the stop command arrives late now and then: random big overshoots

Run:  python transfer_sim.py thermal               (one cause)
      python transfer_sim.py bias heavy_body       (several causes)
      python transfer_sim.py normal --seed 7
"""
import csv
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

TARGET = 10000            # encoder count at the center of the window
LOWER = 9980              # PLC LIM lower limit
UPPER = 10020             # PLC LIM upper limit
CYCLE_SECONDS = 60        # one transfer per minute
SHIFT_HOURS = 8
NORMAL_SPREAD = 3.0       # counts (standard deviation) on a healthy line
OUT_FILE = Path(__file__).parent / "transfer_cycles.csv"
FIELDS = ["timestamp", "cycle", "station", "body_style", "stop_count",
          "lower", "upper", "in_window"]
CAUSES = ("bias", "thermal", "heavy_body", "late_brake", "encoder_slip", "comms_delay")


def simulate(causes=(), seed=1, start="2026-12-02 07:00:00", station="ST04"):
    """Return one shift of cycle records as a list of dicts."""
    unknown = set(causes) - set(CAUSES)
    if unknown:
        raise ValueError(f"Unknown cause(s): {', '.join(sorted(unknown))}")
    rng = random.Random(seed)              # same seed = same shift, so tests and evals repeat
    t0 = datetime.fromisoformat(start)
    cycles = SHIFT_HOURS * 3600 // CYCLE_SECONDS
    slip_at = rng.randint(cycles // 3, 2 * cycles // 3)
    rows = []
    for n in range(cycles):
        hours = n * CYCLE_SECONDS / 3600
        body = "SUV" if rng.random() < 0.3 else "SEDAN"
        error = rng.gauss(0, NORMAL_SPREAD)
        if "bias" in causes:
            error += 12
        if "thermal" in causes:
            error += 18 * (1 - math.exp(-hours / 2.0))     # warms up, levels off
        if "heavy_body" in causes and body == "SUV":
            error += 9
        if "late_brake" in causes and rng.random() < 0.4:
            error += rng.expovariate(1 / 9)                 # some stops slide further, never shorter
        if "encoder_slip" in causes and n >= slip_at:
            error += 15
        if "comms_delay" in causes and rng.random() < 0.03:
            error += rng.uniform(22, 35)
        stop = round(TARGET + error)
        rows.append({
            "timestamp": (t0 + timedelta(seconds=n * CYCLE_SECONDS)).strftime("%Y-%m-%d %H:%M:%S"),
            "cycle": n + 1, "station": station, "body_style": body,
            "stop_count": stop, "lower": LOWER, "upper": UPPER,
            "in_window": int(LOWER <= stop <= UPPER),
        })
    return rows


def write_csv(rows, path=OUT_FILE):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def hourly_summary(rows):
    """Text table: average stop error and faults per hour of the shift."""
    lines = ["Hour   avg error   min..max (counts)   faults"]
    for h in range(SHIFT_HOURS):
        hour = rows[h * 60:(h + 1) * 60]
        errs = [r["stop_count"] - TARGET for r in hour]
        faults = sum(1 for r in hour if not r["in_window"])
        lines.append(f"{h + 1:>4}   {sum(errs) / len(errs):+9.1f}   {min(errs):+4d} .. {max(errs):+4d}"
                     f"        {faults:>3}")
    return "\n".join(lines)


def main(argv):
    seed = 1
    if "--seed" in argv:
        i = argv.index("--seed")
        seed = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    causes = [a for a in argv if a != "normal"]
    rows = simulate(causes, seed=seed)
    write_csv(rows)
    faults = sum(1 for r in rows if not r["in_window"])
    print(f"Causes: {', '.join(causes) or 'none (healthy line)'}   seed {seed}")
    print(f"Window {LOWER}..{UPPER} (target {TARGET}). {len(rows)} cycles, {faults} out of window.")
    print(hourly_summary(rows))
    print(f"Saved to {OUT_FILE.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
