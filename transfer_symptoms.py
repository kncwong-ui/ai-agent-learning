"""Symptom table: things you see, hear or feel on the transfer line.
Field clues come from the maintenance electrician; checks are marked draft until reviewed."""
import csv
from pathlib import Path

SYMPTOM_FILE = Path(__file__).parent / "transfer_symptoms.csv"
FIELDS = ["key", "symptom", "when_in_cycle", "field_clues", "first_questions",
          "electrical_or_mechanical", "checks", "related_stop_data", "status"]


def load_symptoms():
    with open(SYMPTOM_FILE, newline="") as f:
        return list(csv.DictReader(f))


def list_transfer_symptoms():
    rows = load_symptoms()
    if not rows:
        return "The transfer symptom table is empty. Do not guess."
    out = []
    for r in rows:
        out.append(f"{r['key']}: {r['symptom']} ({r['when_in_cycle']})\n"
                   f"  Field clues (verified by the electrician): {r['field_clues']}\n"
                   f"  Ask first: {r['first_questions']}\n"
                   f"  Electrical or mechanical: {r['electrical_or_mechanical']}\n"
                   f"  Checks in order: {r['checks']}\n"
                   f"  Related stop data: {r['related_stop_data']}\n"
                   f"  Status: {r['status']}")
    return "\n\n".join(out)
