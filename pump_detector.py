"""Step 7: alarm detector.

Watches the alarm historian (read-only) for NEW alarm IN events. When one
appears, it asks the pump agent for a diagnosis once and saves the answer to
the diagnoses/ folder, so it is ready before anyone asks.

Safety and cost rules:
- Reads the historian read-only; the agent stays read-only.
- Old alarms are never diagnosed: on the very first run it starts from now.
- Alarms of one pump with the same timestamp are ONE trigger (e.g. overspeed).
- Cooldown per pump, and a cap on diagnoses per hour (API cost).
Run:  python pump_detector.py        (Ctrl+C to stop)
"""
import json
import re
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pump_history

HERE = Path(__file__).parent
STATE_FILE = HERE / "detector_state.json"
OUT_DIR = HERE / "diagnoses"
POLL_SECONDS = 10
COOLDOWN_SECONDS = 300          # one diagnosis per pump per 5 minutes
MAX_PER_HOUR = 6                # API cost cap


def max_event_id():
    with closing(pump_history._connect_read_only()) as conn:
        row = conn.execute("SELECT MAX(id) FROM alarm_events").fetchone()
    return row[0] or 0


def new_in_events(after_id):
    """Alarm IN events with id > after_id, oldest first."""
    with closing(pump_history._connect_read_only()) as conn:
        rows = conn.execute(
            """SELECT id, timestamp, pump_id, alarm_name, severity, fault_code
               FROM alarm_events WHERE id > ? AND state = 'IN' ORDER BY id""",
            (after_id,),
        ).fetchall()
    keys = ("id", "timestamp", "pump", "alarm", "severity", "fault_word")
    return [dict(zip(keys, r)) for r in rows]


def group_triggers(events):
    """One trigger per (pump, timestamp): alarms that came in together."""
    groups = {}
    for ev in events:
        groups.setdefault((ev["pump"], ev["timestamp"]), []).append(ev)
    return [{"pump": p, "timestamp": ts, "events": evs} for (p, ts), evs in groups.items()]


def build_question(trigger):
    alarms = ", ".join(f"{e['alarm']} ({e['severity']})" for e in trigger["events"])
    words = sorted({e["fault_word"] for e in trigger["events"]})
    return (f"New alarm on PUMP-{trigger['pump']} at {trigger['timestamp']}: {alarms}, "
            f"fault word {', '.join(map(str, words))}. Diagnose it. "
            "This is an automatic report: nobody is waiting to answer questions, so give "
            "your best diagnosis from the tools and list what a technician should check.")


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def save_diagnosis(trigger, question, answer):
    OUT_DIR.mkdir(exist_ok=True)
    names = "_".join(sorted({e["alarm"] for e in trigger["events"]}))
    stamp = trigger["timestamp"].replace(" ", "_").replace(":", "")
    path = OUT_DIR / f"{stamp}_PUMP-{trigger['pump']}_{names}.md"
    path.write_text(f"# PUMP-{trigger['pump']}: {names}\n\n"
                    f"**Alarm time:** {trigger['timestamp']}\n\n"
                    f"**Diagnosed:** {datetime.now():%Y-%m-%d %H:%M:%S} (automatic, read-only)\n\n"
                    f"**Question:** {question}\n\n{answer}\n")
    return path


def summary_line(text, limit=180):
    """The diagnosis in one line, for the Terminal: the text after **Diagnosis:**,
    else the first line of the answer. Cut at the first sentence, at most 'limit' characters."""
    m = re.search(r"\*\*Diagnosis:?\*\*:?\s*(.+)", text)
    line = m.group(1) if m else next((l for l in text.splitlines() if l.strip()), "")
    line = line.strip().split(". ")[0].rstrip(".") + "."
    return line if len(line) <= limit else line[:limit - 3].rstrip() + "..."


def summary_from_file(path):
    """Summary of a saved diagnosis: only the agent's answer, not the header or question."""
    text = path.read_text()
    answer = text.split("**Question:**", 1)[-1]
    answer = answer.split("\n", 1)[-1] if "**Question:**" in text else answer
    return summary_line(answer)


def check_once(state, ask, now=None):
    """One detector cycle. 'ask' is the agent function, so tests can pass a fake.
    Returns the list of saved diagnosis files."""
    now = time.time() if now is None else now
    events = new_in_events(state["last_id"])
    if not events:
        return []
    state["last_id"] = events[-1]["id"]          # never look at these events again
    state["recent"] = [t for t in state.get("recent", []) if now - t < 3600]
    saved = []
    for trig in group_triggers(events):
        last = state.setdefault("last_by_pump", {}).get(trig["pump"], 0)
        if now - last < COOLDOWN_SECONDS:
            print(f"  skip PUMP-{trig['pump']} {trig['timestamp']}: cooldown")
            continue
        if len(state["recent"]) >= MAX_PER_HOUR:
            print(f"  skip PUMP-{trig['pump']} {trig['timestamp']}: hourly cap reached")
            continue
        question = build_question(trig)
        answer = ask(question)
        saved.append(save_diagnosis(trig, question, answer))
        state["last_by_pump"][trig["pump"]] = now
        state["recent"].append(now)
    return saved


def main():
    from pump_agent import ask_agent
    state = load_state()
    if state is None:
        state = {"last_id": max_event_id()}     # first run: ignore old history
        print(f"First run: starting after event {state['last_id']} (old alarms are not diagnosed).")
    save_state(state)
    print(f"Detector running: checking every {POLL_SECONDS} s. Ctrl+C to stop.")
    try:
        while True:
            try:
                for path in check_once(state, lambda q: ask_agent(q, verbose=False)):
                    print(f"  diagnosis saved: {path.name}")
                    print(f"  -> {summary_from_file(path)}")
                save_state(state)
            except Exception as err:             # keep watching even if one cycle fails
                print(f"  cycle error ({type(err).__name__}: {err}); retrying")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        save_state(state)
        print("\nDetector stopped.")


if __name__ == "__main__":
    main()
