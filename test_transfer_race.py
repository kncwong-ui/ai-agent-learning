import transfer_sim
from transfer_anomaly import train
from transfer_race import minutes, first_fault, ml_first_warning


def test_minutes_between_two_times():
    assert minutes("2026-12-04 07:19:00", "2026-12-04 07:59:00") == 40


def test_first_fault_is_the_first_stop_out_of_window():
    rows = transfer_sim.simulate(("thermal_slip", "heavy_body"), seed=3)
    assert first_fault(rows) == "2026-12-04 09:20:00"


def test_ml_quiet_on_a_new_healthy_shift_and_warns_on_a_fault():
    mu, var = train()
    assert ml_first_warning(transfer_sim.simulate((), seed=405), mu, var) is None
    assert ml_first_warning(transfer_sim.simulate(("heavy_body",), seed=3), mu, var) is not None
