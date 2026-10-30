import sys
from fault_agent import ask_agent

EVALS_FILE = "evals.md"
RESULTS_FILE = "eval_results.md"


def load_evals(path=EVALS_FILE):
    """Read the questions and checks from evals.md."""
    evals, current = [], None
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("## "):
                current = None
                if "not evals" in line.lower():
                    continue                      # skip the Field notes section
                current = {"title": line[3:], "ask": "", "must": [], "must_not": []}
                evals.append(current)
            elif current is not None and line.startswith("- "):
                item = line[2:]
                if item.startswith("Ask:"):
                    current["ask"] = item[len("Ask:"):].strip()
                elif item.startswith("Must not include:"):
                    current["must_not"].append(item[len("Must not include:"):].strip())
                elif item.startswith("Must include:"):
                    current["must"].append(item[len("Must include:"):].strip())
    return [e for e in evals if e["ask"]]


def check(answer, ev):
    """Return a list of (description, passed) for every check.
    A phrase can list alternatives separated by |, e.g. 'not in | isn't in'."""
    text = answer.lower()
    results = []
    for phrase in ev["must"]:
        options = [p.strip().lower() for p in phrase.split("|")]
        results.append((f"includes '{phrase}'", any(o in text for o in options)))
    for phrase in ev["must_not"]:
        options = [p.strip().lower() for p in phrase.split("|")]
        results.append((f"does not include '{phrase}'", all(o not in text for o in options)))
    return results

def main():
    evals = list(enumerate(load_evals(), start=1))
    if len(sys.argv) > 1:                         # e.g. python run_evals.py 1
        wanted = int(sys.argv[1])
        evals = [(n, ev) for n, ev in evals if n == wanted]

    report = ["# Eval results\n"]
    total_pass = total_checks = 0

    for n, ev in evals:
        print(f"\n=== {ev['title']} ===")
        print(f"Asking: {ev['ask']}")
        answer = ask_agent(ev["ask"], verbose=False)   # fresh conversation each time

        report.append(f"## {ev['title']}\n\n**Asked:** {ev['ask']}\n\n**Answer:**\n\n{answer}\n")
        for description, passed in check(answer, ev):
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