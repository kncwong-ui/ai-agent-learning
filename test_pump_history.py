import sqlite3
from contextlib import closing
import pytest
import pump_history

INSERT = """INSERT INTO alarm_events (timestamp, pump_id, alarm_name, severity, state,
            speed, pressure, temp, flow, fault_code, duration_s)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "historian.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("""CREATE TABLE alarm_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, pump_id TEXT,
            alarm_name TEXT, severity TEXT, state TEXT, speed REAL, pressure REAL,
            temp REAL, flow REAL, fault_code INTEGER, duration_s REAL)""")
        conn.execute(INSERT, ("2026-11-03 11:01:58", "101", "HIGH_SPEED", "MAJOR", "IN",
                              1891, 9.83, 56.7, 12.1, 112, None))
        conn.commit()
    monkeypatch.setattr(pump_history, "HISTORIAN_DB", str(path))
    return path


def test_reads_recent_events(temp_db):
    text = pump_history.recent_alarm_events("PUMP-101")
    assert "HIGH_SPEED" in text and "fault word 112" in text


def test_connection_refuses_writes(temp_db):
    with closing(pump_history._connect_read_only()) as conn:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM alarm_events")


def test_database_is_unchanged_after_reading(temp_db):
    before = temp_db.read_bytes()
    pump_history.recent_alarm_events("101")
    assert temp_db.read_bytes() == before


def test_unknown_pump_is_refused(temp_db):
    assert "Unknown pump" in pump_history.recent_alarm_events("999")


def test_missing_database_is_not_guessed(tmp_path, monkeypatch):
    monkeypatch.setattr(pump_history, "HISTORIAN_DB", str(tmp_path / "missing.db"))
    assert "Do not guess" in pump_history.recent_alarm_events("101")