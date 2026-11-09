import csv
from pump_info import INFO_FILE, load_info, read_pump_info

FIELDS = ["pump", "topic", "fact"]


def test_header_is_correct():
    with open(INFO_FILE, newline="") as f:
        assert next(csv.reader(f)) == FIELDS


def test_every_row_is_complete():
    for row in load_info():
        for field in FIELDS:
            assert row[field] and row[field].strip(), f"{row}: empty {field}"


def test_topics_unique_per_pump():
    pairs = [(r["pump"], r["topic"]) for r in load_info()]
    assert len(pairs) == len(set(pairs))


def test_pump_101_has_ramp_facts():
    text = read_pump_info("PUMP-101")
    assert "18.8 rpm" in text
    assert "7.1 s" in text


def test_pump_without_facts_is_not_guessed():
    text = read_pump_info("PUMP-103")
    assert "Do not guess" in text
