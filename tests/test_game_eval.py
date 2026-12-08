"""Tests for src/game_eval.py on fake data (V4-I1)."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, "src")
import game_eval as g


def _fake(n=20000, seed=0):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.2, 0.8, n)
    y = (rng.uniform(size=n) < p).astype(float)
    return y, p


def _sharpen(p, k):
    z = np.log(p / (1 - p))
    return 1 / (1 + np.exp(-k * z))


def test_perfect_calibration_slope_near_one():
    y, p = _fake()
    assert abs(g.calibration_slope(y, p) - 1) < 0.05


def test_overconfident_slope_under_one():
    y, p = _fake()
    assert g.calibration_slope(y, _sharpen(p, 3.0)) < 0.6


def test_underconfident_slope_over_one():
    y, p = _fake()
    assert g.calibration_slope(y, _sharpen(p, 0.5)) > 1.5


def test_bootstrap_gap_positive_when_model_clearly_better():
    y, p = _fake()
    base = np.full_like(p, g.baseline_rate(y))
    mean, lo, hi = g.bootstrap_gap(y, p, base)
    assert mean > 0 and lo > 0 and lo <= mean <= hi


def test_bootstrap_gap_is_seeded():
    y, p = _fake(2000)
    base = np.full_like(p, 0.5)
    assert g.bootstrap_gap(y, p, base) == g.bootstrap_gap(y, p, base)


def test_log_loss_and_brier_known_values():
    y = np.array([1.0, 0.0])
    p = np.array([0.5, 0.5])
    assert abs(g.log_loss(y, p) - np.log(2)) < 1e-12
    assert abs(g.brier(y, p) - 0.25) < 1e-12


def test_baseline_rate_is_mean():
    assert g.baseline_rate([1, 0, 1, 1]) == 0.75
