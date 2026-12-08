import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import v5_walkforward as v


def fake(tmp_path, seed=0, flip_after=None):
    rng = np.random.default_rng(seed)
    leak = rng.normal(0, 0.7, 8)
    rows = []
    for season in (2023, 2024, 2025):
        for d in range(40):
            date = (pd.Timestamp(f"{season}-10-05") + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
            t = rng.permutation(8)
            for i in range(0, 8, 2):
                h, a = int(rng.poisson(max(0.3, 2.9 + leak[t[i + 1]]))), int(rng.poisson(max(0.3, 2.7 + leak[t[i]])))
                if h == a:
                    h += 1
                rows.append(dict(game_id=f"{season}{d:03d}{i}", season=season, game_date=date, home_id=int(t[i]), away_id=int(t[i + 1]),
                                 home_goals=h, away_goals=a, end_type="REG", home_win=h > a))
    games = pd.DataFrame(rows)
    xg = pd.DataFrame([dict(game_id=r.game_id, season=r.season, defending_team_id=t, p_boost_cal=float(max(0.3, 2.8 + leak[t] + rng.normal(0, 0.3))))
                       for r in games.itertuples() for t in (r.home_id, r.away_id)])
    if flip_after:  # rewrite the future: every result and xG from this season on
        late = games["season"] >= flip_after
        games.loc[late, "home_win"] = ~games.loc[late, "home_win"]
        xg.loc[xg["season"] >= flip_after, "p_boost_cal"] = 9.0
    games.to_parquet(tmp_path / f"g{flip_after}.parquet"); xg.to_parquet(tmp_path / f"x{flip_after}.parquet")
    return tmp_path / f"g{flip_after}.parquet", tmp_path / f"x{flip_after}.parquet"


def test_walk_forward_covers_both_seasons_once(tmp_path):
    g, x = fake(tmp_path)
    ctx = v.load_context(g, x)
    wf = v.walk_forward(ctx)
    games = pd.read_parquet(g)
    assert set(wf["season"]) == {2024, 2025} and wf.index.is_unique
    assert set(wf.index) == set(games[games["season"].isin([2024, 2025])]["game_id"])
    assert wf["p"].between(0, 1).all()
    for s, rate in wf.groupby("season")["base"].first().items():  # baseline = the fit season's home-win rate
        assert np.isclose(rate, games[games["season"] == s - 1]["home_win"].mean())


def test_nothing_from_the_future_moves_a_prediction(tmp_path):
    g1, x1 = fake(tmp_path)
    g2, x2 = fake(tmp_path, flip_after=2025)  # 2025 results and xG rewritten
    a = v.walk_forward(v.load_context(g1, x1), seasons=(2024,))
    b = v.walk_forward(v.load_context(g2, x2), seasons=(2024,))
    pd.testing.assert_series_equal(a["p"], b["p"])  # 2024 is predicted from 2023 only


def test_fit_season_is_the_single_season_before(tmp_path):
    g, x = fake(tmp_path)
    ctx = v.load_context(g, x)
    g2, x2 = fake(tmp_path, flip_after=2024)  # 2025 is fitted on 2024, so rewriting 2024 must change it
    ctx2 = v.load_context(g2, x2)
    assert not np.allclose(v.plain_predict(ctx, 2025), v.plain_predict(ctx2, 2025))


def test_score_pools_and_source_guards():
    df = pd.DataFrame({"season": [2024] * 200 + [2025] * 200, "p": np.r_[np.full(200, .6), np.full(200, .4)],
                       "y": np.r_[np.tile([1, 1, 1, 0, 0], 40), np.tile([0, 0, 0, 1, 1], 40)], "base": 0.5})
    t = v.table(df)
    assert list(t["scope"]) == ["pooled", "2024-25", "2025-26"] and t.iloc[0]["games"] == 400
    src = Path("src/v5_walkforward.py").read_text().lower()
    assert "odds" not in src and "load_final" not in src
