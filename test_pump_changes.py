import csv
from datetime import date
from pump_changes import CHANGE_FILE, load_changes, read_change_log

FIELDS = ["date", "pump", "area", "change", "reason"]
PUMPS = {"PUMP-101", "PUMP-102", "PUMP-103", "ALL"}
AREAS = {"PLC", "HMI", "Pump Monitor", "Agent"}


def test_header_is_correct():
    with open(CHANGE_FILE, newline="") as f:
        assert next(csv.reader(f)) == FIELDS


def test_every_row_is_complete_and_valid():
    for row in load_changes():
        for field in FIELDS:
            assert row[field] and row[field].strip(), f"{row}: empty {field}"
        date.fromisoformat(row["date"])          # fails on a bad date
        assert row["pump"] in PUMPS, row
        assert row["area"] in AREAS, row


def test_all_pump_changes_show_for_every_pump():
    for pump in ("101", "102", "103"):
        assert "Bumpless Auto" in read_change_log(pump)


def test_other_pumps_changes_are_not_mixed_in():
    assert "P102_Running_CTL" not in read_change_log("PUMP-103")


def test_since_filter():
    text = read_change_log("PUMP-102", since="2026-11-17")
    assert "\n- 2026-11-16" not in text      # no entries dated before the filter
    assert "P102_Running_CTL" in text


def test_no_changes_is_not_guessed():
    assert "Do not assume" in read_change_log("PUMP-102", since="2099-01-01")
