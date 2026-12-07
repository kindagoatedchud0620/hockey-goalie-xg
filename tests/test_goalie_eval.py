"""Goalie evaluator checks on fake shots where the true goalie skill is known."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from goalie_eval import build_goalie_season, shrink  # noqa: E402

CONTRACT_3 = ["goalie_id", "season", "team", "shots_faced", "goals_against",
              "expected_goals_against", "gsax_raw", "gsax_shrunk", "interval_low",
              "interval_high", "league_rank"]


def fake_preds(skill, shots, seed=0, season=2024):
    """skill[i] = true drop in goal probability per shot for goalie i."""
    rng = np.random.default_rng(seed)
    rows = []
    for gid, (sk, n) in enumerate(zip(skill, shots)):
        p = rng.uniform(0.02, 0.25, n)
        goal = rng.random(n) < np.clip(p - sk, 0.001, 1)
        rows.append(pd.DataFrame({"goalie_id": gid, "season": season, "defending_team_id": 10,
                                  "is_goal": goal, "p_boost_cal": p}))
    return pd.concat(rows, ignore_index=True)


def test_output_has_exactly_the_contract_columns():
    out = build_goalie_season(fake_preds([0, 0], [600, 600]))
    assert list(out.columns[:11]) == CONTRACT_3


def test_gsax_raw_is_expected_minus_actual():
    out = build_goalie_season(fake_preds([0.01], [800]))
    r = out.iloc[0]
    assert np.isclose(r.gsax_raw, r.expected_goals_against - r.goals_against)


def test_fewer_shots_means_harder_pull_to_average():
    d = np.array([0.02, 0.02, 0.0, 0.0, 0.0, 0.0])  # same raw rate for the first two
    s2 = np.array([1e-4, 1e-6, 1e-5, 1e-5, 1e-5, 1e-5])  # first has little data, second lots
    mu, tau2, theta, _ = shrink(d, s2)
    assert abs(theta[0] - mu) < abs(theta[1] - mu) <= abs(d[1] - mu)


def test_no_skill_league_has_no_spread_and_intervals_cover_average():
    shots = np.random.default_rng(1).integers(50, 1500, 80)
    out = build_goalie_season(fake_preds(np.zeros(80), shots))
    covered = (out.interval_low <= out.league_mean_gsax) & (out.league_mean_gsax <= out.interval_high)
    assert out.tau2.iloc[0] ** 0.5 < 0.006  # per-shot skill spread near zero
    assert covered.mean() >= 0.93


def test_shrunk_is_closer_to_truth_than_raw_for_small_samples():
    rng = np.random.default_rng(2)
    skill = rng.normal(0, 0.008, 150)
    shots = rng.integers(100, 400, 150)
    out = build_goalie_season(fake_preds(skill, shots, seed=3)).sort_values("goalie_id")
    truth = skill * shots
    assert ((out.gsax_shrunk - truth) ** 2).mean() < ((out.gsax_raw - truth) ** 2).mean()


def test_rank_only_for_goalies_over_the_cutoff_and_one_is_best():
    out = build_goalie_season(fake_preds([0.03, 0, -0.03, 0], [900, 900, 900, 100]), min_shots=500)
    ranked = out.dropna(subset=["league_rank"])
    assert len(ranked) == 3 and out.loc[out.shots_faced < 500, "league_rank"].isna().all()
    assert ranked.sort_values("league_rank").goalie_id.iloc[0] == 0  # the strong goalie


def test_rank_restarts_each_season():
    both = pd.concat([fake_preds([0.03, -0.03], [700, 700], season=2023),
                      fake_preds([0.03, -0.03], [700, 700], season=2024, seed=5)])
    out = build_goalie_season(both, min_shots=500)
    assert out.groupby("season").league_rank.max().tolist() == [2, 2]


def test_leafs_team_adds_up_all_toronto_shots():
    from goalie_eval import leafs_team
    preds = fake_preds([0.0, 0.02], [700, 600])  # team id 10 = Toronto in the fake data
    gs = build_goalie_season(preds)
    t = leafs_team(gs, preds).iloc[0]
    assert t.shots == 1300 and t.goals_against == preds.is_goal.sum()
    assert np.isclose(t.vs_league, t.gsax - gs.mu.iloc[0] * 1300)
    assert t.low < t.vs_league < t.high


def test_leafs_combined_adds_seasons_and_combines_noise_in_quadrature():
    from goalie_eval import leafs_combined, leafs_team
    preds = pd.concat([fake_preds([0.0, 0.02], [700, 600], season=2023),
                       fake_preds([0.0, 0.02], [800, 500], season=2024, seed=7)])
    t = leafs_team(build_goalie_season(preds), preds)
    c = leafs_combined(t).iloc[0]
    assert c.shots == 2600 and np.isclose(c.vs_league, t.vs_league.sum())
    half = (c.high - c.low) / 2
    each = (t.high - t.low) / 2
    assert np.isclose(half, np.sqrt((each**2).sum()))
    assert half < each.sum()  # narrower than just adding the two ranges


def test_ranking_plot_writes_a_png(tmp_path):
    from goalie_eval import ranking_plot
    preds = fake_preds([0.02, 0.0, -0.02], [900, 800, 700])
    gs = build_goalie_season(preds)
    leafs = pd.DataFrame({"goalie_id": [1], "season": [2024], "name": ["Test Goalie"], "league_rank": [2]})
    out = tmp_path / "rank.png"
    ranking_plot(gs, leafs, out)
    assert out.stat().st_size > 5000


def test_same_goals_above_average_gets_same_rank_whatever_the_workload():
    from goalie_eval import rank_above_average
    # both are +3 goals above the average goalie on their own workload; C is slightly worse
    g = pd.DataFrame({"season": 2024, "shots_faced": [1000, 500, 800],
                      "league_mean_gsax": [-5.0, -2.5, -4.0], "gsax_shrunk": [-2.0, 0.5, -2.0]})
    g["above_avg"] = g["gsax_shrunk"] - g["league_mean_gsax"]  # +3, +3, +2
    assert rank_above_average(g, 500).tolist() == [1, 1, 3]
    # ranking on raw gsax_shrunk (the old way) would have put the light-workload goalie first
    assert g["gsax_shrunk"].rank(ascending=False).tolist()[1] < g["gsax_shrunk"].rank(ascending=False).tolist()[0]


def test_rank_still_skips_goalies_under_the_cutoff():
    from goalie_eval import rank_above_average
    g = pd.DataFrame({"season": 2024, "shots_faced": [900, 100], "above_avg": [-1.0, 9.0]})
    assert rank_above_average(g, 500).tolist()[0] == 1 and pd.isna(rank_above_average(g, 500).iloc[1])


def test_compare_ranks_spearman_and_big_movers():
    from moneypuck_goalies import compare_ranks
    def frame(above):
        g = pd.DataFrame({"goalie_id": range(len(above)), "season": 2024, "shots_faced": 900,
                          "above_avg": above, "above_low": 0.0, "above_high": 0.0})
        g["league_rank"] = g["above_avg"].rank(ascending=False, method="min").astype("Int64")
        return g
    a = frame([float(x) for x in range(20, 0, -1)])  # goalie 0 best ... goalie 19 worst
    same, s_same = compare_ranks(a, a.copy())
    assert s_same.loc[2024, "spearman"] == 1 and s_same.loc[2024, "moved_15_plus"] == 0
    flipped, s_flip = compare_ranks(a, frame([float(x) for x in range(1, 21)]))  # order reversed
    assert s_flip.loc[2024, "spearman"] == -1 and s_flip.loc[2024, "moved_15_plus"] == 6  # ranks 1-3 and 18-20 move 15+
    assert flipped.loc[flipped.goalie_id == 0, "move"].iloc[0] == 19
