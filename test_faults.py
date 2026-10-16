from faults import lookup_fault, normalize_code, load_faults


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