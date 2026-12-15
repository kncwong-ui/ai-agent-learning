from datetime import datetime
from transfer_log import log_path, save_entry

NOW = datetime(2026, 12, 8, 6, 45)


def test_one_file_per_day_and_station(tmp_path):
    p = log_path(" st04 ", now=NOW, log_dir=tmp_path)
    assert p.name == "2026-12-08_ST04.md"


def test_entries_are_appended_with_time(tmp_path):
    p = log_path("ST04", now=NOW, log_dir=tmp_path)
    save_entry(p, "Question", "Why does ST04 fault?", now=NOW)
    save_entry(p, "Agent answer", "**Diagnosis:** WEAK_BRAKE", now=NOW)
    save_entry(p, "OUTCOME (real fix)", "Brake rectifier failed, replaced", now=NOW)
    text = p.read_text()
    assert text.startswith("# Troubleshooting log: 2026-12-08_ST04")
    assert text.count("# Troubleshooting log") == 1
    assert "## 06:45 Question" in text and "## 06:45 OUTCOME (real fix)" in text
    assert text.index("Question") < text.index("Agent answer") < text.index("OUTCOME")


def test_blank_station_is_named_unknown(tmp_path):
    assert log_path("", now=NOW, log_dir=tmp_path).name == "2026-12-08_UNKNOWN.md"


def test_pump_log_uses_the_pump_name(tmp_path):
    assert log_path("pump-101", now=NOW, log_dir=tmp_path).name == "2026-12-08_PUMP-101.md"


def test_both_agents_use_the_same_log():
    from pathlib import Path
    here = Path(__file__).parent
    for agent in ("pump_agent.py", "transfer_agent.py"):
        assert "from transfer_log import log_path, save_entry" in (here / agent).read_text()
