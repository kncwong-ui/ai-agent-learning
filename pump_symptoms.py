import csv
from pathlib import Path

SYMPTOM_FILE = Path(__file__).parent / "pump_symptoms.csv"


def load_symptoms():
    with open(SYMPTOM_FILE, newline="") as f:
        return list(csv.DictReader(f))


def list_symptoms():
    rows = load_symptoms()
    if not rows:
        return "The symptom table is empty. Do not guess."
    lines = []
    for row in rows:
        lines.append(
            f"{row['key']}: {row['name']}\n"
            f"  Symptom: {row['symptom']}\n"
            f"  Causes in check order: {row['likely_causes']}\n"
            f"  Checks in the same order: {row['checks']}"
        )
    return "\n\n".join(lines)