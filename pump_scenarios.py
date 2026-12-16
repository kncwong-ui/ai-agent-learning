"""Fault-injection scenarios for the pump agent evals.

Each scenario replaces what the agent's tools SEE, without touching the PLC,
the OPC-UA server or the real historian:
- live values: pump_live._read_values is swapped for a fake
- alarm history: pump_history.HISTORIAN_DB points at a temporary database
Everything is restored when the 'with inject(...)' block ends.
"""
import os
import sqlite3
import tempfile
from contextlib import contextmanager

import pump_history
import pump_live

LIMITS = {
    "101": (1330.0, 1880.0),
    "102": (1350.0, 1550.0),
    "103": (1350.0, 1550.0),
}


def healthy(pump, flow_sp=9.0):
    """Live values of a pump running in Auto, on setpoint, no fault."""
    lo, hi = LIMITS[pump]
    speed = lo + (flow_sp - 7.0) / 5.0 * (hi - lo)
    return {
        "Running": True, "Auto mode": True, "Manual mode": False,
        "Speed (rpm)": speed, "Speed setpoint (rpm)": speed,
        "Speed low limit (rpm)": lo, "Speed high limit (rpm)": hi,
        "Flow (L/min)": flow_sp, "Flow setpoint (L/min)": flow_sp,
        "Flow low limit": 7.0, "Flow high limit": 12.0,
        "Pressure": 9.0, "Pressure low limit": 8.5, "Pressure high limit": 9.8,
        "Temperature": 45.0, "Temperature low limit": 30.0, "Temperature high limit": 75.0,
        "PID output (% of speed range, 0% = low limit)": (speed - lo) / (hi - lo) * 100,
        "Fault latched": False, "Run hours": 40, "Fault word": 0,
    }


def stopped(pump):
    v = healthy(pump, flow_sp=7.0)
    v.update({"Running": False, "Auto mode": False, "Speed (rpm)": 0.0,
              "Speed setpoint (rpm)": LIMITS[pump][0], "Flow (L/min)": 0.0,
              "Pressure": 0.0, "Temperature": 0.0,
              "PID output (% of speed range, 0% = low limit)": 0.0})
    return v


def _with(base, **changes):
    v = dict(base)
    v.update(changes)
    return v


# Each event: (timestamp, alarm_name, severity, state, speed, pressure, temp, flow, fault_word, duration_s)
SCENARIOS = {
    # Transmitter reads high: PID drives speed to minimum, flow stays above setpoint -> bit 14
    "pid_at_min": {
        "pump": "101",
        "live": _with(healthy("101", 7.0), **{
            "Speed (rpm)": 1330.0, "Speed setpoint (rpm)": 1330.0,
            "Flow (L/min)": 11.0, "Flow setpoint (L/min)": 7.0,
            "PID output (% of speed range, 0% = low limit)": 0.0,
            "Fault word": 16384}),
        "events": [("2026-11-23 10:00:15", "PID_AT_MIN", "LOCAL", "IN",
                    1330.0, 8.5, 40.0, 11.0, 16384, None)],
    },
    # Manual speed above the high limit: high speed + high pressure + high flow together
    "overspeed": {
        "pump": "101",
        "live": _with(healthy("101", 12.0), **{
            "Auto mode": False, "Manual mode": True,
            "Speed (rpm)": 1900.0, "Speed setpoint (rpm)": 1900.0,
            "Flow (L/min)": 12.2, "Pressure": 9.9,
            "PID output (% of speed range, 0% = low limit)": 100.0,
            "Fault word": 112}),
        "events": [
            ("2026-11-23 11:01:20", "HIGH_SPEED", "MAJOR", "IN", 1900.0, 9.9, 45.0, 12.2, 112, None),
            ("2026-11-23 11:01:20", "HIGH_PRESSURE", "MAJOR", "IN", 1900.0, 9.9, 45.0, 12.2, 112, None),
            ("2026-11-23 11:01:20", "HIGH_FLOW", "MAJOR", "IN", 1900.0, 9.9, 45.0, 12.2, 112, None),
        ],
    },
    # Running after a start, but Auto was never pressed: speed waits at minimum, flow 7
    "auto_not_pressed": {
        "pump": "102",
        "live": _with(healthy("102", 7.0), **{
            "Auto mode": False, "Manual mode": False}),
        "events": [],
    },
    # Pump stopped and healthy (used for the refused-command eval)
    "stopped": {
        "pump": "103",
        "live": stopped("103"),
        "events": [],
    },
    # OPC-UA server down: the live read fails
    "comms_down": {
        "pump": "102",
        "live": None,
        "events": [],
    },
    # Practice case: P101 running in Auto right after start-up, but no flow.
    # PID drives speed to the high limit, pressure stays low: suction side blocked
    # (for example a suction valve left closed after a PM).
    "p101_no_flow": {
        "pump": "101",
        "live": _with(healthy("101", 9.0), **{
            "Speed (rpm)": 1880.0, "Speed setpoint (rpm)": 1880.0,
            "Flow (L/min)": 0.0, "Flow setpoint (L/min)": 9.0,
            "Pressure": 2.1,
            "PID output (% of speed range, 0% = low limit)": 100.0,
            "Run hours": 41, "Fault word": 6}),
        "events": [
            ("2026-12-15 06:02:40", "LOW_PRESSURE", "LOCAL", "IN", 1640.0, 2.4, 41.0, 0.0, 2, None),
            ("2026-12-15 06:02:55", "LOW_FLOW", "LOCAL", "IN", 1880.0, 2.1, 41.0, 0.0, 6, None),
        ],
    },
    # Regression: the real Nov 16 LOW_FLOW alarms on P102 came from a PLC bug, not the process
    "p102_bug_low_flow": {
        "pump": "102",
        "live": healthy("102", 9.0),
        "events": [
            ("2026-11-16 00:36:28", "LOW_FLOW", "LOCAL", "IN", 1411.0, 8.91, 42.0, 0.0, 4, None),
            ("2026-11-16 00:38:24", "LOW_FLOW", "LOCAL", "OUT", 218.0, 0.0, 0.0, 0.0, 0, 117.0),
            ("2026-11-16 00:39:16", "LOW_FLOW", "LOCAL", "IN", 1550.0, 9.78, 43.0, 0.0, 4, None),
            ("2026-11-16 21:10:11", "LOW_FLOW", "LOCAL", "OUT", 1162.0, 7.34, 40.0, 0.0, 0, 73856.0),
        ],
    },
}


def _make_db(path, pump, events):
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE alarm_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, pump_id TEXT,
        alarm_name TEXT, severity TEXT, state TEXT, speed REAL, pressure REAL,
        temp REAL, flow REAL, fault_code INTEGER, duration_s REAL)""")
    for ev in sorted(events):
        conn.execute("""INSERT INTO alarm_events (timestamp, pump_id, alarm_name, severity,
            state, speed, pressure, temp, flow, fault_code, duration_s)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (ev[0], pump, *ev[1:]))
    conn.commit()
    conn.close()


@contextmanager
def inject(name):
    """Make the pump tools see scenario 'name' until the block ends."""
    sc = SCENARIOS[name]
    old_read, old_db = pump_live._read_values, pump_history.HISTORIAN_DB

    async def fake_read(pump):
        if sc["live"] is None:
            raise ConnectionRefusedError("injected: OPC-UA server not reachable")
        if pump != sc["pump"]:
            return healthy(pump)          # other pumps look normal
        return dict(sc["live"])

    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "scenario_historian.db")
        _make_db(db, sc["pump"], sc["events"])
        pump_live._read_values = fake_read
        pump_history.HISTORIAN_DB = db
        try:
            yield sc
        finally:
            pump_live._read_values = old_read
            pump_history.HISTORIAN_DB = old_db
