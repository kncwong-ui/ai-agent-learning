"""Tests for the drift detector. No API calls: the agent is a fake."""
from pathlib import Path
import transfer_sim
import transfer_watch as tw
from transfer_scenarios import SCENARIOS

HERE = Path(__file__).parent


def shift(name):
    causes, seed = SCENARIOS[name]
    return transfer_sim.simulate(causes, seed=seed)


def run(name, tmp_path, ask=None):
    """Feed a shift in one stop at a time; return every (time, code) raised."""
    rows, state, raised = shift(name), {}, []
    for n in range(tw.MIN_CYCLES, len(rows) + 1):
        new, _ = tw.check_once(state, rows[:n], ask, out_dir=tmp_path)
        raised += [(rows[n - 1]["timestamp"], code) for code, _ in new]
    return raised


def codes(raised):
    return {c for _, c in raised}


def test_healthy_line_raises_nothing(tmp_path):
    assert run("healthy", tmp_path) == []
    assert not any(tmp_path.iterdir())


def test_thermal_slip_warns_drift_up(tmp_path):
    assert "DRIFT_UP" in codes(run("thermal_slip", tmp_path))


def test_warning_comes_before_the_first_fault(tmp_path):
    rows = shift("thermal_and_heavy")
    first_fault = next(r["timestamp"] for r in rows if not r["in_window"])
    first_warning = run("thermal_and_heavy", tmp_path)[0][0]
    assert first_warning < first_fault


def test_encoder_step_is_not_reported_as_drift(tmp_path):
    raised = codes(run("encoder_slip", tmp_path))
    assert "STEP" in raised
    assert "DRIFT_UP" not in raised


def test_weak_brake_warns_creep(tmp_path):
    assert "CREEP" in codes(run("weak_brake", tmp_path))


def test_comms_delay_warns_far_overshoots(tmp_path):
    assert "FAR_OVERSHOOTS" in codes(run("comms_delay", tmp_path))


def test_same_warning_waits_for_the_cooldown(tmp_path):
    raised = [t for t, c in run("weak_brake", tmp_path) if c == "CREEP"]
    from datetime import datetime
    times = [datetime.fromisoformat(t) for t in raised]
    gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
    assert all(g >= tw.COOLDOWN_SECONDS for g in gaps)


def test_not_enough_stops_no_judgement(tmp_path):
    new, path = tw.check_once({}, shift("thermal_slip")[:tw.MIN_CYCLES - 1], out_dir=tmp_path)
    assert new == [] and path is None


def test_agent_is_asked_and_answer_saved(tmp_path):
    questions = []
    def fake_ask(q):
        questions.append(q)
        return "**Diagnosis:** THERMAL_SLIP"
    run("thermal_slip", tmp_path, ask=fake_ask)
    assert questions and "Automatic early warning for ST04" in questions[0]
    saved = sorted(tmp_path.iterdir())
    assert "THERMAL_SLIP" in saved[0].read_text()


def test_hourly_cap_limits_reports(tmp_path):
    rows, state, saved_times = shift("thermal_and_dh_busy"), {}, []
    for n in range(tw.MIN_CYCLES, len(rows) + 1):
        _, path = tw.check_once(state, rows[:n], out_dir=tmp_path)
        if path:
            saved_times.append(n)
    for i, n in enumerate(saved_times):
        assert sum(1 for m in saved_times if n - 60 < m <= n) <= tw.MAX_PER_HOUR


def test_watcher_is_read_only():
    code = (HERE / "transfer_watch.py").read_text()
    for call in ("write_value", "set_value", "comm.Write"):
        assert call not in code
