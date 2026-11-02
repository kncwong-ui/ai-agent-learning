import csv

PUMP_FAULT_FILE = "pump_faults.csv"


def load_pump_faults():
    """Read the pump fault table into a dictionary keyed by bit number."""
    with open(PUMP_FAULT_FILE, newline="") as f:
        return {int(row["bit"]): row for row in csv.DictReader(f)}


def active_bits(fault_word):
    """Return the bit numbers that are ON in a fault word, e.g. 36 -> [2, 5]."""
    fault_word = int(fault_word)
    return [bit for bit in range(32) if fault_word & (1 << bit)]


def describe_fault_word(fault_word):
    """Turn a fault word into text the agent can read, from the verified table."""
    bits = active_bits(fault_word)
    if not bits:
        return f"Fault word {fault_word}: no fault bits are active."

    faults = load_pump_faults()
    parts = [f"Fault word {fault_word}: active bits {bits}"]
    for bit in bits:
        row = faults.get(bit)
        if row is None:
            parts.append(f"\nBit {bit}: NOT in the pump fault table. Do not guess its meaning.")
            continue
        parts.append(
            f"\nBit {bit} - {row['key']} ({row['name']}, {row['severity']})\n"
            f"Likely causes: {row['likely_causes']}\n"
            f"Checks: {row['checks']}\n"
            f"Trip hints: {row['trip_hints']}"
        )
    return "\n".join(parts)


if __name__ == "__main__":
    for word in [0, 4, 36, 32768]:
        print(describe_fault_word(word))
        print()