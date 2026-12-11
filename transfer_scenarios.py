"""Seeded transfer scenarios for evals: a simulated shift, fed to the stats tool.
No PLC, drive or real data needed.

    with inject("ramp_longer"):
        answer = ask_agent("...")
"""
import tempfile
from contextlib import contextmanager
from pathlib import Path

import transfer_sim
import transfer_stats

# name -> (causes, seed). Fixed seeds: every run sees the same shift.
SCENARIOS = {
    "healthy": ((), 3),
    "slow_speed_high": (("slow_speed_high",), 3),
    "ramp_longer": (("ramp_longer",), 3),
    "thermal_slip": (("thermal_slip",), 3),
    "heavy_body": (("heavy_body",), 3),
    "dh_busy": (("dh_busy",), 3),
    "comms_delay": (("comms_delay",), 3),
    "weak_brake": (("weak_brake",), 3),
    "encoder_slip": (("encoder_slip",), 3),
    "thermal_and_dh_busy": (("thermal_slip", "dh_busy"), 3),
    "thermal_and_heavy": (("thermal_slip", "heavy_body"), 3),   # starts fine, drifts into the limit mid-shift
    "no_data": (None, 0),           # no cycle file at all
}


@contextmanager
def inject(name):
    """Point transfer_stats at a simulated shift for this scenario, then put it back."""
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {name}")
    causes, seed = SCENARIOS[name]
    original = transfer_stats.CYCLE_FILE
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "transfer_cycles.csv"
        if causes is not None:
            transfer_sim.write_csv(transfer_sim.simulate(causes, seed=seed), path)
        transfer_stats.CYCLE_FILE = path
        try:
            yield path
        finally:
            transfer_stats.CYCLE_FILE = original
