import csv
from pathlib import Path

INFO_FILE = Path(__file__).parent / "pump_info.csv"


def load_info():
    with open(INFO_FILE, newline="") as f:
        return list(csv.DictReader(f))


def normalize_pump(pump):
    return "".join(ch for ch in str(pump) if ch.isdigit())


def read_pump_info(pump):
    """Return the verified facts about one pump (ramp times, PID settings, simulation notes)."""
    wanted = normalize_pump(pump)
    rows = [r for r in load_info() if normalize_pump(r["pump"]) == wanted]
    if not rows:
        return (f"No verified information for PUMP-{wanted} in pump_info.csv. "
                "Do not guess ramp times or settings.")
    lines = [f"Verified facts for PUMP-{wanted} (from pump_info.csv):"]
    for r in rows:
        lines.append(f"- {r['topic']}: {r['fact']}")
    return "\n".join(lines)
