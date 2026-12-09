"""W3-B4: in-game win curves, post-game chart data, goalie-pull optimizer. Hand-worked numbers."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import ingame as ig

FLAT = {"rates": {"home": [0.05] * 60, "away": [0.05] * 60}, "p_home_ot": 0.6}  # 3 goals a game per side, constant


def test_remaining_mean_hand_numbers():
    r = [0.05] * 60
    assert ig.remaining_mean(r, 3600) == pytest.approx(3.0)
    assert ig.remaining_mean(r, 1800) == pytest.approx(1.5)
    assert ig.remaining_mean(r, 30) == pytest.approx(0.025)  # half a minute left, half of 0.05
    assert ig.remaining_mean(r, 0) == pytest.approx(0.0)


def test_win_prob_end_cases():
    assert ig.win_prob([1], 0, FLAT)[0] == pytest.approx(1.0, abs=1e-9)
    assert ig.win_prob([-1], 0, FLAT)[0] == pytest.approx(0.0, abs=1e-9)
    assert ig.win_prob([0], 0, FLAT)[0] == pytest.approx(0.6)  # tied at the end: the home OT/shootout rate


def test_win_prob_hand_number_one_minute_left():
    mu = 0.05
    p = ig.win_prob([0], 60, FLAT)[0]
    # both sides ~ Poisson(0.05): home wins in regulation if home scores more; tie (incl. 0-0) goes to OT with 0.6
    k = np.arange(0, 20)
    ph = poisson.pmf(k, mu)
    p_hw = sum(ph[i] * ph[:i].sum() for i in range(20))
    p_tie = (ph * ph).sum()
    assert p == pytest.approx(p_hw + 0.6 * p_tie, abs=1e-9)


def test_win_prob_is_monotone_and_symmetric():
    leads = np.arange(-3, 4)
    p = ig.win_prob(leads, np.full(len(leads), 1200), FLAT)
    assert np.all(np.diff(p) > 0)
    sym = {"rates": FLAT["rates"], "p_home_ot": 0.5}
    q = ig.win_prob([2, -2], [900, 900], sym)
    assert q[0] + q[1] == pytest.approx(1.0, abs=1e-9)


def test_fit_rates_and_ot():
    games = pd.DataFrame({"game_id": ["a", "b"], "home_id": [1, 1]})
    goals = pd.DataFrame({"game_id": ["a", "a", "b", "b"], "team_id": [1, 2, 2, 1], "seconds_elapsed": [65, 3599, 10, 3650]})  # 3650 = overtime: ignored
    r = ig.fit_rates(goals, games)
    assert r["home"][1] == 0.5 and r["away"][59] == 0.5 and r["away"][0] == 0.5 and sum(r["home"]) == 0.5
    sbm = pd.DataFrame({"minute": [60, 60, 60], "home_goals": [2, 1, 3], "away_goals": [2, 1, 2], "home_win": [True, False, True]})
    assert ig.fit_ot(sbm) == 0.5  # two tied games, one home win


def test_table_counts_and_clip():
    sbm = pd.DataFrame({"minute": [10, 10, 10], "home_goals": [5, 1, 1], "away_goals": [0, 0, 0], "home_win": [True, False, True]})
    t = ig.fit_table(sbm).set_index(["minute", "lead"])
    assert t.loc[(10, 1), "wins"] == 1 and t.loc[(10, 1), "games"] == 2 and t.loc[(10, 1), "p_home"] == pytest.approx(2 / 4)  # (1 + 1) / (2 + 2)
    assert (10, 4) in t.index  # a lead of 5 is clipped to 4
    assert ig.table_prob([5], [10], ig.fit_table(sbm))[0] == pytest.approx(2 / 3)


def _goals():
    return pd.DataFrame({"period": [1, 3], "seconds_elapsed": [300, 3500], "team_id": [1, 2], "home_score": [1, 1], "away_score": [0, 1]})


def test_chart_data_points_and_final_goal():
    c = ig.chart_data(_goals(), home_id=1, final_home_win=True, params=FLAT)
    pts = c["points"]
    after = [p for p in pts if p["event"] == "home goal"][0]
    before = [p for p in pts if p["sec"] == 300 and p["event"] is None][-1]
    assert (before["home"], before["away"]) == (0, 0) and (after["home"], after["away"]) == (1, 0)
    assert after["p_home"] > before["p_home"]
    assert c["biggest_swing"]["sec"] in (300, 3500) and c["biggest_swing"]["swing"] > 0
    assert pts[0]["sec"] == 0 and pts[0]["p_home"] == pytest.approx(ig.win_prob([0], 3600, FLAT)[0])


def test_chart_never_reads_later_goals():
    """Poison: a goal added after second s changes nothing at or before s."""
    a = ig.chart_data(_goals().iloc[:1], 1, True, FLAT)["points"]
    b = ig.chart_data(_goals(), 1, True, FLAT)["points"]
    early = lambda pts: [(p["sec"], p["home"], p["away"], round(p["p_home"], 12)) for p in pts if p["sec"] < 3500]
    assert early(a) == early(b)


def test_overtime_goal_ends_the_chart():
    g = pd.DataFrame({"period": [4], "seconds_elapsed": [3700], "team_id": [2], "home_score": [0], "away_score": [1]})
    c = ig.chart_data(g, 1, False, FLAT)
    assert c["points"][-1]["sec"] == 3700 and c["points"][-1]["p_home"] == 0.0
    assert all(p["sec"] <= 3700 for p in c["points"])
    mid = [p for p in c["points"] if p["sec"] == 3600][0]
    assert mid["p_home"] == pytest.approx(0.6)  # overtime before the goal: the home OT rate


def test_pull_outcome_hand_number():
    rates = {"normal_per_sec": 0.0, "goals_for_per_sec": 0.01, "goals_against_per_sec": 0.0}
    o = ig.pull_outcome(1, 100, rates)  # trailing by 1, pulled for 100 s, scores at 0.01/s, never concedes
    mu = 1.0
    assert o["p_win_reg"] == pytest.approx(1 - poisson.cdf(1, mu))
    assert o["p_tie"] == pytest.approx(poisson.pmf(1, mu))
    assert o["exp_points"] == pytest.approx(2 * o["p_win_reg"] + 1.5 * o["p_tie"])


def test_best_pull_follows_the_rates():
    good = {"normal_per_sec": 0.0007, "goals_for_per_sec": 0.01, "goals_against_per_sec": 0.0001}   # pulling is cheap and pays
    bad = {"normal_per_sec": 0.0007, "goals_for_per_sec": 0.0007, "goals_against_per_sec": 0.02}    # pulling only loses
    assert ig.best_pull(ig.pull_table(good)).query("deficit == 1")["best_pull_at_sec_left"].iloc[0] == 600
    assert ig.best_pull(ig.pull_table(bad)).query("deficit == 1")["best_pull_at_sec_left"].iloc[0] == 0
    # never pulling is pull_at = 0 and equals the no-pull state
    assert ig.pull_outcome(1, 0, bad)["p_tie_or_win"] == pytest.approx(ig.pull_outcome(1, 0, good)["p_tie_or_win"])


def test_pull_rates_use_only_late_trailing_period_3_spells():
    sp = pd.DataFrame({"game_id": ["a", "a", "a", "a"], "period": [3, 3, 3, 2], "pulled_diff": [-1, -1, 1, -1], "start_sec": [3400, 2999, 3400, 3400],
                       "end_sec": [3500, 3100, 3450, 3450], "goals_for": [1, 0, 5, 9], "goals_against": [0, 1, 5, 9]})
    r = ig.pull_rates(sp, pd.DataFrame(columns=["game_id", "seconds_elapsed", "empty_net"]), pd.DataFrame({"game_id": ["a"]}))
    assert r["spells"] == 1 and r["empty_net_seconds"] == 100 and r["goals_for_per_sec"] == 0.01  # only the first spell qualifies (the second began before the last 10 minutes, the third is not trailing, the fourth is period 2)


def test_normal_by_deficit_hand_case():
    sbm = pd.DataFrame({"game_id": ["a", "a"], "minute": [50, 51], "home_goals": [0, 0], "away_goals": [1, 1]})
    games = pd.DataFrame({"game_id": ["a"], "home_id": [1], "away_id": [2]})
    goals = pd.DataFrame({"game_id": ["a"], "team_id": [1], "seconds_elapsed": [3010], "empty_net": [0]})  # the trailing home team scores in minute 50
    nb = ig.normal_by_deficit(sbm, goals, games)
    assert nb[1] == (pytest.approx(1 / 120), 0.0)


def test_module_touches_no_prediction_or_market_file():
    src = Path(ig.__file__).read_text().lower()
    for word in ("market", "predictions.csv", "model_2026", "live/"):
        assert word not in src


@pytest.mark.skipif(not (ig.PROC / "goals.parquet").exists(), reason="in-game tables not built")
def test_real_chart_ends_on_the_final_score():
    goals, sbm, spells, games = ig.load_tables()
    params = ig.fit_all(ig.TRAIN, goals, sbm, games)
    gid = str(games["game_id"].iloc[5])
    row = games[games["game_id"] == gid].iloc[0]
    g = goals[goals["game_id"] == gid]
    c = ig.chart_data(g, int(row["home_id"]), bool(row["home_win"]), params)
    last = c["points"][-1]
    assert (last["home"], last["away"]) == (int(g["home_score"].iloc[-1]), int(g["away_score"].iloc[-1]))
