import transfer_sim
from transfer_features import stop_features, NAMES, MODEL_FEATURES, WINDOW


def test_one_row_per_stop_after_the_first_window():
    rows = transfer_sim.simulate((), seed=1)
    f = stop_features(rows)
    assert len(f) == len(rows) - WINDOW + 1
    assert all(len(r) == len(NAMES) for r in f)


def test_model_uses_only_rolling_features():
    assert set(MODEL_FEATURES) <= set(NAMES)
    assert all(n.endswith("_20") for n in MODEL_FEATURES)


def test_healthy_line_has_no_creep():
    f = stop_features(transfer_sim.simulate((), seed=1))
    i = NAMES.index("mean_abs_creep_20")
    assert max(r[i] for r in f) == 0


def test_weak_brake_shows_in_creep_feature():
    f = stop_features(transfer_sim.simulate(("weak_brake",), seed=3))
    i = NAMES.index("mean_abs_creep_20")
    assert max(r[i] for r in f) > 1
