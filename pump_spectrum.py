"""Split a logged signal into frequencies (FFT) and list the strongest swings.

Run:  python3 pump_spectrum.py pump_logs/<file>.csv            (the raw flow reading)
      python3 pump_spectrum.py pump_logs/<file>.csv speed      (any numeric column)

Our logger samples every 5 s, so it can only see swings slower than 10 s per cycle
(Nyquist: at least 2 samples per swing). Faster causes - vane pass, imbalance, bearings -
need a vibration sensor with its own fast data collector.
Prints the peaks and saves <file>_spectrum.png next to the log.
"""
import csv
import sys
from datetime import datetime

import numpy as np

from pump_frequencies import match_slow

MIN_PEAK_RATIO = 8.0       # a peak must be this many times the median noise level
SHORT_PEAK_RATIO = 5.0     # for windows under 20 min (e.g. a Manual test), where peaks stand out less


def load_signal(path, column="flow_error"):
    return _signal_from_rows(csv.DictReader(open(path)), column)


def _signal_from_rows(rows, column="flow_error"):
    t, y = [], []
    for r in rows:
        if r.get("flow", "") == "" or (r.get("running") not in (None, "True")):
            continue
        when = datetime.strptime(r["time"], "%Y-%m-%d %H:%M:%S").timestamp()
        val = float(r["flow"]) - float(r["flow_sp"]) if column == "flow_error" else float(r[column])
        t.append(when); y.append(val)
    return np.array(t), np.array(y)


def spectrum(t, y):
    """Resample to an even grid, remove the average and slow trend, window, FFT.
    Returns (dt, freqs in Hz, amplitude)."""
    dt = float(np.median(np.diff(t)))
    grid = np.arange(t[0], t[-1], dt)
    ys = np.interp(grid, t, y)
    ys = ys - np.polyval(np.polyfit(grid - grid[0], ys, 1), grid - grid[0])
    win = np.hanning(len(ys))
    amp = np.abs(np.fft.rfft(ys * win)) * 2 / win.sum()
    freqs = np.fft.rfftfreq(len(ys), dt)
    return dt, freqs[1:], amp[1:]


def peaks(freqs, amp, ratio=MIN_PEAK_RATIO, top=5):
    floor = np.median(amp)
    found = []
    for i in range(1, len(amp) - 1):
        if amp[i] > amp[i - 1] and amp[i] >= amp[i + 1] and amp[i] > ratio * floor:
            found.append((amp[i], freqs[i]))
    found.sort(reverse=True)
    return [(1 / f, a, a / floor) for a, f in found[:top]], floor


def plot(path, column, freqs, amp, dt, found):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    out = path.rsplit(".", 1)[0] + f"_{column}_spectrum.png"
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(1 / freqs, amp, color="#14202B", lw=1)
    for period, a, _ in found:
        ax.annotate(f"{period:.0f} s", (period, a), textcoords="offset points", xytext=(0, 8),
                    ha="center", color="#B23A0A", fontsize=11, fontweight="bold")
    ax.set_xscale("log")
    ax.set_xlabel("Period of the swing (seconds)  -  slower to the right")
    ax.set_ylabel("Size of the swing")
    ax.set_title(f"{column}: spectrum ({dt:.1f} s samples; swings faster than {2 * dt:.0f} s can't be seen)")
    ax.axvline(2 * dt, color="#B23A0A", ls="--", lw=1)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout(); fig.savefig(out, dpi=120); plt.close(fig)
    return out


def main(argv):
    path = argv[1]
    column = argv[2] if len(argv) > 2 else "flow"
    t, y = load_signal(path, column)
    dt, freqs, amp = spectrum(t, y)
    found, floor = peaks(freqs, amp, ratio=SHORT_PEAK_RATIO if len(y) < 240 else MIN_PEAK_RATIO)
    print(f"{len(y)} samples every {dt:.2f} s ({len(y) * dt / 60:.0f} min). "
          f"Can see swings slower than {2 * dt:.0f} s.")
    if not found:
        print("No clear peaks: the wobble is random noise with no repeating cause (table row RANDOM).")
    for period, a, r in found:
        print(f"  peak: one swing every {period:6.1f} s   size {a:.4f}   ({r:.0f}x the noise level)")
        keys = match_slow(period)
        if keys:
            print(f"        possible causes (frequency table): {', '.join(keys)}")
    if found:
        print("  Several causes share a period: put the loop in Manual (if safe) and watch the FLOW reading - flow goes steady = the loop itself"
              " (tuning or valve), flow keeps swinging = outside the loop or the transmitter. Ask the pump agent with these periods.")
    png = plot(path, column, freqs, amp, dt, found)
    if png:
        print(f"Chart: {png}")


if __name__ == "__main__":
    main(sys.argv)


# ---------------------------------------------------------------------------
# Agent tool: spectrum of the newest log (read-only: reads CSV files only)
# ---------------------------------------------------------------------------
import glob
import os
import time

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pump_logs")
STALE_SECONDS = 120        # newest row older than this = no logger running now


def latest_log(pump="101"):
    files = [f for f in glob.glob(os.path.join(LOG_DIR, f"*_PUMP-{pump}*.csv"))
             if not os.path.basename(f).startswith("demo")]
    return max(files, key=os.path.getmtime) if files else None


def _rows(path):
    return [r for r in csv.DictReader(open(path)) if r.get("flow", "") != ""]


def _mode(r):
    if r.get("running") != "True":
        return "stopped"
    return "Auto" if r.get("auto") == "True" else "Manual"


def spectrum_report(pump="101", minutes=30, now=None):
    """Spectrum of flow error, speed and PID output over the newest log's last `minutes`,
    only for the current mode (Auto or Manual), so a Manual test is judged on its own."""
    path = latest_log(str(pump).strip().upper().replace("PUMP-", ""))
    if not path:
        return ("No pump log found. Start one with: caffeinate -i python3 pump_logger.py 101 60 check "
                "(the agent can't start it). Do not guess.")
    rows = _rows(path)
    if not rows:
        return f"{os.path.basename(path)} has no readings yet. Do not guess."
    last = datetime.strptime(rows[-1]["time"], "%Y-%m-%d %H:%M:%S")
    age = (now or time.time()) - last.timestamp()
    mode = _mode(rows[-1])
    seg = []
    for r in reversed(rows):
        if _mode(r) != mode:
            break
        seg.append(r)
    seg.reverse()
    t_end = last.timestamp()
    seg = [r for r in seg if t_end - datetime.strptime(r["time"], "%Y-%m-%d %H:%M:%S").timestamp() <= minutes * 60]
    out = [f"Log {os.path.basename(path)}: last reading {last:%Y-%m-%d %H:%M:%S}"
           + (" (logger running now)." if age <= STALE_SECONDS
              else f" ({age / 60:.0f} min ago: NO logger is running, so this is old data)."),
           f"Current mode: {mode}, for the last {len(seg)} samples ({len(seg) * 5 / 60:.0f} min) analysed."]
    if mode == "stopped":
        return "\n".join(out + ["The pump is stopped in this part of the log: no spectrum. Do not guess."])
    if len(seg) < 36:
        return "\n".join(out + ["Fewer than 3 minutes in this mode: too short for a spectrum. "
                                "Wait a few minutes and ask again. Do not guess."])
    span = len(seg) * 5
    out.append(f"Periods up to {span / 3:.0f} s can be trusted (at least 3 cycles in this window); longer ones can't.")
    has_peaks = {}
    # Raw flow, NOT flow - setpoint: in Manual the PLC tracks the setpoint to the flow, which would subtract the swing away.
    for col, label in (("flow", "Flow reading"), ("speed", "Speed"), ("pid_out", "PID output")):
        t, y = _signal_from_rows(seg, col)
        _, freqs, amp = spectrum(t, y)
        found, _ = peaks(freqs, amp, ratio=SHORT_PEAK_RATIO if len(seg) < 240 else MIN_PEAK_RATIO)
        found = [p for p in found if p[0] <= span / 3]
        sd = float(np.std(y))
        if sd < 1e-3:                                   # a frozen value (e.g. speed in Manual): no spectrum
            has_peaks[col] = False
            out.append(f"- {label}: frozen (no change at all).")
            continue
        has_peaks[col] = bool(found)
        if not found:
            out.append(f"- {label}: no repeating swing, only random wobble (+/- {sd:.3f}).")
        else:
            parts = [f"{p:.0f} s (size {a:.3f}, {r:.0f}x noise)" for p, a, r in found]
            out.append(f"- {label}: peaks at {', '.join(parts)}.")
    if mode == "Auto":
        flow_p, out_p = has_peaks.get("flow"), has_peaks.get("speed") or has_peaks.get("pid_out")
        if out_p and not flow_p:
            out.append("PATTERN: the output (speed, PID) has a repeating swing but the flow reading has none (only random wobble). The PID is CANCELLING "
                       "a swinging disturbance in the process or in the measurement. This is NOT loop hunting or stiction "
                       "(those make the flow reading swing with the same rhythm too). Candidates: MEASUREMENT_SWING, EXTERNAL_CYCLE. "
                       "Decide with an independent flow check (in Auto): REAL flow SWINGS = the PID is following a false "
                       "reading (MEASUREMENT_SWING); REAL flow STEADY = the PID is cancelling a real disturbance (EXTERNAL_CYCLE).")
        elif out_p and flow_p:
            out.append("PATTERN: the flow reading and the output swing together. Candidates: LOOP_HUNTING, "
                       "VALVE_STICTION, LOOP_INTERACTION. The Manual test decides (watch the flow reading).")
    if mode == "Manual" and has_peaks.get("flow"):
        out.append("PATTERN (Manual): the flow reading still has a repeating swing while the pump is held steady. "
                   "The swing comes from OUTSIDE the loop - not loop hunting or stiction. Candidates: MEASUREMENT_SWING, "
                   "EXTERNAL_CYCLE. Decide with an independent flow check (in Manual): REAL flow STEADY = the reading is "
                   "false (MEASUREMENT_SWING); REAL flow SWINGS too = a real disturbance (EXTERNAL_CYCLE).")
    elif mode == "Manual":
        out.append("PATTERN (Manual): no repeating swing in the flow reading. If the output swung in Auto, the loop "
                   "itself made that swing (LOOP_HUNTING or VALVE_STICTION).")
    if mode == "Manual":
        out.append("In Manual the output is frozen, so only the flow reading tells: flow steady = the loop made the "
                   "swing; flow still swinging = outside the loop or the transmitter. Check against a second reading.")
    return "\n".join(out)
