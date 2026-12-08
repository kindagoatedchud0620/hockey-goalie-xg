"""Known-answer checks for src/sim_study.py (V6-C2, D65). Fake spread only: no real data is read."""
import sys
import time
from pathlib import Path

import numpy as np
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import sim_study as ss


def _fake_pool(n=2624, seed=1):
    # Same shape as the real spread: mean about 0.56, logit spread about 0.37.
    rng = np.random.default_rng(seed)
    return expit(logit(0.5648) + 0.37 * rng.standard_normal(n))


def test_perfect_model_mean_slope_near_one():
    pw = _fake_pool()
    rng = np.random.default_rng(ss.SEED)
    _, _, slopes = ss.simulate_power(rng, pw, n=2000, nsim=500, make_q=ss.q_fixed(pw), boot=False)
    assert abs(float(slopes.mean()) - 1.0) < 0.05


def test_zero_edge_model_passes_d51_1_about_two_and_a_half_percent():
    pw = _fake_pool()
    sigma = ss.zero_edge_sigma(pw)  # noise that gives the model NO true edge over the baseline
    rng = np.random.default_rng(ss.SEED)
    d51_1, _, _ = ss.simulate_power(rng, pw, n=700, nsim=1000, make_q=ss.q_noise(sigma))
    rate = float(d51_1.mean())
    assert 0.01 <= rate <= 0.05, f"zero-edge D51.1 pass rate {rate:.3f} outside 1% to 5%"


def test_same_seed_gives_same_numbers():
    pw = _fake_pool()
    sigma = ss.zero_edge_sigma(pw)
    runs = []
    for _ in range(2):
        rng = np.random.default_rng(ss.SEED)
        d51_1, d51_2, slopes = ss.simulate_power(rng, pw, n=700, nsim=100, make_q=ss.q_noise(sigma))
        runs.append((d51_1.copy(), d51_2.copy(), slopes.copy()))
    a, b = runs
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]) and np.array_equal(a[2], b[2])


def test_honest_model_slope_about_one_at_full_size():
    # Honest (true) model at the real 2025-26 game count. Median slope within 0.02 of 1.
    pw = _fake_pool()
    rng = np.random.default_rng(ss.SEED)
    _, _, slopes = ss.simulate_power(rng, pw, n=2624, nsim=1000, make_q=ss.q_fixed(pw), boot=False)
    assert abs(float(np.median(slopes)) - 1.0) < 0.02, f"median slope {np.median(slopes):.4f}"


def test_calibrated_partial_information_model_true_slope_about_one():
    # D66: the main power case must be an honest (calibrated) model.
    pw = _fake_pool()
    sg, ab = ss.calibrated_for_edge(pw, 0.005)
    assert abs(ss.true_slope(pw, ss.q_calibrated(sg, ab)) - 1.0) < 0.05
