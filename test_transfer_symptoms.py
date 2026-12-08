import csv
from transfer_symptoms import SYMPTOM_FILE, FIELDS, load_symptoms, list_transfer_symptoms

HANDS_ON = ["relay contacts", "rectifier", "terminals", "air gap", "lining", "connector",
            "coupling", "bearings", "oil level", "rollers"]


def test_header_is_correct():
    with open(SYMPTOM_FILE, newline="") as f:
        assert next(csv.reader(f)) == FIELDS


def test_every_row_is_complete():
    for r in load_symptoms():
        for field in FIELDS:
            assert r[field].strip(), f"{r['key']}: empty {field}"


def test_kevins_three_symptoms_are_there():
    keys = {r["key"] for r in load_symptoms()}
    assert {"NOISE_FAST_TRAVEL", "ROLLBACK_AFTER_STOP", "HESITATION_AFTER_PM"} <= keys


def test_hands_on_checks_require_loto():
    for r in load_symptoms():
        if any(w in r["checks"].lower() for w in HANDS_ON):
            assert "LOTO" in r["checks"], r["key"]


def test_read_only_checks_come_first():
    for r in load_symptoms():
        checks = r["checks"]
        assert checks.find("Read only") < checks.find("LOTO"), r["key"]


def test_no_forcing_outputs():
    for r in load_symptoms():
        text = r["checks"].lower()
        assert "force the" not in text and "toggle" not in text, r["key"]


def test_review_status_is_shown_to_the_agent():
    text = list_transfer_symptoms()
    for r in load_symptoms():
        assert r["status"] in text, r["key"]
