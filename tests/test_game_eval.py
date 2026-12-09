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


def test_brier_decomposition_hand_worked():
    # 8 games. Four forecast 0.8: three home wins and a loss (rate 0.75). Four forecast 0.2: one home win and three losses (rate 0.25).
    # Base rate 0.5, so uncertainty = 0.25. Reliability = 0.5*(0.8-0.75)^2 + 0.5*(0.2-0.25)^2 = 0.0025.
    # Resolution = 0.5*(0.75-0.5)^2 + 0.5*(0.25-0.5)^2 = 0.0625. Brier = 0.0025 - 0.0625 + 0.25 = 0.19 (checked by hand game by game: 1.52 / 8).
    y = [1, 1, 1, 0, 0, 0, 0, 1]
    p = [0.8] * 4 + [0.2] * 4
    d = g.brier_decomposition(y, p)
    assert abs(d["reliability"] - 0.0025) < 1e-12
    assert abs(d["resolution"] - 0.0625) < 1e-12
    assert abs(d["uncertainty"] - 0.25) < 1e-12
    assert abs(d["brier"] - 0.19) < 1e-12
    assert abs(d["binning_error"]) < 1e-12  # forecasts inside a bin are equal, so the identity is exact


def test_brier_decomposition_shows_binning_error_when_forecasts_differ_inside_a_bin():
    d = g.brier_decomposition([1, 0, 1, 0], [0.51, 0.59, 0.52, 0.58])
    assert d["binning_error"] != 0.0
    assert abs(d["brier"] - g.brier([1, 0, 1, 0], [0.51, 0.59, 0.52, 0.58])) < 1e-12
