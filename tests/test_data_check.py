"""The leak check must pass the known shot_type gap and fail on any new column that leaks."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import check_shots  # noqa: E402


def fake_shots(leaky_col):
    rng = np.random.default_rng(0)
    n = 4000
    goal = rng.random(n) < 0.1
    dist = np.where(goal, rng.uniform(1, 14, n), rng.uniform(16, 60, n))
    df = pd.DataFrame({"game_id": "g", "season": rng.integers(2021, 2025, n), "is_goal": goal,
                       "distance": dist, "rebound": goal & (rng.random(n) < 0.5),
                       "shot_type": "wrist", "other": 1.0})
    df.loc[goal.nonzero()[0][:30], leaky_col] = None  # 30 goals lose this column
    return df


def run(tmp_path, monkeypatch, col):
    path = tmp_path / "shots.parquet"
    fake_shots(col).to_parquet(path)
    monkeypatch.setattr(check_shots, "SHOTS", path)
    return check_shots.main()


def test_known_leak_does_not_fail(tmp_path, monkeypatch, capsys):
    run(tmp_path, monkeypatch, "shot_type")
    assert "KNOWN, handled" in capsys.readouterr().out


def test_new_leaky_column_fails(tmp_path, monkeypatch, capsys):
    run(tmp_path, monkeypatch, "other")
    assert "other: missing value predicts goals" in capsys.readouterr().out
