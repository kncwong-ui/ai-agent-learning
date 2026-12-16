"""Practice mode for the transfer agent: a simulated shift with a hidden cause.

The scenario's simulated stops replace what the statistics tool reads (nothing
touches a PLC or real data). The session is saved as
troubleshooting_log/<date>_PRACTICE-<station>.md, apart from real logs.

Usage:  python practice_transfer.py weak_brake
        python practice_transfer.py          (lists the scenarios)
"""
import sys

from transfer_scenarios import SCENARIOS, inject


def main(argv):
    if not argv or argv[0] not in SCENARIOS:
        print("Scenarios:", ", ".join(sorted(SCENARIOS)))
        return
    name = argv[0]
    import transfer_agent                  # imported here so listing needs no API key
    with inject(name):
        print(f"PRACTICE MODE: a simulated shift with a hidden cause (scenario kept secret "
              "in the log name; nothing is read from or written to a PLC).")
        transfer_agent.main(log_prefix="PRACTICE-")


if __name__ == "__main__":
    main(sys.argv[1:])
