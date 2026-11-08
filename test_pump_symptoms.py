import csv
from pathlib import Path

SYMPTOM_FILE = Path(__file__).parent / "pump_symptoms.csv"
FIELDS = ["key", "name", "symptom", "likely_causes", "checks"]
HANDS_ON = ["megger", "open the", "remove", "replace", "disconnect", "terminal", "wiring"]


def load_rows():
    with open(SYMPTOM_FILE, newline="") as f:
        return list(csv.DictReader(f))


def test_header_is_correct():
    with open(SYMPTOM_FILE, newline="") as f:
        header = next(csv.reader(f))
    assert header == FIELDS


def test_every_row_is_complete():
    for row in load_rows():
        for field in FIELDS:
            assert row[field] and row[field].strip(), f"{row['key']}: empty {field}"


def test_keys_are_unique():
    keys = [row["key"] for row in load_rows()]
    assert len(keys) == len(set(keys))


def test_one_check_per_cause():
    for row in load_rows():
        causes = row["likely_causes"].split(";")
        checks = row["checks"].split(";")
        assert len(causes) == len(checks), f"{row['key']}: {len(causes)} causes but {len(checks)} checks"


def test_hands_on_checks_require_loto():
    for row in load_rows():
        text = row["checks"].lower()
        if any(word in text for word in HANDS_ON):
            assert "loto" in text, f"{row['key']}: hands-on check without LOTO"