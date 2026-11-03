import os
import sqlite3
from contextlib import closing
from pump_live import normalize_pump, PUMPS

# The LIVE historian written by the OPC-UA server.
# Can be changed with the PUMP_HISTORIAN_DB environment variable.
HISTORIAN_DB = os.environ.get(
    "PUMP_HISTORIAN_DB",
    os.path.expanduser("~/automation_scripts/servers/pump_historian.db"),
)
MAX_EVENTS = 50


def _connect_read_only():
    """Open the historian so that SQLite itself refuses any write."""
    return sqlite3.connect(f"file:{HISTORIAN_DB}?mode=ro", uri=True)


def _fmt(value):
    return "n/a" if value is None else round(value, 2)


def recent_alarm_events(pump, limit=20):
    """Return the most recent alarm events for one pump, newest first."""
    pump = normalize_pump(pump)
    if pump not in PUMPS:
        return f"Unknown pump '{pump}'. Known pumps: PUMP-101, PUMP-102, PUMP-103."
    limit = max(1, min(int(limit), MAX_EVENTS))

    if not os.path.exists(HISTORIAN_DB):
        return "The alarm historian database was not found. Do not guess past events."

    try:
        with closing(_connect_read_only()) as conn:
            rows = conn.execute(
                """SELECT timestamp, alarm_name, severity, state, speed, pressure,
                          temp, flow, fault_code, duration_s
                   FROM alarm_events WHERE pump_id = ?
                   ORDER BY id DESC LIMIT ?""",
                (pump, limit),
            ).fetchall()
    except sqlite3.Error as err:
        return f"Could not read the alarm historian ({type(err).__name__}). Do not guess past events."

    if not rows:
        return f"No alarm events recorded for PUMP-{pump}."

    lines = [f"Last {len(rows)} alarm events for PUMP-{pump}, newest first "
             f"(IN = alarm started, OUT = alarm cleared):"]
    for ts, name, sev, state, speed, pres, temp, flow, code, dur in rows:
        line = (f"- {ts}  {state}  {name} ({sev})  speed {_fmt(speed)}, "
                f"pressure {_fmt(pres)}, flow {_fmt(flow)}, temp {_fmt(temp)}, "
                f"fault word {code}")
        if state == "OUT" and dur is not None:
            line += f", lasted {dur:.0f} s"
        lines.append(line)
    return "\n".join(lines)


if __name__ == "__main__":
    print(recent_alarm_events("101", 12))