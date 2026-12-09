"""Game-level scoring functions for V4 (D49-D52). Functions only: no file reads, no data paths.

Inputs: y = 0/1 outcomes (one per game), p = predicted probabilities (one per game).
"""
import numpy as np

EPS = 1e-12


def _as_arrays(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    assert y.shape == p.shape, "y and p must have the same length"
    return y, p


def baseline_rate(train_outcomes):
    """Constant baseline: the home-win rate of the training games."""
    y = np.asarray(train_outcomes, dtype=float)
    assert y.size > 0, "no training outcomes"
    return float(y.mean())


def log_loss(y, p):
    """Mean negative log likelihood. Lower is better."""
    y, p = _as_arrays(y, p)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    """Mean squared error of the probabilities. Lower is better."""
    y, p = _as_arrays(y, p)
    return float(np.mean((p - y) ** 2))


def calibration_slope(y, p, iters=100, tol=1e-10):
    """Slope b of logistic regression of y on logit(p), with an intercept.
    1 = calibrated. Under 1 = overconfident. Over 1 = underconfident.
    Newton's method in numpy (no fitting library)."""
    y, p = _as_arrays(y, p)
    z = np.log(p / (1 - p))
    X = np.column_stack([np.ones_like(z), z])
    beta = np.array([0.0, 1.0])
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(X @ beta)))
        grad = X.T @ (y - q)
        H = X.T @ (X * (q * (1 - q))[:, None])
        step = np.linalg.solve(H, grad)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    return float(beta[1])


def bootstrap_gap(y, p_model, p_base, n=2000, seed=42):
    """Gap in log loss, baseline minus model, per game. Positive = model better.
    Resamples games with replacement. Returns (mean gap, 2.5% point, 97.5% point)."""
    y, pm = _as_arrays(y, p_model)
    _, pb = _as_arrays(y, p_base)
    per_game = -(y * np.log(pb) + (1 - y) * np.log(1 - pb)) + (y * np.log(pm) + (1 - y) * np.log(1 - pm))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, per_game.size, size=(n, per_game.size))
    means = per_game[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(per_game.mean()), float(lo), float(hi)


def brier_decomposition(y, p, bins=10):
    """Murphy decomposition of the Brier score (D79 J): brier = reliability - resolution + uncertainty (+ binning error).
    Fixed equal-width bins on [0, 1] (10 by default, set before any result is seen). Reliability = how far the forecasts in a bin are
    from the bin's observed rate (calibration; lower is better). Resolution = how far the bins' rates are from the overall rate
    (the forecasts tell games apart; higher is better). Uncertainty = o(1-o), the Brier score of always forecasting the base rate.
    Forecasts are first replaced by the bin's mean forecast, so the identity is exact only when forecasts inside a bin are equal;
    `binning_error` = brier - (reliability - resolution + uncertainty) is returned so it is never hidden."""
    y, p = _as_arrays(y, p)
    k = np.minimum((p * bins).astype(int), bins - 1)
    o_bar = y.mean()
    rel = res = 0.0
    for b in range(bins):
        m = k == b
        if m.any():
            w = m.mean()
            rel += w * (p[m].mean() - y[m].mean()) ** 2
            res += w * (y[m].mean() - o_bar) ** 2
    unc = o_bar * (1 - o_bar)
    br = brier(y, p)
    return {"brier": br, "reliability": float(rel), "resolution": float(res), "uncertainty": float(unc),
            "binning_error": float(br - (rel - res + unc))}
