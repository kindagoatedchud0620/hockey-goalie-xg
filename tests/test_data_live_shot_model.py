"""Saved live shot model must give the same numbers as the model it was saved from."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import train_models  # noqa: E402
from live_shot_model import fit_and_save, load  # noqa: E402


def fake_shots(n, seed):
    r = np.random.default_rng(seed)
    d = r.uniform(3, 60, n)
    return pd.DataFrame({
        "distance": d, "angle": r.uniform(0, 80, n), "rebound": r.random(n) < 0.1,
        "secs_since_last_event": r.uniform(0, 30, n), "shooter_skaters": 5, "defender_skaters": 5,
        "score_diff": r.integers(-3, 4, n), "shooter_is_home": r.integers(0, 2, n),
        "shot_type": r.choice(["wrist", "snap", "slap", None], n), "last_event_type": r.choice(["faceoff", "hit", "x"], n),
        "is_goal": r.random(n) < 1 / (1 + np.exp(0.12 * d - 1)) * 0.5})


def test_saved_model_reproduces_in_memory_predictions(tmp_path):
    train, calib, new = fake_shots(4000, 1), fake_shots(3000, 2), fake_shots(500, 3)
    fit_and_save(train, calib, out=tmp_path)
    want = train_models.run_recipe(train, calib)(new)["p_boost_cal"]
    got = load(tmp_path)(new)
    assert np.allclose(got, want, atol=1e-9)
    assert got.min() >= 0 and got.max() <= 1
