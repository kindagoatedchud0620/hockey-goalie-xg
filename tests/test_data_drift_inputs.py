"""Drift inputs on tiny made-up live files: the arithmetic, the flags, and the stored ranges."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import drift_inputs as di  # noqa: E402


def shots_file(days):
    """days: {date: [(shots_team_a, goals_a, shots_team_b, goals_b), ...] one tuple per game}."""
    rows, n = [], 0
    for day, games in days.items():
        for a, ga, b, gb in games:
            n += 1
            rows += [dict(game_id=f"g{n:03d}", game_date=day, season=2026, team_id=2 * n, shots=a, goals=ga),
                     dict(game_id=f"g{n:03d}", game_date=day, season=2026, team_id=2 * n + 1, shots=b, goals=gb)]
    return pd.DataFrame(rows)


def xg_file(days, n_teams=8):
    """Eight teams, every team plays every day; team t has xg_for 2 + 0.1 t, xg_against 3 - 0.1 t, so the ratings fan out."""
    rows = []
    for i, day in enumerate(days):
        for t in range(n_teams):
            rows.append(dict(game_id=f"x{i}{t // 2}", game_date=day, season=2026, team_id=t, opp_id=t ^ 1, is_home=t % 2 == 0,
                             xg_for=2 + 0.1 * t, xg_against=3 - 0.1 * t))
    return pd.DataFrame(rows)


def test_shots_per_team_game_and_goal_rate_by_game_day():
    gs = shots_file({"2026-10-01": [(30, 3, 20, 1), (25, 2, 25, 2)], "2026-10-02": [(40, 4, 40, 0)]})
    d = di.shot_side(gs)
    assert d.loc[0, "games"] == 2 and d.loc[0, "shots_per_team_game"] == 25.0 and d.loc[0, "goal_rate"] == 8 / 100
    assert d.loc[1, "games"] == 1 and d.loc[1, "shots_per_team_game"] == 40.0 and d.loc[1, "goal_rate"] == 4 / 80


def test_rating_spread_starts_at_zero_then_grows_and_the_first_days_are_flagged_warm_up_and_light_days_not_enough():
    days = [f"2026-10-{d:02d}" for d in range(1, 31)]
    gs = shots_file({d: [(30, 3, 30, 3)] * (6 if i % 2 == 0 else 2) for i, d in enumerate(days)})  # 6 games, then 2 games, ...
    x = xg_file(days)
    daily = di.daily_inputs(gs, x)
    assert daily.loc[0, "rating_spread"] == 0 and daily.loc[1, "rating_spread"] > 0  # day 1 has no history: all ratings equal
    assert daily["rating_spread"].iloc[10] < daily["rating_spread"].iloc[25]  # ratings fan out as games pile up
    assert daily["warm_up"].tolist() == [i < di.WARM_UP_DAYS for i in range(30)]
    assert daily["enough_games"].tolist() == [i % 2 == 0 for i in range(30)]


def test_ratings_use_only_earlier_games_changing_a_later_xg_never_moves_an_earlier_spread():
    days = [f"2026-10-{d:02d}" for d in range(1, 13)]
    gs = shots_file({d: [(30, 3, 30, 3)] * 6 for d in days})
    x = xg_file(days)
    base = di.daily_inputs(gs, x)
    x2 = x.copy()
    x2.loc[x2["game_date"] >= "2026-10-09", ["xg_for", "xg_against"]] *= 5
    moved = di.daily_inputs(gs, x2)
    # the changed games are on 10-09 (row 8): the ratings before them, and so day 10-09 itself, cannot move; 10-10 can
    assert np.array_equal(base["rating_spread"].iloc[:9], moved["rating_spread"].iloc[:9]) and base["rating_spread"].iloc[9] != moved["rating_spread"].iloc[9]


def test_ranges_count_only_full_days_and_after_warm_up():
    shot_days = pd.DataFrame({"season": 2021, "game_date": [f"d{i}" for i in range(102)], "games": [10] * 100 + [1, 1],
                              "shots_per_team_game": list(np.linspace(20, 40, 100)) + [99.0, 0.0], "goal_rate": [0.1] * 102})
    rating_days = pd.DataFrame({"season": 2023, "game_date": [f"r{i}" for i in range(40)], "rating_spread": np.linspace(0, 0.4, 40),
                                "enough_games": True, "warm_up": [i < 20 for i in range(40)]})
    r = di.make_ranges(shot_days, rating_days)
    assert r["shots_per_team_game"]["days"] == 100 and r["shots_per_team_game"]["max"] == 40.0  # the two one-game days are left out
    assert r["rating_spread"]["days"] == 20 and r["rating_spread"]["min"] > 0.19  # warm-up days are left out
    assert abs(r["shots_per_team_game"]["p01"] - np.quantile(np.linspace(20, 40, 100), 0.01)) < 1e-9


def test_drift_inputs_reads_the_live_files_and_the_stored_ranges(tmp_path):
    days = [f"2026-10-{d:02d}" for d in range(1, 8)]
    shots_file({d: [(30, 3, 30, 3)] * 5 for d in days}).to_csv(tmp_path / "game_shots.csv", index=False)
    xg_file(days).to_csv(tmp_path / "game_xg.csv", index=False)
    (tmp_path / "drift_ranges.json").write_text(json.dumps({"goal_rate": {"p01": 0.06, "p99": 0.13}}))
    daily, ranges = di.drift_inputs(tmp_path)
    assert len(daily) == 7 and ranges["goal_rate"]["p99"] == 0.13 and (daily["goal_rate"] == 0.1).all()


def test_the_stored_ranges_exist_for_all_three_numbers_and_make_sense():
    r = json.loads((Path(__file__).resolve().parent.parent / "live" / "drift_ranges.json").read_text())
    for m in di.METRICS:
        assert r[m]["p01"] < r[m]["median"] < r[m]["p99"] and r[m]["days"] > 300
    assert 0.07 < r["goal_rate"]["median"] < 0.12 and 25 < r["shots_per_team_game"]["median"] < 35
