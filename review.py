import csv
from faults import FAULT_FILE, PENDING_FILE, FIELDS, load_faults, normalize_code


def read_pending():
    try:
        with open(PENDING_FILE, newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        return []


def problems_with(row):
    """Same safety rules as the tests: block approval if any fail."""
    issues = []
    if not all((row.get(k) or "").strip() for k in FIELDS):
        issues.append("a field is empty")
    if "megger" in row["checks"].lower() and "LOTO" not in row["checks"]:
        issues.append("megger step without LOTO")
    return issues


def append_to_verified(rows):
    # Make sure the file ends with a line break, so the new row
    # doesn't get glued onto the end of the last line.
    with open(FAULT_FILE, newline="") as f:
        text = f.read()
    with open(FAULT_FILE, "a", newline="") as f:
        if text and not text.endswith(("\n", "\r")):
            f.write("\n")
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writerows(rows)


def save_queue(rows):
    with open(PENDING_FILE, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    pending = read_pending()
    if not pending:
        print("Review queue is empty.")
        return

    verified = load_faults()
    approved, keep, seen = [], [], set()

    for row in pending:
        row = {k: (row.get(k) or "").strip() for k in FIELDS}
        row["code"] = normalize_code(row["code"])
        code = row["code"]
        print("\n" + "=" * 60)

        if code in verified:
            print(f"{code}: already verified. Dropped from the queue.")
            continue
        if code in seen:
            print(f"{code}: duplicate in the queue. Dropped.")
            continue
        seen.add(code)

        for k in FIELDS:
            print(f"{k:>14}: {row[k]}")

        issues = problems_with(row)
        if issues:
            print(f"  Cannot approve: {', '.join(issues)}. Fix it in {PENDING_FILE}, then review again.")
            keep.append(row)
            continue

        choice = input("  [a]pprove, [r]eject, [k]eep for later? ").strip().lower()
        if choice == "a":
            approved.append(row)
            print("  Approved.")
        elif choice == "r":
            print("  Rejected.")
        else:
            keep.append(row)
            print("  Kept in the queue.")

    if approved:
        append_to_verified(approved)
    save_queue(keep)
    print(f"\nDone: {len(approved)} approved, {len(keep)} kept in the queue.")
    print("Now run: pytest -v")


if __name__ == "__main__":
    main()