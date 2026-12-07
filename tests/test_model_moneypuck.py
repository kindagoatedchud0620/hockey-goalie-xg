import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, "src")
import compare_moneypuck as c


def test_convert_is_monotone_in_range_and_fixes_bias():
    rng = np.random.default_rng(0)
    xg = rng.beta(1, 9, 50_000)
    y = rng.random(50_000) < xg * 0.7           # their xG runs 30% too high on our footing
    out = c.convert(xg[:25_000], y[:25_000], xg[25_000:])
    assert out.min() >= 0 and out.max() <= 1
    order = np.argsort(xg[25_000:]); assert (np.diff(out[order]) >= -1e-12).all()
    assert abs(out.mean() - y[25_000:].mean()) < 0.005 < abs(xg.mean() - y.mean())


def test_paired_diff_sign_and_range():
    rng = np.random.default_rng(1)
    p = rng.beta(1, 9, 20_000); y = rng.random(20_000) < p
    d, lo, hi = c.paired_logloss_diff(y, p, np.full_like(p, y.mean()))  # truth vs a flat guess
    assert d < 0 and lo < d < hi


def test_no_final_test_loader_and_no_held_out_season_text():
    src = Path("src/compare_moneypuck.py").read_text()
    assert "load_FINAL_TEST_ONLY" not in src and "2025" not in src
    assert "moneypuck" not in " ".join(__import__("features").FEATURES).lower()
