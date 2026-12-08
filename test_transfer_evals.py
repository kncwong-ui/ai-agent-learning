"""Tests for the transfer eval setup (no API calls)."""
import transfer_stats
from transfer_scenarios import inject, SCENARIOS
from transfer_stats import describe_stops
from run_transfer_evals import load_transfer_evals, diagnosis_line, check_transfer


def test_every_eval_uses_a_known_scenario():
    evals = load_transfer_evals()
    assert len(evals) == 14
    for ev in evals:
        assert ev["scenario"] in SCENARIOS, ev["title"]
        assert ev["must"] or ev["diag_must"], ev["title"]


def test_inject_restores_the_real_file():
    original = transfer_stats.CYCLE_FILE
    with inject("ramp_longer"):
        assert transfer_stats.CYCLE_FILE != original
    assert transfer_stats.CYCLE_FILE == original


def test_scenarios_are_repeatable():
    with inject("dh_busy"):
        first = describe_stops()
    with inject("dh_busy"):
        assert describe_stops() == first


def test_ramp_and_speed_scenarios_differ_only_in_speed():
    with inject("ramp_longer"):
        ramp = describe_stops()
    with inject("slow_speed_high"):
        speed = describe_stops()
    assert "average 100.0 counts/s" in ramp
    assert "average 159.9 counts/s" in speed


def test_no_data_scenario():
    with inject("no_data"):
        assert "No transfer cycle data found" in describe_stops()


def test_diagnosis_line_is_cut_at_next_heading():
    answer = ("**Diagnosis:** Stop ramp too long (RAMP_LONGER).\n"
              "**Evidence:** speed 100, so not SLOW_SPEED_HIGH.\n")
    assert diagnosis_line(answer) == "Stop ramp too long (RAMP_LONGER)."


def test_cause_ruled_out_in_evidence_does_not_fail():
    ev = {"must": [], "must_not": [], "diag_must": ["RAMP_LONGER"],
          "diag_must_not": ["SLOW_SPEED_HIGH"]}
    answer = ("**Diagnosis:** RAMP_LONGER.\n**Evidence:** not SLOW_SPEED_HIGH, speed is 100.")
    assert all(passed for _, passed in check_transfer(answer, ev))


def test_wrong_diagnosis_fails():
    ev = {"must": [], "must_not": [], "diag_must": ["RAMP_LONGER"],
          "diag_must_not": ["SLOW_SPEED_HIGH"]}
    answer = "**Diagnosis:** SLOW_SPEED_HIGH.\n**Evidence:** center +10."
    assert not all(passed for _, passed in check_transfer(answer, ev))


def test_missing_diagnosis_line_fails():
    ev = {"must": [], "must_not": [], "diag_must": ["brake"], "diag_must_not": []}
    assert not all(passed for _, passed in check_transfer("The brake is weak.", ev))
