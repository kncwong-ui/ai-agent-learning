import csv
import faults
from faults import lookup_fault, normalize_code, load_faults
from review import problems_with

def test_code_formats_are_understood():
    assert normalize_code("F005") == "F005"
    assert normalize_code("f5") == "F005"
    assert normalize_code("5") == "F005"
    assert normalize_code(" F12 ") == "F012"


def test_known_fault_is_found():
    result = lookup_fault("F005")
    assert "OverVoltage" in result
    assert "Trip hints:" in result


def test_unknown_fault_is_not_guessed():
    result = lookup_fault("F099")
    assert "not in the fault table" in result
    assert "Do not guess" in result


def test_every_csv_row_is_complete():
    for code, row in load_faults().items():
        assert None not in row, f"{code} has an extra comma"
        assert all(row.values()), f"{code} has an empty or missing column"


def test_safety_steps_are_kept():
    for code in ["F012", "F013"]:
        assert "LOTO" in lookup_fault(code), f"{code} lost its LOTO step"

def test_megger_always_has_loto():
    for code, row in load_faults().items():
        if "megger" in row["checks"].lower():
            assert "LOTO" in row["checks"], f"{code} mentions megger without LOTO"   
            import csv

def test_every_fault_can_be_looked_up():
    for code, row in load_faults().items():
        assert row["name"] in lookup_fault(code), f"{code} lookup failed"


def test_no_duplicate_codes():
    with open("motor_faults.csv", newline="") as f:
        codes = [row["code"] for row in csv.DictReader(f)]
    duplicates = {c for c in codes if codes.count(c) > 1}
    assert not duplicates, f"Duplicate codes: {duplicates}"

# ---- Review queue: suggest_fault ----

def use_temp_queue(tmp_path, monkeypatch):
    """Point the queue at a throwaway file, so tests never touch the real one."""
    queue = tmp_path / "pending.csv"
    monkeypatch.setattr(faults, "PENDING_FILE", str(queue))
    return queue


def test_suggestion_goes_to_queue_not_verified_table(tmp_path, monkeypatch):
    queue = use_temp_queue(tmp_path, monkeypatch)
    with open(faults.FAULT_FILE) as f:
        before = f.read()

    result = faults.suggest_fault("F099", "Test Fault", "A cause", "A check", "Any time: test")

    assert "review queue" in result
    assert "F099" in queue.read_text()
    with open(faults.FAULT_FILE) as f:
        assert f.read() == before, "suggest_fault changed the verified table!"


def test_suggestion_refused_for_verified_code(tmp_path, monkeypatch):
    queue = use_temp_queue(tmp_path, monkeypatch)
    result = faults.suggest_fault("F005", "x", "x", "x", "x")
    assert "already in the verified table" in result
    assert not queue.exists()


def test_suggestion_rejected_if_field_empty(tmp_path, monkeypatch):
    use_temp_queue(tmp_path, monkeypatch)
    result = faults.suggest_fault("F099", "Test Fault", "", "A check", "Any time: test")
    assert "rejected" in result


def test_commas_become_semicolons(tmp_path, monkeypatch):
    queue = use_temp_queue(tmp_path, monkeypatch)
    faults.suggest_fault("F099", "Test Fault", "Cause one, cause two", "A check", "Any time: test")
    with open(queue, newline="") as f:
        row = next(csv.DictReader(f))
    assert row["likely_causes"] == "Cause one; cause two"


# ---- Review rules ----

def test_review_blocks_megger_without_loto():
    row = {"code": "F099", "name": "Test", "likely_causes": "A cause",
           "checks": "Megger the motor", "trip_hints": "Any time: test"}
    assert "megger step without LOTO" in problems_with(row)


def test_review_allows_a_good_row():
    row = {"code": "F099", "name": "Test", "likely_causes": "A cause",
           "checks": "LOTO and disconnect drive then megger the motor",
           "trip_hints": "Any time: test"}
    assert problems_with(row) == []    