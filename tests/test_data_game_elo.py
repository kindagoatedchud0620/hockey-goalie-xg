"""Elo rung on tiny fake seasons: updates, conservation, reversion, and no time travel."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from game_elo import START, run_elo  # noqa: E402


def games(rows):
    """rows: (season, date, home_id, away_id, home_win). game_id is a running number."""
    return pd.DataFrame([(f"g{i:03d}", s, d, h, a, w) for i, (s, d, h, a, w) in enumerate(rows)],
                        columns=["game_id", "season", "game_date", "home_id", "away_id", "home_win"])


def season(season_no, results, teams=(1, 2, 3, 4)):
    """Round robin style: each date, 1v2 and 3v4 then 1v3 and 2v4 ... `results` cycles home_win."""
    rows, k = [], 0
    pairs = [((1, 2), (3, 4)), ((1, 3), (2, 4)), ((1, 4), (2, 3)), ((2, 1), (4, 3))]
    for day in range(8):
        for h, a in pairs[day % 4]:
            rows.append((season_no, f"{2020 + season_no % 100}-01-{day + 1:02d}", h, a, results[k % len(results)]))
            k += 1
    return rows


def test_equal_teams_without_home_bonus_start_at_one_half():
    p, _ = run_elo(games([(1, "2024-01-01", 1, 2, True)]), K=10, HOME=0, REVERT=0.3)
    assert p[0] == 0.5


def test_home_bonus_lifts_the_home_prediction():
    p, _ = run_elo(games([(1, "2024-01-01", 1, 2, True)]), K=10, HOME=40, REVERT=0.3)
    assert p[0] > 0.5


def test_a_home_win_raises_the_home_rating_and_lowers_the_away_rating():
    _, r = run_elo(games([(1, "2024-01-01", 1, 2, True)]), K=10, HOME=0, REVERT=0.0)
    assert r[1] == START + 5 and r[2] == START - 5  # K x (1 - 0.5)


def test_an_away_win_does_the_opposite():
    _, r = run_elo(games([(1, "2024-01-01", 1, 2, False)]), K=10, HOME=0, REVERT=0.0)
    assert r[1] < START < r[2]


def test_rating_total_never_changes_inside_a_season():
    _, r = run_elo(games(season(1, [True, False, True, True, False])), K=12, HOME=25, REVERT=0.4)
    assert np.isclose(sum(r.values()), 4 * START)


def test_new_season_moves_ratings_back_toward_1500_by_the_revert_share():
    first = games([(1, "2024-01-01", 1, 2, True)])
    _, r1 = run_elo(first, K=10, HOME=0, REVERT=0.0)  # team 1 ends at 1505
    nxt = games([(1, "2024-01-01", 1, 2, True), (2, "2024-10-01", 1, 3, True)])
    p, _ = run_elo(nxt, K=10, HOME=0, REVERT=0.4)
    expected_r1 = r1[1] + 0.4 * (START - r1[1])  # 1503
    assert np.isclose(p[1], 1 / (1 + 10 ** (-(expected_r1 - START) / 400)))


def test_changing_a_later_result_never_moves_an_earlier_prediction():
    base = games(season(1, [True, False, True]) + season(2, [False, True, True]))
    p, _ = run_elo(base, K=16, HOME=20, REVERT=0.4)
    changed = base.copy()
    late = changed["game_date"] >= "2022-01-05"
    changed.loc[late, "home_win"] = ~changed.loc[late, "home_win"]
    p2, _ = run_elo(changed, K=16, HOME=20, REVERT=0.4)
    before = (base.sort_values(["game_date", "game_id"])["game_date"] < "2022-01-05").to_numpy()
    assert np.array_equal(p[before], p2[before]) and not np.array_equal(p, p2)


def test_row_order_of_the_input_does_not_matter():
    base = games(season(1, [True, False, True, True]))
    p, _ = run_elo(base, K=16, HOME=20, REVERT=0.4)
    p2, _ = run_elo(base.sample(frac=1, random_state=3), K=16, HOME=20, REVERT=0.4)
    assert np.array_equal(p, p2)  # both come back in (date, game_id) order
