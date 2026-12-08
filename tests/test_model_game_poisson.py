import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import game_poisson as gp


def g(rows):
    return pd.DataFrame(rows, columns=["home_goals", "away_goals", "end_type", "home_win"])


def test_regulation_goals_ot_and_so_become_ties():
    d = g([(3, 2, "REG", True), (3, 2, "OT", True), (2, 3, "OT", False), (4, 3, "SO", True), (1, 2, "SO", False)])
    r = gp.regulation_goals(d)
    assert list(zip(r.reg_home, r.reg_away)) == [(3, 2), (2, 2), (2, 2), (3, 3), (1, 1)]


def test_win_probability_known_cases():
    one = np.ones((5, 1))
    assert abs(gp.win_probability(2.5 * one, 2.5 * one, 0.5)[0] - 0.5) < 1e-9        # equal teams, fair OT: a coin flip
    from scipy.stats import poisson
    tie = sum(poisson.pmf(i, 2.5) ** 2 for i in range(40))
    assert abs(gp.win_probability(2.5 * one, 2.5 * one, 0.6)[0] - (0.5 * (1 - tie) + 0.6 * tie)) < 1e-7  # equal teams: tie goes by OT rate
    assert gp.win_probability(8.0 * one, 0.3 * one, 0.5)[0] > 0.99                    # far stronger team
    # tie-free check against a direct sum for one game
    from scipy.stats import poisson
    lh, la = 3.1, 2.4
    direct = sum(poisson.pmf(i, lh) * poisson.pmf(j, la) for i in range(40) for j in range(40) if i > j)
    tie = sum(poisson.pmf(i, lh) * poisson.pmf(i, la) for i in range(40))
    got = gp.win_probability(lh * one, la * one, 0.55)[0]
    assert abs(got - (direct + tie * 0.55)) < 1e-7


def fake_games():
    rng = np.random.default_rng(0)
    rows = []
    for season, start in ((2023, "2023-10-10"), (2024, "2024-10-04")):
        for d in range(60):
            date = (pd.Timestamp(start) + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
            t = rng.permutation(8)
            for i in range(0, 8, 2):
                rows.append(dict(game_id=f"{season}{d:02d}{i}", season=season, game_date=date, home_id=int(t[i]), away_id=int(t[i + 1]),
                                 home_goals=int(rng.poisson(3)), away_goals=int(rng.poisson(2.7)), end_type="REG", home_win=True))
    return pd.DataFrame(rows)


def test_training_window_stops_before_window_start():
    games = fake_games()
    games["home_win"] = games["home_goals"] > games["away_goals"]
    for start, w in gp.windows(games):
        train = gp.past_games(games, start)
        assert pd.to_datetime(train["game_date"]).max() < start
        assert (pd.to_datetime(w["game_date"]) >= start).all()
        assert train["season"].min() >= 2023


def test_fit_recovers_a_strong_attack():
    games = fake_games()
    # team 0 scores a lot at home and away
    games.loc[games.home_id == 0, "home_goals"] += 3
    games.loc[games.away_id == 0, "away_goals"] += 3
    games["home_win"] = games["home_goals"] > games["away_goals"]
    games["end_type"] = "REG"
    games = gp.regulation_goals(games)
    idx = {t: i for i, t in enumerate(range(8))}
    idata = gp.fit(games, idx, chains=2, tune=300, draws=300)
    att = (idata.posterior["sigma_att"] * idata.posterior["att_raw"]).mean(("chain", "draw")).to_numpy()
    assert att.argmax() == 0 and att[0] > 0.2
    p = gp.predict(idata, games.head(50), idx, 0.5)
    assert ((p > 0) & (p < 1)).all()


def test_source_guards():
    src = Path("src/game_poisson.py").read_text().lower()
    assert "load_final_test_only" not in src and "odds" not in src and "2025" not in src


def test_d52_rule():
    import run_games as r
    names = ["elo", "xg", "pois"]
    assert r.choose([0.6730, 0.6700, 0.6690], names)[0] == 1        # xG beats Elo by 0.003; Poisson only 0.001 more
    assert r.choose([0.6730, 0.6700, 0.6670], names)[0] == 2        # Poisson beats xG by 0.003
    assert r.choose([0.6730, 0.6720, 0.6715], names)[0] == 0        # nobody gains 0.002 over the current pick
    assert r.choose([0.6730, 0.6725, 0.6700], names)[0] == 2        # Poisson beats the current pick (Elo) by 0.003
    assert r.choose([0.6700, 0.6800, 0.6900], names)[0] == 0


def test_run_games_never_loads_held_out_results():
    src = Path("src/run_games.py").read_text().lower()
    assert "load_final_test_only" not in src and "odds" not in src and "2025" not in src
