"""Practice mode: run the pump agent on a made-up fault, as if it were live.

The scenario's fake live values and alarm history replace what the tools see
(nothing touches the PLC, OPC-UA server or real historian). The session is saved
as troubleshooting_log/<date>_PRACTICE-<pump>.md so it never mixes with real logs.

Usage:  python practice_case.py p101_no_flow
        python practice_case.py          (lists the scenarios)
"""
import sys

from pump_scenarios import SCENARIOS, inject


def main(argv):
    if not argv or argv[0] not in SCENARIOS:
        print("Scenarios:", ", ".join(sorted(SCENARIOS)))
        return
    name = argv[0]
    import pump_agent                      # imported here so listing needs no API key
    with inject(name) as sc:
        print(f"PRACTICE MODE: scenario '{name}' (fake values for PUMP-{sc['pump']}; "
              "nothing is read from or written to the PLC).")
        pump_agent.main(log_prefix="PRACTICE-")


if __name__ == "__main__":
    main(sys.argv[1:])
