import csv
from pathlib import Path

CAUSE_FILE = Path(__file__).parent / "transfer_causes.csv"
FIELDS = ["key", "name", "fingerprint", "likely_causes", "checks", "fix"]


def load_causes():
    with open(CAUSE_FILE, newline="") as f:
        return list(csv.DictReader(f))


def list_transfer_causes():
    rows = load_causes()
    if not rows:
        return "The transfer cause table is empty. Do not guess."
    out = []
    for r in rows:
        out.append(f"{r['key']}: {r['name']}\n"
                   f"  Fingerprint: {r['fingerprint']}\n"
                   f"  Likely causes: {r['likely_causes']}\n"
                   f"  Checks in order: {r['checks']}\n"
                   f"  Fix direction: {r['fix']}")
    return "\n\n".join(out)
