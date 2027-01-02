import csv

import pump_frequencies as pf


def test_table_rows_are_complete():
    rows = pf.load_frequencies()
    assert len({r["key"] for r in rows}) == len(rows)
    for r in rows:
        for col in ("name", "band", "likely_causes", "confirm_clue", "checks", "status"):
            assert r[col].strip(), f"{r['key']} missing {col}"
        assert r["band"] in ("fast", "slow")
        assert "not yet verified" in r["status"]      # reference until reviewed on this pump


def test_hands_on_checks_keep_loto():
    for r in pf.load_frequencies():
        if any(w in r["checks"] for w in ("inspect the impeller", "check alignment", "bearing fits")):
            assert "LOTO" in r["checks"], r["key"]


def test_2x_running_speed_is_misalignment():
    keys, mult = pf.match_fast(51.7, 1550)
    assert keys == ["TWO_X"] and abs(mult - 2.0) < 0.01


def test_vane_pass_needs_the_vane_count():
    assert pf.match_fast(155, 1550, vanes=6)[0] == ["VANE_PASS"]
    assert "VANE_PASS" not in pf.match_fast(155, 1550)[0]


def test_120_hz_is_electrical():
    assert "ELECTRICAL" in pf.match_fast(120, 1550)[0]


def test_non_integer_peak_is_bearing():
    assert pf.match_fast(1550 / 60 * 4.3, 1550)[0] == ["BEARING"]


def test_slow_120_s_swing_lists_several_loop_causes():
    keys = pf.match_slow(120)
    assert {"LOOP_HUNTING", "VALVE_STICTION", "LOOP_INTERACTION", "EXTERNAL_CYCLE", "MEASUREMENT_SWING"} == set(keys)


def test_fast_peak_without_rpm_refuses_to_guess():
    assert "Do not guess" in pf.lookup_frequency(frequency_hz=50)


def test_too_fast_for_the_logger_warns_about_alias():
    assert "alias" in pf.lookup_frequency(period_s=7)


def test_flat_spectrum_is_normal():
    assert "RANDOM" in pf.lookup_frequency(flat=True)


def test_manual_test_says_watch_the_flow_not_the_speed():
    # In Manual the output is frozen, so the speed swing always stops: only the flow tells
    for key in ("LOOP_HUNTING", "VALVE_STICTION", "EXTERNAL_CYCLE", "MEASUREMENT_SWING"):
        row = next(r for r in pf.load_frequencies() if r["key"] == key)
        assert "watch the FLOW" in row["confirm_clue"], key


def test_measurement_vs_external_rule_is_the_right_way_round():
    rows = {r["key"]: r for r in pf.load_frequencies()}
    m, e = rows["MEASUREMENT_SWING"]["confirm_clue"], rows["EXTERNAL_CYCLE"]["confirm_clue"]
    assert "IN AUTO" in m and "REAL flow SWINGS" in m.split("IN MANUAL")[0]
    assert "IN AUTO" in e and "REAL flow stays STEADY" in e.split("IN MANUAL")[0]
    assert "REAL flow stays STEADY" in m.split("IN MANUAL")[1]
