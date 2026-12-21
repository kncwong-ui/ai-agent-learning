"""Step 2 of ML vs rules: Gaussian anomaly detection (Machine Learning Specialization, course 3).

Fit:   for each feature j, mu_j and sigma_j^2 from HEALTHY stops only.
Score: p(x) = product over j of the Gaussian p(x_j; mu_j, sigma_j^2).
       We add log p(x_j) instead of multiplying: the product of many small numbers
       underflows to 0 in a computer, the sum of logs does not. Lower = more unusual.
Flag:  log p(x) < epsilon  (epsilon is chosen in step 3).
"""
import numpy as np

import transfer_sim
from transfer_features import stop_features, NAMES, MODEL_FEATURES, MIN_SPREAD

IDX = [NAMES.index(n) for n in MODEL_FEATURES]
TRAIN_SEEDS = range(101, 111)      # 10 healthy shifts to learn "normal"


def feature_matrix(rows):
    """One row per stop (after the first 20), one column per model feature."""
    return np.array(stop_features(rows))[:, IDX]


def fit(X):
    """mu and sigma^2 per feature, as in the course. Variance has a floor so a feature
    that never moves on a healthy line (creep) cannot divide by zero."""
    mu = X.mean(axis=0)
    var = np.maximum(X.var(axis=0), MIN_SPREAD ** 2)
    return mu, var


def log_p(X, mu, var):
    """log p(x) for each row: sum of the log of each feature's Gaussian."""
    return np.sum(-0.5 * np.log(2 * np.pi * var) - (X - mu) ** 2 / (2 * var), axis=1)


def train(seeds=TRAIN_SEEDS):
    X = np.vstack([feature_matrix(transfer_sim.simulate((), seed=s)) for s in seeds])
    return fit(X)
