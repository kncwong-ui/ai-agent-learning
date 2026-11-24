"""The fault injection itself must be correct before we trust the evals.
These tests use no API calls, no PLC and no real historian."""
import pump_history
import pump_live
from pump_live import READ_NODES, read_pump_status
from pump_history import recent_alarm_events
from pump_scenarios import SCENARIOS, inject


def test_every_scenario_has_all_live_labels():
    for name, sc in SCENARIOS.items():
        if sc["live"] is not None:
            assert set(sc["live"]) == set(READ_NODES), name


def test_injected_live_values_reach_the_tool():
    with inject("pid_at_min"):
        text = read_pump_status("PUMP-101")
    assert "Fault word: 16384" in text
    assert "PID_AT_MIN" in text


def test_injected_history_reaches_the_tool():
    with inject("overspeed"):
        text = recent_alarm_events("101")
    assert "HIGH_SPEED" in text and "HIGH_FLOW" in text


def test_comms_down_is_not_guessed():
    with inject("comms_down"):
        text = read_pump_status("102")
    assert "Do not guess" in text


def test_everything_is_restored_afterwards():
    old_read, old_db = pump_live._read_values, pump_history.HISTORIAN_DB
    with inject("stopped"):
        assert pump_history.HISTORIAN_DB != old_db
    assert pump_live._read_values is old_read
    assert pump_history.HISTORIAN_DB == old_db
