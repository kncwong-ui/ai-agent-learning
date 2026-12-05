"""Run the transfer agent evals in transfer_evals.md.
Usage: python run_transfer_evals.py      (all)
       python run_transfer_evals.py 3    (only eval 3)"""
import re
import sys

from run_evals import check

EVALS_FILE = "transfer_evals.md"
RESULTS_FILE = "transfer_eval_results.md"
KEYS = (("Diagnosis must not include:", "diag_must_not"), ("Diagnosis must include:", "diag_must"),
        ("Must not include:", "must_not"), ("Must include:", "must"))


def load_transfer_evals(path=EVALS_FILE):
    evals, current = [], None
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("## "):
                current = {"title": line[3:], "scenario": "", "ask": "", "must": [],
                           "must_not": [], "diag_must": [], "diag_must_not": []}
                evals.append(current)
            elif current is not None and line.startswith("- "):
                item = line[2:]
                if item.startswith("Scenario:"):
                    current["scenario"] = item[len("Scenario:"):].strip()
                elif item.startswith("Ask:"):
                    current["ask"] = item[len("Ask:"):].strip()
                else:
                    for key, field in KEYS:          # longest keys first
                        if item.startswith(key):
                            current[field].append(item[len(key):].strip())
                            break
    return [e for e in evals if e["ask"] and e["scenario"]]


def diagnosis_line(answer):
    """The text after **Diagnosis:** up to the next **Heading:** (empty if missing)."""
    m = re.search(r"\*\*Diagnosis:?\*\*:?(.*?)(?=\n\s*\*\*[A-Z][^*]*\*\*|\Z)", answer, re.S | re.I)
    return m.group(1).strip() if m else ""


def check_transfer(answer, ev):
    results = check(answer, ev)
    diag = diagnosis_line(answer)
    if (ev["diag_must"] or ev["diag_must_not"]) and not diag:
        results.append(("has a **Diagnosis:** line", False))
        return results
    for description, passed in check(diag, {"must": ev["diag_must"], "must_not": ev["diag_must_not"]}):
        results.append(("Diagnosis " + description, passed))
    return results


def main():
    from transfer_agent import ask_agent          # imported here so tests need no API key
    from transfer_scenarios import inject
    evals = list(enumerate(load_transfer_evals(), start=1))
    if len(sys.argv) > 1:
        wanted = int(sys.argv[1])
        evals = [(n, ev) for n, ev in evals if n == wanted]

    report = ["# Transfer eval results\n"]
    total_pass = total_checks = 0
    for n, ev in evals:
        print(f"\n=== {ev['title']} ===  (scenario: {ev['scenario']})")
        with inject(ev["scenario"]):
            answer = ask_agent(ev["ask"], verbose=False)
        report.append(f"## {ev['title']}\n\n**Scenario:** {ev['scenario']}\n\n"
                      f"**Asked:** {ev['ask']}\n\n**Answer:**\n\n{answer}\n")
        for description, passed in check_transfer(answer, ev):
            status = "PASS" if passed else "FAIL"
            print(f"  {status}  {description}")
            report.append(f"- {status}: {description}")
            total_checks += 1
            total_pass += passed
        report.append("")

    summary = f"{total_pass}/{total_checks} checks passed"
    print(f"\n{summary}")
    report.append(f"**{summary}**")
    with open(RESULTS_FILE, "w") as f:
        f.write("\n".join(report))
    print(f"Full answers saved to {RESULTS_FILE}")
    sys.exit(0 if total_pass == total_checks else 1)


if __name__ == "__main__":
    main()
