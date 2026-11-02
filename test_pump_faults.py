from pump_faults import load_pump_faults, active_bits, describe_fault_word

HANDS_ON_WORDS = ["bearing", "binding", "short circuit", "winding", "mechanical load"]


def test_every_row_is_complete():
    for bit, row in load_pump_faults().items():
        assert None not in row, f"bit {bit} has an extra comma"
        assert all(v and v.strip() for v in row.values()), f"bit {bit} has an empty column"


def test_bits_are_0_to_13_with_no_gaps():
    assert sorted(load_pump_faults()) == list(range(14))


def test_hands_on_checks_start_with_loto():
    for bit, row in load_pump_faults().items():
        checks = row["checks"].lower()
        if any(word in checks for word in HANDS_ON_WORDS):
            assert "LOTO" in row["checks"], f"bit {bit} ({row['key']}) has a hands-on check without LOTO"


def test_fault_word_decoding():
    assert active_bits(0) == []
    assert active_bits(4) == [2]
    assert active_bits(36) == [2, 5]


def test_two_faults_are_both_described():
    text = describe_fault_word(36)
    assert "LOW_FLOW" in text and "HIGH_PRESSURE" in text


def test_unknown_bit_is_not_guessed():
    assert "Do not guess" in describe_fault_word(32768)