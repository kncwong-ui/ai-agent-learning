from pathlib import Path
from transfer_causes import CAUSE_FILE, FIELDS, load_causes, list_transfer_causes
from transfer_sim import CAUSES
from transfer_agent import tools
import csv

HERE = Path(__file__).parent
SIM_TO_TABLE = {"slow_speed_high": "SLOW_SPEED_HIGH", "ramp_longer": "RAMP_LONGER",
                "thermal_slip": "THERMAL_SLIP", "heavy_body": "HEAVY_BODY", "dh_busy": "DH_BUSY",
                "comms_delay": "COMMS_DELAY", "weak_brake": "WEAK_BRAKE",
                "encoder_slip": "ENCODER_SLIP"}
HANDS_ON = ["brake output", "relay", "air gap", "lining", "coupling", "mounting"]


def test_header_is_correct():
    with open(CAUSE_FILE, newline="") as f:
        assert next(csv.reader(f)) == FIELDS


def test_every_row_is_complete():
    for r in load_causes():
        for field in FIELDS:
            assert r[field] and r[field].strip(), f"{r['key']}: empty {field}"


def test_every_simulated_cause_has_a_row():
    keys = {r["key"] for r in load_causes()}
    assert set(SIM_TO_TABLE) == set(CAUSES)
    assert set(SIM_TO_TABLE.values()) <= keys


def test_hands_on_checks_require_loto():
    for r in load_causes():
        text = r["checks"].lower()
        if any(w in text for w in HANDS_ON):
            assert "LOTO" in r["checks"], f"{r['key']}: hands-on check without LOTO"


def test_widening_the_window_is_never_the_fix():
    for r in load_causes():
        assert "widen the window" not in r["fix"].lower().replace("do not widen the window", "")


def test_agent_has_only_approved_read_only_tools():
    names = {t["name"] for t in tools}
    assert names == {"read_stop_statistics", "list_transfer_causes", "list_transfer_symptoms",
                     "lookup_drive_fault"}
    code = ((HERE / "transfer_agent.py").read_text() + (HERE / "transfer_stats.py").read_text()
            + (HERE / "transfer_symptoms.py").read_text())
    for call in ("write_value", "set_value", "comm.Write", ".write("):
        assert call not in code


def test_table_text_lists_every_cause():
    text = list_transfer_causes()
    for key in SIM_TO_TABLE.values():
        assert key in text
