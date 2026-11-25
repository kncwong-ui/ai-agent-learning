"""Detector tests: temporary historian, fake agent, no API calls."""
import sqlite3
import pytest
import pump_history
import pump_detector as det


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "hist.db"
    conn = sqlite3.connect(path)
    conn.execute("""CREATE TABLE alarm_events (id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT, pump_id TEXT, alarm_name TEXT, severity TEXT, state TEXT,
        speed REAL, pressure REAL, temp REAL, flow REAL, fault_code INTEGER, duration_s REAL)""")
    conn.commit(); conn.close()
    monkeypatch.setattr(pump_history, "HISTORIAN_DB", str(path))
    monkeypatch.setattr(det, "OUT_DIR", tmp_path / "diagnoses")

    def add(ts, pump, alarm, state="IN", sev="MAJOR", word=0):
        c = sqlite3.connect(path)
        c.execute("""INSERT INTO alarm_events (timestamp, pump_id, alarm_name, severity, state,
                     fault_code) VALUES (?, ?, ?, ?, ?, ?)""", (ts, pump, alarm, sev, state, word))
        c.commit(); c.close()
    return add


def fake_ask(calls):
    def ask(question):
        calls.append(question)
        return "**Diagnosis:** test answer"
    return ask


def test_first_run_ignores_old_alarms(db):
    db("2026-11-01 10:00:00", "101", "LOW_FLOW")
    state = {"last_id": det.max_event_id()}
    calls = []
    assert det.check_once(state, fake_ask(calls)) == []
    assert calls == []


def test_new_alarm_is_diagnosed_once(db):
    state = {"last_id": det.max_event_id()}
    db("2026-11-25 14:00:00", "102", "LOW_FLOW", word=4)
    calls = []
    saved = det.check_once(state, fake_ask(calls), now=1000)
    assert len(saved) == 1 and len(calls) == 1
    assert "PUMP-102" in calls[0] and "LOW_FLOW" in calls[0]
    assert "test answer" in saved[0].read_text()
    assert det.check_once(state, fake_ask(calls), now=2000) == []   # not repeated


def test_alarms_together_are_one_trigger(db):
    state = {"last_id": 0}
    for a in ("HIGH_SPEED", "HIGH_PRESSURE", "HIGH_FLOW"):
        db("2026-11-25 11:01:20", "101", a, word=112)
    calls = []
    det.check_once(state, fake_ask(calls), now=1000)
    assert len(calls) == 1
    assert "HIGH_SPEED" in calls[0] and "HIGH_FLOW" in calls[0]


def test_out_events_do_not_trigger(db):
    state = {"last_id": 0}
    db("2026-11-25 12:00:00", "103", "LOW_TEMP", state="OUT")
    calls = []
    assert det.check_once(state, fake_ask(calls), now=1000) == []


def test_cooldown_per_pump(db):
    state = {"last_id": 0}
    db("2026-11-25 12:00:00", "101", "LOW_FLOW")
    db("2026-11-25 12:01:00", "101", "LOW_PRESSURE")
    db("2026-11-25 12:01:00", "102", "LOW_FLOW")
    calls = []
    det.check_once(state, fake_ask(calls), now=1000)
    assert len(calls) == 2                       # P101 once (cooldown), P102 once


def test_hourly_cap(db, monkeypatch):
    monkeypatch.setattr(det, "MAX_PER_HOUR", 2)
    monkeypatch.setattr(det, "COOLDOWN_SECONDS", 0)
    state = {"last_id": 0}
    for i in range(4):
        db(f"2026-11-25 12:0{i}:00", "101", "LOW_FLOW")
    calls = []
    det.check_once(state, fake_ask(calls), now=1000)
    assert len(calls) == 2


def test_detector_never_writes_the_historian(db):
    db("2026-11-25 12:00:00", "101", "LOW_FLOW")
    before = det.max_event_id()
    det.check_once({"last_id": 0}, fake_ask([]), now=1000)
    assert det.max_event_id() == before
