"""Step 5: transfer drift detector (early warning).

Watches the latest transfer stops and warns BEFORE the line faults: stops drifting
toward a limit, margin getting small, a sudden step, creep after the stop, or
random far overshoots. The rules are plain numbers (no AI, no API cost). When a
rule trips it saves a warning; with the agent turned on it also asks the transfer
agent which cause fits.

Read-only: it reads transfer_cycles.csv and writes only to warnings/.

Run live:    python transfer_watch.py                (Ctrl+C to stop)
Replay:      python transfer_watch.py --replay thermal_slip
             python transfer_watch.py --replay thermal_slip --agent   (uses API credits)
"""
import sys
import time
import tempfile
from datetime import datetime
from pathlib import Path

import transfer_stats
from transfer_stats import load_cycles, analyze

HERE = Path(__file__).parent
OUT_DIR = HERE / "warnings"
POLL_SECONDS = 60
WINDOW = 180               # cycles looked at: the last 3 hours at 1 cycle per minute
MIN_CYCLES = 60            # need at least an hour of stops before judging
WARN_HOURS = 3.0           # warn when a limit is less than this many hours away
TREND_MIN = 0.8            # counts per hour, same as the THERMAL_SLIP fingerprint
MARGIN_MIN = 5.0           # counts left to a limit (last hour, average +-2 sd)
CREEP_MIN = 10             # stops that crept 3+ counts in the window
FAR_MIN = 3                # far overshoots (15+ counts above the middle) in the window
COOLDOWN_SECONDS = 3600    # the same warning again only after 1 hour
MAX_PER_HOUR = 3           # reports per hour (API cost cap with --agent)


def find_warnings(a, step_in_window=False):
    """Rules on the numbers from analyze(). Returns a list of (code, text).
    step_in_window: a step found earlier is still inside the window."""
    found = []
    step = bool(a["step_size"]) or step_in_window   # a step makes a fake trend: report the step only
    if not step and a["hours_to_upper"] is not None and a["hours_to_upper"] < WARN_HOURS \
            and a["trend_per_hour"] >= TREND_MIN:
        found.append(("DRIFT_UP", f"stops moving up {a['trend_per_hour']:+} counts/h; "
                                  f"upper limit in about {a['hours_to_upper']} h"))
    if not step and a["hours_to_lower"] is not None and a["hours_to_lower"] < WARN_HOURS \
            and a["trend_per_hour"] <= -TREND_MIN:
        found.append(("DRIFT_DOWN", f"stops moving down {a['trend_per_hour']:+} counts/h; "
                                    f"lower limit in about {a['hours_to_lower']} h"))
    if a["margin_upper"] < MARGIN_MIN:
        found.append(("LOW_MARGIN_UPPER", f"only {a['margin_upper']} counts left to the upper limit"))
    if a["margin_lower"] < MARGIN_MIN:
        found.append(("LOW_MARGIN_LOWER", f"only {a['margin_lower']} counts left to the lower limit"))
    if a["step_size"]:
        found.append(("STEP", f"sudden step of {a['step_size']:+} counts at {a['step_at']}"))
    if a.get("creep_stops", 0) >= CREEP_MIN:
        found.append(("CREEP", f"{a['creep_stops']} stops crept after zero speed "
                               f"({a['creep_forward']} forward, {a['creep_back']} back)"))
    if a["far_high"] >= FAR_MIN:
        found.append(("FAR_OVERSHOOTS", f"{a['far_high']} far overshoots"))
    return found


def build_question(station, when, warnings, faults):
    lines = "; ".join(text for _, text in warnings)
    return (f"Automatic early warning for {station} at {when}: {lines}. "
            f"Faults so far in the last {WINDOW} cycles: {faults}. "
            "Which cause from the table fits, how urgent is it, and what should be checked "
            "at the next break? This is an automatic report: nobody is waiting to answer "
            "questions, so give your best diagnosis from the tools.")


def save_warning(station, when, warnings, a, answer=None, out_dir=None):
    out_dir = out_dir or OUT_DIR
    out_dir.mkdir(exist_ok=True)
    codes = "_".join(code for code, _ in warnings)
    stamp = when.replace(" ", "_").replace(":", "")[:15]
    path = out_dir / f"{stamp}_{station}_{codes}.md"
    body = [f"# {station} early warning: {', '.join(c for c, _ in warnings)}",
            f"\n**Stop time:** {when}  \n**Written:** {datetime.now():%Y-%m-%d %H:%M:%S} "
            "(automatic, read-only)\n", "## Warnings\n"]
    body += [f"- **{code}**: {text}" for code, text in warnings]
    body.append(f"\n## Numbers\n\n- Faults in window: {a['faults']}\n"
                f"- Center {a['mean_error']:+}, last hour {a['last_hour_mean']:+}, "
                f"spread {a['spread_sd']}\n- Margin: {a['margin_upper']} up, {a['margin_lower']} down")
    if answer:
        body.append(f"\n## Agent diagnosis\n\n{answer}")
    path.write_text("\n".join(body) + "\n")
    return path


def check_once(state, rows, ask=None, out_dir=None):
    """One detector cycle on the stops so far. 'now' is the time of the latest stop,
    so live use and replay behave the same. Returns (new warnings, saved file or None)."""
    rows = rows[-WINDOW:]
    if len(rows) < MIN_CYCLES:
        return [], None
    a = analyze(rows)
    when = rows[-1]["timestamp"]
    now = datetime.fromisoformat(when).timestamp()
    if a["step_at"]:
        state["step_at"] = a["step_at"]          # remember it: near the window edge it fades
    step_in_window = state.get("step_at", "") >= rows[0]["timestamp"]
    last_raised = state.setdefault("last_raised", {})
    new = [(c, t) for c, t in find_warnings(a, step_in_window) if now - last_raised.get(c, -1e12) >= COOLDOWN_SECONDS]
    if not new:
        return [], None
    state["recent"] = [t for t in state.get("recent", []) if now - t < 3600]
    if len(state["recent"]) >= MAX_PER_HOUR:
        return new, None                      # seen, but over the hourly cap: not saved
    for code, _ in new:
        last_raised[code] = now
    state["recent"].append(now)
    answer = ask(build_question(a["station"], when, new, a["faults"])) if ask else None
    return new, save_warning(a["station"], when, new, a, answer, out_dir)


def replay(scenario, use_agent=False, seed=None, quiet=False):
    """Feed one simulated shift in, one stop at a time, as if it were live.
    Practice warnings go to a temporary folder, never to warnings/."""
    import transfer_sim
    from transfer_scenarios import SCENARIOS
    causes, default_seed = SCENARIOS[scenario]
    rows_all = transfer_sim.simulate(causes or (), seed=seed or default_seed)
    first_fault = next((r["timestamp"] for r in rows_all if not r["in_window"]), None)
    ask = None
    state, first_warning = {}, None
    with tempfile.TemporaryDirectory() as tmp:
        live_file = Path(tmp) / "transfer_cycles.csv"
        if use_agent:
            from transfer_agent import ask_agent
            ask = lambda q: ask_agent(q, verbose=False)
        original = transfer_stats.CYCLE_FILE
        transfer_stats.CYCLE_FILE = live_file          # the agent only sees stops so far
        try:
            for n in range(MIN_CYCLES, len(rows_all) + 1):
                rows = rows_all[:n]
                if use_agent:
                    transfer_sim.write_csv(rows, live_file)
                new, path = check_once(state, rows, ask, out_dir=Path(tmp) / "warnings")
                for code, text in new:
                    if not quiet:
                        print(f"{rows[-1]['timestamp'][11:16]}  {code}: {text}")
                    first_warning = first_warning or rows[-1]["timestamp"]
                if path and use_agent:
                    print(f"\n--- Agent diagnosis ---\n{path.read_text()}\n")
        finally:
            transfer_stats.CYCLE_FILE = original
    if quiet:
        return first_warning, first_fault
    print(f"\nScenario {scenario}: first warning {first_warning or 'none'}, "
          f"first fault {first_fault or 'none'}")
    if first_warning and first_fault:
        lead = (datetime.fromisoformat(first_fault) - datetime.fromisoformat(first_warning))
        minutes = round(lead.total_seconds() / 60)
        print(f"Warning came {minutes} minutes BEFORE the first fault." if minutes > 0
              else f"Warning came {-minutes} minutes AFTER the first fault.")
    return first_warning, first_fault


def main(argv):
    if "--replay" in argv:
        replay(argv[argv.index("--replay") + 1], use_agent="--agent" in argv)
        return
    ask = None
    if "--agent" in argv:
        from transfer_agent import ask_agent
        ask = lambda q: ask_agent(q, verbose=False)
    state = {}
    print(f"Watching {transfer_stats.CYCLE_FILE.name} every {POLL_SECONDS} s. Ctrl+C to stop.")
    try:
        while True:
            try:
                new, path = check_once(state, load_cycles(transfer_stats.CYCLE_FILE), ask)
                for code, text in new:
                    print(f"{datetime.now():%H:%M}  {code}: {text}")
                if path:
                    print(f"       saved {path.name}")
            except FileNotFoundError:
                print("  no transfer_cycles.csv yet; waiting")
            except Exception as err:                # keep watching even if one cycle fails
                print(f"  cycle error ({type(err).__name__}: {err}); retrying")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("\nWatcher stopped.")


if __name__ == "__main__":
    main(sys.argv[1:])
