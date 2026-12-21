import numpy as np
import transfer_sim
from transfer_anomaly import fit, log_p, train, feature_matrix
from transfer_features import MIN_SPREAD


def test_fit_learns_mean_and_variance_with_a_floor():
    X = np.array([[1.0, 5.0], [3.0, 5.0]])
    mu, var = fit(X)
    assert np.allclose(mu, [2.0, 5.0])
    assert var[0] == 1.0 and var[1] == MIN_SPREAD ** 2      # constant column gets the floor


def test_point_at_the_mean_is_most_likely():
    mu, var = np.array([0.0]), np.array([1.0])
    lp = log_p(np.array([[0.0], [1.0], [3.0]]), mu, var)
    assert lp[0] > lp[1] > lp[2]


def test_new_healthy_shift_scores_higher_than_a_faulty_one():
    mu, var = train()
    healthy = log_p(feature_matrix(transfer_sim.simulate((), seed=205)), mu, var)
    faulty = log_p(feature_matrix(transfer_sim.simulate(("ramp_longer",), seed=3)), mu, var)
    assert np.median(healthy) > np.median(faulty) + 50
