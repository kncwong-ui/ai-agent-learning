"""Transfer line simulator, version 2: built on how the transfer really stops.

Sequence on the line (from Kevin's description):
  fast speed -> slowdown point -> slow speed -> PLC sees the target count (read from
  the drive over DH+) -> stop command -> drive ramps slow speed down to zero ->
  holding brake sets -> timer -> window check -> pins and clamps.

Where the carrier really stops (counts past the stop command point):
  overshoot = slow speed x delay  +  slow speed x stop ramp time / 2
              (DH+ update, PLC scan,     (distance while the drive ramps
               drive response)            from slow speed to zero)
The stop command point was set at commissioning so a healthy line lands on target.
After zero speed, the carrier can creep a little before the holding brake grips;
the PLC checks the window after the timer, so the creep counts.

Windows: narrow (control: out = fault, pins cannot go in) and wide (monitoring only).

Causes that can be switched on:
  slow_speed_high  slow speed set higher than at commissioning: every stop further
  thermal_slip     V/Hz drive: as the gearbox warms, less drag, less motor slip,
                   so the REAL slow speed rises during the shift
  ramp_longer      drive stop ramp from slow speed made longer: every stop further
  heavy_body       heavier bodies: the drive's bus regulator stretches the stop ramp
  dh_busy          DH+ busier: the delay gets longer and more variable (only ever later)
  comms_delay      now and then the stop command is very late: random big overshoots
  weak_brake       holding brake grips late: the carrier creeps after zero speed
  encoder_slip     encoder coupling slips once: every count after it is shifted

Run:  python transfer_sim.py thermal_slip
      python transfer_sim.py normal --seed 7
"""
import csv
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

TARGET = 10000
NARROW = 20               # control window: target +-20 counts
WIDE = 40                 # monitoring window: target +-40 counts
SLOW_SPEED = 100.0        # counts per second at slow speed (healthy)
DELAY = 0.085             # s, average DH+ update + PLC scan + drive response
DELAY_JITTER = 0.05       # s, the delay varies between 0 and this much extra
RAMP = 0.20               # s, drive stop ramp from slow speed to zero
STOP_POINT = TARGET - SLOW_SPEED * (DELAY + RAMP / 2)   # set at commissioning
CYCLE_SECONDS = 60
SHIFT_HOURS = 8
OUT_FILE = Path(__file__).parent / "transfer_cycles.csv"
FIELDS = ["timestamp", "cycle", "station", "body_style", "slow_speed",
          "zero_speed_count", "stop_count", "lower", "upper", "in_window",
          "wide_lower", "wide_upper", "in_wide"]
CAUSES = ("slow_speed_high", "thermal_slip", "ramp_longer", "heavy_body",
          "dh_busy", "comms_delay", "weak_brake", "encoder_slip")


def simulate(causes=(), seed=1, start="2026-12-04 07:00:00", station="ST04"):
    """Return one shift of cycle records as a list of dicts."""
    unknown = set(causes) - set(CAUSES)
    if unknown:
        raise ValueError(f"Unknown cause(s): {', '.join(sorted(unknown))}")
    rng = random.Random(seed)
    t0 = datetime.fromisoformat(start)
    cycles = SHIFT_HOURS * 3600 // CYCLE_SECONDS
    slip_at = rng.randint(cycles // 3, 2 * cycles // 3)
    rows = []
    for n in range(cycles):
        hours = n * CYCLE_SECONDS / 3600
        body = "SUV" if rng.random() < 0.3 else "SEDAN"

        speed = SLOW_SPEED * rng.gauss(1, 0.01)                     # real slow speed
        if "slow_speed_high" in causes:
            speed *= 1.6
        if "thermal_slip" in causes:
            speed *= 1 + 0.6 * (1 - math.exp(-hours / 2.0))         # warms up, levels off

        delay = DELAY - DELAY_JITTER / 2 + rng.uniform(0, DELAY_JITTER)
        if "dh_busy" in causes:
            delay += rng.expovariate(1 / 0.05)                       # mostly short, sometimes long; only ever later
        if "comms_delay" in causes and rng.random() < 0.03:
            delay += rng.uniform(0.22, 0.35)

        ramp = RAMP
        if "ramp_longer" in causes:
            ramp *= 2.0
        if "heavy_body" in causes and body == "SUV":
            ramp *= 1.6

        zero_speed = STOP_POINT + speed * delay + speed * ramp / 2 + rng.gauss(0, 1.5)
        creep = 0.0
        if "weak_brake" in causes and rng.random() < 0.4:
            creep = rng.choice([-1, 1]) * rng.uniform(3, 12)        # gearbox spring-back or pin push
        offset = 15 if ("encoder_slip" in causes and n >= slip_at) else 0

        zero_count = round(zero_speed + offset)
        check_count = round(zero_speed + creep + offset)            # what the PLC checks after the timer
        rows.append({
            "timestamp": (t0 + timedelta(seconds=n * CYCLE_SECONDS)).strftime("%Y-%m-%d %H:%M:%S"),
            "cycle": n + 1, "station": station, "body_style": body,
            "slow_speed": round(speed, 1),
            "zero_speed_count": zero_count, "stop_count": check_count,
            "lower": TARGET - NARROW, "upper": TARGET + NARROW,
            "in_window": int(abs(check_count - TARGET) <= NARROW),
            "wide_lower": TARGET - WIDE, "wide_upper": TARGET + WIDE,
            "in_wide": int(abs(check_count - TARGET) <= WIDE),
        })
    return rows


def write_csv(rows, path=OUT_FILE):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def hourly_summary(rows):
    lines = ["Hour   slow speed   avg error   min..max (counts)   faults   wide-window outs"]
    for h in range(SHIFT_HOURS):
        hour = rows[h * 60:(h + 1) * 60]
        errs = [r["stop_count"] - TARGET for r in hour]
        speed = sum(r["slow_speed"] for r in hour) / len(hour)
        faults = sum(1 for r in hour if not r["in_window"])
        wide = sum(1 for r in hour if not r["in_wide"])
        lines.append(f"{h + 1:>4}   {speed:>10.1f}   {sum(errs) / len(errs):+9.1f}   "
                     f"{min(errs):+4d} .. {max(errs):+4d}        {faults:>3}      {wide:>3}")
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
    print(f"Control window {TARGET - NARROW}..{TARGET + NARROW}, monitoring window "
          f"{TARGET - WIDE}..{TARGET + WIDE}. {len(rows)} cycles, {faults} faults.")
    print(hourly_summary(rows))
    print(f"Saved to {OUT_FILE.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
