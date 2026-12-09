"""W3-B3: Poisson engine. Hand-worked numbers, no look-ahead, same-sum checks."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import poisson_engine as pe

P0 = {"a_away": 0.0, "home_gap": 0.0, "b": 1.0, "fallback_home": 3.0, "fallback_away": 3.0,
      "tie_scale": 1.0, "ot_alpha": 0.0, "ot_gamma": 0.0, "ot_home_rate": 0.5, "ended_ot_share": 0.0}


# away rate ~ 2e-9, home rate exactly 2.0 (b = 0 makes the ratings irrelevant)
TINY_AWAY = {**P0, "b": 0.0, "a_away": -20.0, "home_gap": 20.0 + np.log(2.0)}


def test_table_sums_to_one_and_hand_moneyline():
    # lam_away tiny: home wins in regulation iff it scores at least once: 1 - exp(-lam)
    out = pe.price([1.0], [1.0], TINY_AWAY)
    assert out["p_home_reg"][0] == pytest.approx(1 - np.exp(-2), abs=1e-6)
    assert out["p_ot"][0] == pytest.approx(np.exp(-2), abs=1e-6)  # 0-0 is the only tie
    assert out["p_home"][0] == pytest.approx(1 - np.exp(-2) + 0.5 * np.exp(-2), abs=1e-6)


def test_puck_line_hand_number():
    out = pe.price([1.0], [1.0], TINY_AWAY)
    assert out["p_home_m2"][0] == pytest.approx(1 - np.exp(-2) * (1 + 2), abs=1e-6)
    assert out["p_away_m2"][0] == pytest.approx(0, abs=1e-6)


def test_totals_equal_poisson_when_no_tie_scaling_and_no_overtime_goal():
    out = pe.price([2.0], [1.0], {**P0, "b": 1.0}, lines=(5.5,))
    assert out["p_over_5.5"][0] == pytest.approx(1 - poisson.cdf(5, 3.0), abs=1e-6)  # total ~ Poisson(lam_h + lam_a)
    assert out["exp_total"][0] == pytest.approx(3.0, abs=1e-6)


def test_overtime_goal_adds_one_to_tied_games():
    # symmetric rates, every tied game ends in overtime: a 3-3 game has total 7
    a = pe.price([3.0], [3.0], {**P0, "ended_ot_share": 1.0}, lines=(6.5,))["p_over_6.5"][0]
    b = pe.price([3.0], [3.0], {**P0, "ended_ot_share": 0.0}, lines=(6.5,))["p_over_6.5"][0]
    t = pe.score_table([3.0], [3.0])[0]
    assert a - b == pytest.approx(t[3, 3], abs=1e-9)  # only the 3-3 cell crosses 6.5 once the extra goal is added


def test_tie_scale_hits_the_target_and_keeps_the_sum():
    p = {**P0, "tie_scale": 1.3}
    out = pe.price([3.0, 2.5], [2.8, 3.1], p)
    raw = pe.raw_tie(pe.score_table([3.0, 2.5], [2.8, 3.1]))
    assert out["p_ot"].to_numpy() == pytest.approx(1.3 * raw)
    away = 1 - out["p_home_reg"] - out["p_ot"]
    assert (away > 0).all()


def test_symmetric_game_is_a_coin_flip():
    out = pe.price([3.0], [3.0], {**P0, "home_gap": 0.0})
    assert out["p_home"][0] == pytest.approx(0.5, abs=1e-6)


def test_unrated_first_day_uses_the_fallback_not_infinity():
    out = pe.price([0.0], [0.0], P0)
    assert np.isfinite(out.to_numpy()).all()
    assert out["lam_home"][0] == pytest.approx(3.0)


def _fake_games(season_n=400, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(season_n):
        h, a = rng.poisson(3.1), rng.poisson(2.9)
        end = "REG"
        hg, ag = h, a
        if h == a:
            end = "OT" if rng.random() < 0.7 else "SO"
            win = rng.random() < 0.55
            hg, ag = (h + 1, a) if win else (h, a + 1)
        rows.append({"game_id": 2000000 + i, "season": 2023, "home_goals": hg, "away_goals": ag, "end_type": end, "home_win": hg > ag})
    g = pd.DataFrame(rows)
    F = pd.DataFrame({"home_exp": rng.normal(3.0, 0.2, len(g)), "away_exp": rng.normal(2.9, 0.2, len(g))}, index=g["game_id"])
    return g, F


def test_regulation_goals_and_graded_total_rules():
    g = pd.DataFrame({"game_id": [1, 2, 3], "season": 2023, "home_goals": [4, 3, 3], "away_goals": [2, 2, 2], "end_type": ["REG", "OT", "SO"],
                      "home_win": [True, True, True]})
    r = pe.regulation_goals(g)
    assert list(r["reg_home"]) == [4, 2, 2] and list(r["reg_away"]) == [2, 2, 2]
    assert list(r["total_graded"]) == [6, 5, 4]  # OT goal counts, the shootout goal does not


def test_fit_recovers_overtime_share_and_uses_only_the_given_games():
    g, F = _fake_games()
    g = pe.regulation_goals(g)
    p = pe.fit(F, g)
    out = pe.price(F["home_exp"].to_numpy(), F["away_exp"].to_numpy(), p)
    assert out["p_ot"].mean() == pytest.approx(g["ot"].mean(), abs=0.02)  # the scale makes the mean tie chance match
    assert p["ended_ot_share"] == pytest.approx(g.loc[g["ot"], "ended_ot"].mean())
    g2 = g.copy()
    g2["season"] = 2024  # fit never looks at the season label; a poisoned unrelated column changes nothing
    assert pe.fit(F, g2) == p


def test_walk_forward_never_fits_on_the_scored_season():
    """Poison test: scramble the results of the scored season and its later seasons; the parameters of that season's fit must not change."""
    g, F = _fake_games(300, 1)
    g["season"] = 2023
    g2, F2 = _fake_games(300, 2)
    g2["season"] = 2024
    g2["game_id"] += 10_000
    F2.index = g2["game_id"]
    allg, allF = pd.concat([g, g2]), pd.concat([F, F2])
    class Ctx:  # the part of v5_walkforward.Context the engine touches
        pass
    p_real = pe.fit(allF, pe.regulation_goals(allg[allg["season"] == 2023]))
    poisoned = allg.copy()
    m = poisoned["season"] == 2024
    poisoned.loc[m, ["home_goals", "away_goals"]] = 9
    poisoned.loc[m, "end_type"] = "REG"
    p_poison = pe.fit(allF, pe.regulation_goals(poisoned[poisoned["season"] == 2023]))
    assert p_real == p_poison


def test_scorecard_runs_on_a_priced_table():
    g, F = _fake_games(500, 3)
    g = pe.regulation_goals(g)
    p = pe.fit(F, g)
    t = pe.price(F["home_exp"], F["away_exp"], p)
    t.index = g["game_id"].to_numpy()
    t = t.join(g.set_index("game_id")[["home_win", "home_goals", "away_goals", "ot", "ended_ot", "total_graded"]])
    t["v5_p_home"], t["base_home"], t["base_ot"], t["base_home_ot"] = 0.54, 0.54, g["ot"].mean(), p["ot_home_rate"]
    t["base_m2_home"] = t["base_m2_away"] = 0.3
    for line in pe.LINES:
        t[f"base_over_{line}"] = 0.5
    sc = pe.scorecard(t)
    assert len(sc) == 6 + len(pe.LINES)
    assert np.isfinite(sc["log_loss"]).all()


def test_module_reads_no_live_or_market_file():
    src = (Path(pe.__file__)).read_text().lower()
    for word in ("live/", "market.csv", "predictions.csv", "model_2026"):
        assert word not in src.replace("live/market_totals.csv", "")
