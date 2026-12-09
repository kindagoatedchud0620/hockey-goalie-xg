"""W3-B2: the frozen feature test. Hand examples from docs/w3-feature-spec.md, and the poison test: garbage dated on or after a game's day
never changes that game's feature values."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import feature_test as ft
import game_xg_logit as gx

ARENAS = pd.DataFrame({"arena": ["Scotiabank", "Rogers", "C", "D", "E", "F"], "lat": [43.6435, 49.2778, 40.0, 41.0, 42.0, 39.0],
                       "lon": [-79.3791, -123.1089, -75.0, -80.0, -90.0, -100.0],
                       "tz": ["America/Toronto", "America/Vancouver", "America/New_York", "America/New_York", "America/Chicago", "America/Denver"]},
                      index=pd.Index([1, 2, 3, 4, 5, 6], name="team_id"))


def mk_games(rows):
    g = pd.DataFrame(rows, columns=["game_id", "season", "game_date", "home_id", "away_id"])
    g["home_goals"], g["away_goals"], g["end_type"], g["home_win"] = 3, 2, "REG", True
    return g


# ---------- hand examples ----------
def test_rest_and_load_hand_numbers():
    g = mk_games([("a", 2023, "2023-10-01", 1, 2), ("b", 2023, "2023-10-03", 1, 3), ("c", 2023, "2023-10-04", 1, 4), ("d", 2023, "2023-10-04", 3, 2)])
    r = ft.rest_and_load(g).set_index(g["game_id"])
    # game c: team 1 played Oct 3 (rest 0); team 4 first game ever (rest 3, capped 3): rest_diff = 0 - 3
    assert r.loc["c", "rest_diff"] == -3
    # team 1's games in [Sep 27, Oct 3]: a and b = 2; team 4: 0
    assert r.loc["c", "load_diff"] == 2
    # game b: team 1 rested 1 day (Oct 1 -> Oct 3), team 3 first game (3): 1 - 3
    assert r.loc["b", "rest_diff"] == -2


def test_travel_hand_example_toronto_to_vancouver():
    g = mk_games([("a", 2023, "2024-01-10", 2, 1)])  # Vancouver home, Toronto away; first game of the season for both
    t = ft.travel(g, ARENAS)
    assert 3.30 < t.loc["a", "km_diff"] < 3.45  # about 3,360 km from the away team's own arena
    assert t.loc["a", "tz_diff"] == 3  # three zones in January


def test_travel_cap_and_previous_site():
    g = mk_games([("a", 2023, "2024-01-10", 2, 1), ("b", 2023, "2024-01-12", 3, 1)])
    t = ft.travel(g, ARENAS)
    # game b: team 1 was in Vancouver (game a), now at team 3's arena (40N, 75W): about 3,500+ km from Vancouver, so capped at 4,000 only if above
    assert 0 < t.loc["b", "km_diff"] <= 4.0 and t.loc["b", "km_diff"] > 3.5


def test_arena_offset_hand_example():
    rows, i = [], 0
    for arena_team, wins in ((1, 120), (2, 96)):
        for k in range(200):
            rows.append((f"g{i}", 2024, "2024-11-01", arena_team, 3))
            i += 1
    g = mk_games(rows)
    g["home_win"] = [k % 200 < (120 if t == 1 else 96) for k, t in zip(range(len(g)), g["home_id"])]
    g["season"] = 2024
    test = mk_games([("t1", 2025, "2025-11-01", 1, 3), ("t2", 2025, "2025-11-01", 4, 3)])  # arena of team 4 has no earlier games
    test["home_win"] = True
    allg = pd.concat([g, test], ignore_index=True)
    off = ft.arena_offsets(allg, ARENAS.assign(arena=["X", "Y", "Z", "W", "V", "U"]), 2025)
    r_l = (120 + 96) / 400  # 0.54
    assert off["t1"] == pytest.approx(np.log(0.56 / 0.44), abs=1e-9)  # (120 + 400 x 0.54) / (200 + 400) = 0.56
    assert off["t2"] == pytest.approx(np.log(r_l / (1 - r_l)), abs=1e-9)  # no games: the league rate


def test_score_weights_hand_example():
    s = pd.DataFrame({"score_diff": [1, -1, 0, 2, -2], "xg": [0.45, 0.55, 0.3, 0.4, 0.6]})
    w = ft.score_weights(s)
    assert w[1] == pytest.approx(0.5 / 0.45) and w[-1] == pytest.approx(0.5 / 0.55) and w[0] == 1.0
    assert w[2] == pytest.approx(0.5 / 0.4)
    assert 0.45 * w[1] == pytest.approx(0.45 / 0.9)  # a 0.45 shot in state +1 counts 0.5 x 0.45 / 0.45 = 0.5 x ... see spec: weight 1.111


def test_goalie_form_hand_example():
    n = 1500
    shots = pd.DataFrame({"goalie_id": 7, "game_id": "a", "game_date": "2024-01-01", "xg": 147 / n, "is_goal": [True] * 135 + [False] * (n - 135)})
    form = ft.goalie_lookup(shots)
    assert form(7, "2024-01-02") == pytest.approx(12 / 4500 * 100)  # 12.0 more xG than goals over 1,500 shots, K = 3,000
    assert form(7, "2024-01-01") == 0.0  # same day does not count
    assert form(99, "2024-01-02") == 0.0  # unknown goalie


def test_special_teams_counts_only_power_play_xg_against_the_short_handed_team():
    g = mk_games([("a", 2023, "2023-10-01", 1, 2)])
    s = pd.DataFrame({"game_id": "a", "xg": [0.2, 0.3, 0.1], "shooter_skaters": [5, 5, 4], "defender_skaters": [4, 5, 5], "defending_team_id": [2, 2, 1]})
    pp = ft.pp_against(g, s)
    assert pp[("a", 2)] == pytest.approx(0.2) and pp[("a", 1)] == 0.0  # the 4-on-5 shot is not a power play


def test_opponent_adjustment_hand_example():
    tg = pd.DataFrame({"game_id": ["a", "a"], "season": 2023, "game_date": "2023-10-01", "team": [1, 2], "opp": [2, 1], "is_home": [True, False],
                       "xg_for": [3.0, 2.0], "xg_against": [2.0, 3.0], "rate_for": [2.9, 3.1], "rate_against": [3.0, 3.2], "league_mean": 3.0})
    a = ft.opp_adjusted_tg(tg).set_index("team")
    assert a.loc[1, "xg_for"] == pytest.approx(3.0 - (3.2 - 3.0))  # scored 3.0 against a leaky defence: 2.8
    assert a.loc[1, "xg_against"] == pytest.approx(2.0 - (3.1 - 3.0))


def test_starters_and_likely_starter_rules():
    shots = pd.DataFrame({"game_id": ["a"] * 4, "defending_team_id": 1, "goalie_id": [10, 10, 11, 11], "is_goal": False, "period": [1, 1, 2, 3], "game_seconds": [5, 6, 7, 8]})
    # tie in shots faced: the goalie with the first shot starts
    assert ft.starters_table(shots)["goalie"].iloc[0] == 10
    seq = [20, 21, 21, 20, 21]  # last 10 starts of team 1, oldest first
    games = mk_games([(f"g{i}", 2023, f"2023-10-{i + 1:02d}", 1, 2) for i in range(len(seq) + 1)])
    st = pd.DataFrame({"game_id": games["game_id"][:-1], "team": 1, "goalie": seq})
    rest = pd.Series(3, index=pd.MultiIndex.from_product([games["game_id"], [1, 2]]))
    ls = ft.likely_starters(games, st, rest)
    assert ls.loc["g5", "home_goalie"] == 21  # 3 starts vs 2
    rest[("g5", 1)] = 0  # back-to-back and 21 started yesterday: the other goalie
    assert ft.likely_starters(games, st, rest).loc["g5", "home_goalie"] == 20
    tie = ft.likely_starters(games.iloc[:3], st.iloc[:2], rest).loc["g2", "home_goalie"]
    assert tie == 21  # 20 and 21 one start each: the most recent starter


# ---------- poison test ----------
def fake(seed=0):
    rng = np.random.default_rng(seed)
    games, shots = [], []
    gid = 0
    for season, base in ((2023, "2023-10-01"), (2024, "2024-10-01")):
        for day in range(50):
            date = str((pd.Timestamp(base) + pd.Timedelta(days=day * 2)).date())
            teams = rng.permutation([1, 2, 3, 4, 5, 6])
            for k in range(3):
                h, a = int(teams[2 * k]), int(teams[2 * k + 1])
                gid += 1
                hg, ag = int(rng.poisson(3)), int(rng.poisson(3))
                games.append((f"{season}02{gid:04d}", season, date, h, a, hg, ag, "REG", hg > ag))
                for team, opp in ((h, a), (a, h)):
                    for _ in range(25):
                        shots.append({"game_id": f"{season}02{gid:04d}", "season": season, "game_date": date, "period": int(rng.integers(1, 4)), "game_seconds": int(rng.integers(0, 1200)),
                                      "is_goal": bool(rng.random() < 0.09), "shooter_skaters": int(rng.choice([5, 5, 5, 4])), "defender_skaters": int(rng.choice([5, 5, 5, 4])),
                                      "score_diff": int(rng.integers(-3, 4)), "shooting_team_id": team, "defending_team_id": opp,
                                      "goalie_id": int(opp * 10 + (rng.random() < 0.7)), "xg": float(rng.uniform(0.02, 0.2))})
    g = pd.DataFrame(games, columns=["game_id", "season", "game_date", "home_id", "away_id", "home_goals", "away_goals", "end_type", "home_win"])
    return g.sort_values(["game_date", "game_id"]).reset_index(drop=True), pd.DataFrame(shots)


def all_features(games, shots, season, d):
    """Every feature value for the games of `season`, computed from the tables as given."""
    gm = games[games["season"] == season]
    xg_against = shots.groupby(["game_id", "defending_team_id"])["xg"].sum().reindex(ft._full_index(gm)).fillna(0.0)
    tg = gx.add_ratings(gx.team_games(gm, xg_against), ft.W, ft.K)
    rl = ft.rest_and_load(games)
    w = ft.score_weights(shots[shots["season"] == season - 1])
    out = pd.concat([rl, ft.travel(games, ARENAS), ft.special_teams(gm, shots).to_frame(),
                     ft.score_adjusted(gm, shots, w).add_prefix("sa_"), ft.opponent_adjusted(gm, tg).add_prefix("oa_"),
                     ft.goalie_diff(games, shots, rl.attrs["team_rest"]).to_frame(),
                     ft.arena_offsets(games, ARENAS, season).rename("arena").to_frame()], axis=1)
    return out.loc[games.loc[games["game_date"] == d, "game_id"]].dropna(how="all")


def poison(games, shots, d, seed=5):
    rng = np.random.default_rng(seed)
    g = games[games["game_date"] <= d].copy()  # games after d do not exist (schedule dates before d are kept)
    late = g["game_date"] >= d
    g.loc[late, "home_goals"], g.loc[late, "away_goals"] = rng.integers(0, 9, late.sum()), rng.integers(0, 9, late.sum())
    g.loc[late, "home_win"] = rng.random(late.sum()) < 0.5
    g.loc[late, "end_type"] = "OT"
    s = shots[shots["game_date"] <= d].copy()
    m = s["game_date"] >= d
    n = int(m.sum())
    s.loc[m, "xg"] = rng.uniform(0.0, 0.9, n)
    s.loc[m, "is_goal"] = rng.random(n) < 0.5
    s.loc[m, "score_diff"] = rng.integers(-2, 3, n)
    s.loc[m, "shooter_skaters"], s.loc[m, "defender_skaters"] = rng.integers(3, 6, n), rng.integers(3, 6, n)
    s.loc[m, "goalie_id"] = rng.integers(10, 70, n)
    return g, s


@pytest.mark.parametrize("d", ["2024-11-20", "2024-12-30"])
def test_poison_future_never_changes_a_feature(d):
    games, shots = fake()
    real = all_features(games, shots, 2024, d)
    pg, ps = poison(games, shots, d)
    bad = all_features(pg, ps, 2024, d)
    assert len(real) and real.shape == bad.shape
    pd.testing.assert_frame_equal(real, bad, check_exact=False, rtol=0, atol=1e-12)


def test_poison_actually_changes_something():
    """Guard against a vacuous poison: garbage dated EARLIER than the game's day DOES move its features (so the test above can fail)."""
    games, shots = fake()
    d = "2024-12-30"
    real = all_features(games, shots, 2024, d)
    pg, ps = poison(games, shots, "2024-12-02")
    pg, ps = pg.copy(), ps.copy()
    pg = pd.concat([pg, games[games["game_date"] > "2024-12-02"].assign(home_goals=0)])  # keep the later games so the shapes match
    ps = pd.concat([ps, shots[shots["game_date"] > "2024-12-02"]])
    other = all_features(pg.sort_values(["game_date", "game_id"]).reset_index(drop=True), ps, 2024, d)
    assert real.shape == other.shape and not np.allclose(real.fillna(0).to_numpy(), other.fillna(0).to_numpy())


# ---------- the run itself ----------
def test_run_refuses_a_second_time(tmp_path, monkeypatch):
    g = tmp_path / "done.txt"
    g.write_text("ran")
    monkeypatch.setattr(ft, "GUARD", g)
    with pytest.raises(SystemExit):
        ft.main(["--run"])


def test_paired_range_hand_case_and_seed():
    base = pd.DataFrame({"p": [0.5, 0.5, 0.5, 0.5], "y": [1, 0, 1, 0]})
    better = base.assign(p=[0.6, 0.4, 0.6, 0.4])
    g, lo, hi = ft.paired_range(base, better)
    assert g == pytest.approx(np.log(0.6 / 0.5))  # every game gains log(0.6/0.5)
    assert lo == pytest.approx(g) and hi == pytest.approx(g)
    assert ft.paired_range(base, better) == (g, lo, hi)


def test_module_reads_no_market_or_prediction_file():
    src = Path(ft.__file__).read_text().lower()
    for word in ("market", "predictions.csv", "model_2026", "results.csv"):
        assert word not in src
