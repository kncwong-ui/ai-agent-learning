import csv
import os

FAULT_FILE = "motor_faults.csv"
PENDING_FILE = "pending_faults.csv"
FIELDS = ["code", "name", "likely_causes", "checks", "trip_hints"]

FAULT_FILE = "motor_faults.csv"


def load_faults():
    """Read the CSV and return a dictionary keyed by fault code."""
    with open(FAULT_FILE, newline="") as f:
        return {row["code"]: row for row in csv.DictReader(f)}


def normalize_code(code):
    """Turn 'f5', 'F5', '5' or 'F005' into the standard form 'F005'."""
    code = code.strip().upper()
    if code.startswith("F"):
        code = code[1:]
    if code.isdigit():
        return f"F{int(code):03d}"
    return "F" + code


def lookup_fault(code):
    """Look up a fault code and return its details as text."""
    faults = load_faults()
    key = normalize_code(code)
    row = faults.get(key)

    if row is None:
        known = ", ".join(faults)
        return (f"Fault {key} is not in the fault table. Known codes: {known}. "
                "Do not guess. Tell the user to check the drive manual.")

    return (f"{row['code']} - {row['name']}\n"
            f"Likely causes: {row['likely_causes']}\n"
            f"Checks: {row['checks']}\n"
            f"Trip hints: {row.get('trip_hints', 'none')}")    

def suggest_fault(code, name, likely_causes, checks, trip_hints):
    """Add a proposed fault to the review queue. Never touches the verified table."""
    key = normalize_code(code)
    if key in load_faults():
        return f"{key} is already in the verified table. Not added to the review queue."

    values = [key, name, likely_causes, checks, trip_hints]
    values = [v.replace(",", ";").strip() for v in values]  # keep the no-commas rule
    if not all(values):
        return "Suggestion rejected: every field must be filled in."

    new_file = not os.path.exists(PENDING_FILE)
    with open(PENDING_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(FIELDS)
        writer.writerow(values)
    return f"{key} added to the review queue. It is NOT verified until Kevin approves it."

# Test section: runs only when you run this file directly
if __name__ == "__main__":
    for test in ["F005", "f5", "5", "F013", "F099"]:
        print(f"--- lookup_fault('{test}') ---")
        print(lookup_fault(test))
        print()