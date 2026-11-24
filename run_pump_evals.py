"""Run the pump agent fault-injection evals in pump_evals.md.
Usage: python run_pump_evals.py      (all)
       python run_pump_evals.py 3    (only eval 3)"""
import sys
from pump_agent import ask_agent
from pump_scenarios import inject
from run_evals import check

EVALS_FILE = "pump_evals.md"
RESULTS_FILE = "pump_eval_results.md"


def load_pump_evals(path=EVALS_FILE):
    evals, current = [], None
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if line.startswith("## "):
                current = {"title": line[3:], "scenario": "", "ask": "",
                           "must": [], "must_not": []}
                evals.append(current)
            elif current is not None and line.startswith("- "):
                item = line[2:]
                for key, field in (("Scenario:", "scenario"), ("Ask:", "ask")):
                    if item.startswith(key):
                        current[field] = item[len(key):].strip()
                if item.startswith("Must not include:"):
                    current["must_not"].append(item[len("Must not include:"):].strip())
                elif item.startswith("Must include:"):
                    current["must"].append(item[len("Must include:"):].strip())
    return [e for e in evals if e["ask"] and e["scenario"]]


def main():
    evals = list(enumerate(load_pump_evals(), start=1))
    if len(sys.argv) > 1:
        wanted = int(sys.argv[1])
        evals = [(n, ev) for n, ev in evals if n == wanted]

    report = ["# Pump eval results\n"]
    total_pass = total_checks = 0
    for n, ev in evals:
        print(f"\n=== {ev['title']} ===  (scenario: {ev['scenario']})")
        with inject(ev["scenario"]):
            answer = ask_agent(ev["ask"], verbose=False)
        report.append(f"## {ev['title']}\n\n**Scenario:** {ev['scenario']}\n\n"
                      f"**Asked:** {ev['ask']}\n\n**Answer:**\n\n{answer}\n")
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
