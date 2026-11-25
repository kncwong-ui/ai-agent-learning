import csv
from pathlib import Path

CHANGE_FILE = Path(__file__).parent / "pump_changes.csv"


def load_changes():
    with open(CHANGE_FILE, newline="") as f:
        return list(csv.DictReader(f))


def normalize_pump(pump):
    return "".join(ch for ch in str(pump) if ch.isdigit())


def read_change_log(pump, since=None):
    """Return verified PLC/HMI/software changes for one pump (plus changes for ALL pumps),
    oldest first. Do not assume any change was made" when there's nothing."""
    wanted = normalize_pump(pump)
    rows = [r for r in load_changes()
            if r["pump"] == "ALL" or normalize_pump(r["pump"]) == wanted]
    if since:
        rows = [r for r in rows if r["date"] >= since]
    if not rows:
        return (f"No recorded changes for PUMP-{wanted}"
                + (f" since {since}" if since else "")
                + ". Do not assume any change was made.")
    rows.sort(key=lambda r: r["date"])
    lines = [f"Change log for PUMP-{wanted} (verified records, oldest first):"]
    for r in rows:
        lines.append(f"- {r['date']} [{r['pump']}, {r['area']}] {r['change']}. Reason: {r['reason']}")
    return "\n".join(lines)
