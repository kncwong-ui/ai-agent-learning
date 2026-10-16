import csv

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

# Test section: runs only when you run this file directly
if __name__ == "__main__":
    for test in ["F005", "f5", "5", "F013", "F099"]:
        print(f"--- lookup_fault('{test}') ---")
        print(lookup_fault(test))
        print()