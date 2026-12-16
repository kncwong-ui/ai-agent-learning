import asyncio
import pump_live
from pump_scenarios import SCENARIOS, inject
from transfer_log import log_path
from datetime import datetime


def test_no_flow_scenario_shows_no_flow_on_101():
    with inject("p101_no_flow"):
        values = asyncio.run(pump_live._read_values("101"))
    assert values["Flow (L/min)"] == 0.0 and values["Running"] and values["Fault word"] == 6


def test_other_pumps_look_normal():
    with inject("p101_no_flow"):
        assert asyncio.run(pump_live._read_values("102"))["Fault word"] == 0


def test_practice_logs_are_marked(tmp_path):
    p = log_path("PRACTICE-" + "PUMP-101", now=datetime(2026, 12, 15), log_dir=tmp_path)
    assert p.name == "2026-12-15_PRACTICE-PUMP-101.md"


def test_practice_mode_is_read_only():
    from pathlib import Path
    code = (Path(__file__).parent / "practice_case.py").read_text()
    for call in ("write_value", "set_value", "write_attribute", "call_method"):
        assert call not in code


def test_transfer_practice_feeds_the_scenario():
    import transfer_stats
    from transfer_scenarios import inject as t_inject
    with t_inject("weak_brake"):
        text = transfer_stats.describe_stops()
    assert "Creep after zero speed" in text and "0 stops" not in text.split("Creep after zero speed")[1][:60]


def test_both_practice_modes_are_read_only():
    from pathlib import Path
    for f in ("practice_case.py", "practice_transfer.py"):
        code = (Path(__file__).parent / f).read_text()
        assert "write_value" not in code and "set_value" not in code and ".write(" not in code
