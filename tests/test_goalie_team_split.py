"""Team split (D43) on fake leagues where the answers are known."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from team_split import build_split, leafs_rows  # noqa: E402


def league(goals, shots=None, p=0.1, season=2024):
    """One row per shot. goals[i] goals for team i; shots[i] shots faced (default 100 each)."""
    shots = shots or [100] * len(goals)
    rows = []
    for team, (g, n) in enumerate(zip(goals, shots), start=1):
        p_team = p[team - 1] if isinstance(p, list) else p
        rows += [(season, team, i < g, p_team) for i in range(n)]
    return pd.DataFrame(rows, columns=["season", "defending_team_id", "is_goal", "p_boost_cal"])


def test_pieces_add_up_on_a_messy_league():
    rng = np.random.default_rng(0)
    goals = rng.integers(5, 25, 8).tolist()
    shots = rng.integers(80, 160, 8).tolist()
    t = build_split(league(goals, shots, p=rng.uniform(0.05, 0.2, 8).tolist()))
    assert np.allclose(t.volume + t.quality + t.goalie, t.total, atol=1e-9)
    assert abs(t.total.sum()) < 1e-9 and abs(t.goalie.sum()) < 1e-9  # the league averages to zero


def test_a_team_exactly_at_league_average_gets_all_zeros():
    t = build_split(league([10, 10, 10]))  # three identical teams: each one is the average
    assert np.allclose(t[["volume", "quality", "goalie", "total"]].to_numpy(), 0)


def test_extra_goals_only_move_the_goalie_piece():
    k = 32
    t = build_split(league([15] + [10] * (k - 1))).set_index("team_id")
    odd = t.loc[1]
    assert abs(odd.volume) < 1e-9 and abs(odd.quality) < 1e-9  # average shots, average quality
    # +5 goals, but the league average moves a little because this team is part of it: 5 x 31/32
    assert np.isclose(odd.goalie, 5 * (k - 1) / k) and np.isclose(odd.total, odd.goalie)
    assert np.allclose(t.drop(1).goalie, -5 / k)


def test_more_shots_move_only_volume_and_harder_shots_only_quality():
    more = build_split(league([10, 10, 10, 20], shots=[100, 100, 100, 200])).set_index("team_id").loc[4]
    assert more.volume > 0 and abs(more.quality) < 1e-9 and abs(more.goalie) < 1e-9  # 2x shots, same rate
    hard = build_split(league([10, 10, 10, 20], p=[0.1, 0.1, 0.1, 0.2])).set_index("team_id").loc[4]
    assert abs(hard.volume) < 1e-9 and hard.quality > 0 and abs(hard.goalie) < 1e-9  # harder shots, scored as predicted


def test_rank_one_is_fewest_goals_added_and_luck_range_brackets_the_goalie_piece():
    t = build_split(league([5, 10, 15])).set_index("team_id")
    assert t.rank_total.to_dict() == {1: 1, 2: 2, 3: 3}
    assert ((t.goalie_low < t.goalie) & (t.goalie < t.goalie_high)).all()


def test_leafs_three_season_total_adds_the_seasons():
    frames = [league([10] * 9 + [14], season=s) for s in (2023, 2024, 2025)]  # team 10 has the extra goals
    t = build_split(pd.concat(frames))
    lf = leafs_rows(t)
    assert len(lf) == 4 and lf.iloc[-1].season.endswith("total")
    assert np.isclose(lf.iloc[-1].goalie, t[t.team_id == 10].goalie.sum())
    seasons = lf.iloc[:3]
    half = np.sqrt((((seasons.goalie_high - seasons.goalie_low) / 2) ** 2).sum())
    assert np.isclose((lf.iloc[-1].goalie_high - lf.iloc[-1].goalie_low) / 2, half)
