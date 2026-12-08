import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import game_xg_logit as g


def fake(n_days=30, teams=6, seed=0):
    """Round-robin-ish fake season: each day every team plays once. Returns games and the long team-game table."""
    rng = np.random.default_rng(seed)
    rows, gid = [], 0
    for d in range(n_days):
        order = rng.permutation(teams)
        for i in range(0, teams, 2):
            gid += 1
            rows.append(dict(game_id=f"g{gid:04d}", season=2024, game_date=f"2025-01-{d + 1:02d}",
                             home_id=int(order[i]), away_id=int(order[i + 1]), home_win=bool(rng.random() < 0.55)))
    games = pd.DataFrame(rows)
    xg = pd.Series(rng.uniform(1, 4, 2 * len(games)),
                   index=pd.MultiIndex.from_tuples([(r.game_id, t) for r in games.itertuples() for t in (r.home_id, r.away_id)]))
    return games, g.team_games(games, xg), xg


def feats(games, tg, W=10, K=10):
    return g.features(games, g.add_ratings(tg, W, K))


def test_nothing_from_today_or_later_moves_earlier_features():
    games, tg, xg = fake()
    base = feats(games, tg)
    cut = "2025-01-15"
    tg2, games2 = tg.copy(), games.copy()
    late = tg2["game_date"] >= cut
    tg2.loc[late, ["xg_for", "xg_against"]] = 99.0                  # change every xG from the cut date on
    games2.loc[games2["game_date"] >= cut, "home_win"] = ~games2["home_win"]  # and every later result
    after = feats(games2, tg2)
    early = games.loc[games["game_date"] <= cut, "game_id"]          # includes the cut date itself: strictly-earlier rule
    pd.testing.assert_frame_equal(base.loc[early], after.loc[early])
    assert not base.drop(early).equals(after.drop(early))             # the change was real


def test_same_day_games_are_not_used():
    games, tg, _ = fake()
    day = "2025-01-10"
    tg2 = tg.copy(); tg2.loc[tg2["game_date"] == day, "xg_for"] = 50.0
    a, b = feats(games, tg), feats(games, tg2)
    same_day = games.loc[games["game_date"] == day, "game_id"]
    pd.testing.assert_frame_equal(a.loc[same_day], b.loc[same_day])


def test_features_do_not_read_results():
    games, tg, _ = fake()
    flipped = games.assign(home_win=~games["home_win"])
    pd.testing.assert_frame_equal(feats(games, tg), feats(flipped, tg))


def test_window_and_shrinkage():
    games, tg, _ = fake()
    r1 = g.add_ratings(tg, 1, 1e-9)                                   # W=1, almost no pull: rating = last game only
    t = tg.sort_values(["team", "game_date"]); first_team = t["team"].iloc[0]
    ts = r1[r1["team"] == first_team].sort_values("game_date")
    assert np.isclose(ts["rate_for"].iloc[3], ts["xg_for"].iloc[2], atol=1e-6)
    rk = g.add_ratings(tg, 10, 1e9)                                   # huge K: everyone equals the league mean
    assert np.allclose(rk["rate_for"], rk["league_mean"], atol=1e-5)
    first_day = tg["game_date"].min()
    assert (r1.loc[r1["game_date"] == first_day, "rate_for"] == 0).all()   # opening day: no history, neutral


def test_no_held_out_rows_are_read(tmp_path):
    p = tmp_path / "oos.parquet"
    pd.DataFrame({"game_id": ["a", "b"], "season": [2024, 2025], "defending_team_id": [1, 1],
                  "p_boost_cal": [0.1, 0.9]}).to_parquet(p)
    x = g.load_xg(p)
    assert list(x.index.get_level_values(0)) == ["a"]


def test_source_has_no_held_out_text():
    src = Path("src/game_xg_logit.py").read_text().lower()
    assert "load_final_test_only" not in src and "odds" not in src
