"""Small fake shots table with the same columns as shots.parquet (data contract 1)."""
import numpy as np
import pandas as pd

SEASONS = (2021, 2022, 2023, 2024, 2025)


def make_fake_shots(n_per_season=2000, seed=0):
    rng = np.random.default_rng(seed)
    parts = []
    for s in SEASONS:
        n = n_per_season
        dist = rng.uniform(2, 70, n)
        p = np.clip(0.25 * np.exp(-dist / 18), 0.01, 0.5)  # closer = likelier
        parts.append(pd.DataFrame({
            "shot_id": [f"{s}_{i}" for i in range(n)],
            "game_id": [f"{s}02{i // 25:04d}" for i in range(n)],
            "season": s,
            "game_date": f"{s}-11-01",
            "period": rng.integers(1, 4, n),
            "game_seconds": rng.integers(0, 3600, n),
            "is_goal": rng.random(n) < p,
            "shot_type": rng.choice(["wrist", "snap", "slap", "backhand", "tip-in"], n),
            "distance": dist,
            "angle": rng.uniform(0, 90, n),
            "rebound": rng.random(n) < 0.08,
            "secs_since_last_event": rng.integers(0, 60, n),
            "last_event_type": rng.choice(["faceoff", "shot-on-goal", "hit", "giveaway"], n),
            "shooter_skaters": rng.choice([5, 4, 6], n, p=[0.85, 0.1, 0.05]),
            "defender_skaters": rng.choice([5, 4, 3], n, p=[0.8, 0.15, 0.05]),
            "score_diff": rng.integers(-3, 4, n),
            "shooter_is_home": rng.random(n) < 0.5,
            "shooting_team_id": rng.integers(1, 33, n),
            "defending_team_id": rng.integers(1, 33, n),
            "shooter_id": rng.integers(8470000, 8480000, n),
            "goalie_id": rng.integers(8470000, 8480000, n),
        }))
    return pd.concat(parts, ignore_index=True)
