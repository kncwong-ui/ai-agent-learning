from transfer_threshold import f1_at, choose_epsilon, EPSILON

DATA = [(-3.0, 0, "healthy"), (-8.0, 0, "healthy"), (-60.0, 1, "a"), (-200.0, 1, "b")]


def test_f1_perfect_when_threshold_separates():
    f1, prec, rec, tp, fp, fn = f1_at(-20.0, DATA)
    assert (f1, tp, fp, fn) == (1.0, 2, 0, 0)


def test_f1_drops_with_a_false_alarm():
    f1, prec, rec, tp, fp, fn = f1_at(-5.0, DATA)
    assert fp == 1 and f1 < 1.0


def test_choose_epsilon_finds_a_separating_threshold():
    eps, (f1, *_rest) = choose_epsilon(DATA)
    assert f1 == 1.0 and -60.0 < eps < -8.0


def test_chosen_epsilon_sits_between_healthy_and_faulty_from_validation():
    assert -49.6 < EPSILON < -10.3
