"""Tests for src/market_study.py (W1-B2, D79 H) on fake files, plus one run on the real live/ folder."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit, logit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import market_grade as mg
import market_study as ms
from market_fetch import MARKET_COLS


def rows(game, series, start="2026-12-10T00:00:00Z", extra=None):
    """Market rows of one game: series = [(minutes before puck drop, home no-vig prob)], oldest first."""
    st = pd.Timestamp(start)
    out = []
    for i, (mins, p) in enumerate(series):
        out.append({"game_id": game, "snapshot_utc": (st - pd.Timedelta(minutes=mins)).strftime("%Y-%m-%dT%H:%M:%SZ"), "start_utc": start,
                    "minutes_before_start": mins, "home_nv_prob": p, "n_books": 9, "home_med_price": 1.9, "away_med_price": 1.9,
                    "med_margin": 0.045, "home_best_price": 2.0, "away_best_price": 2.0, "kind": "morning" if i == 0 else "pre"})
    return out


def mkt(*games):
    return pd.DataFrame([r for g in games for r in g], columns=MARKET_COLS)


# ---- 1 and 2: movement and steam ----
def test_line_moves_hand_worked():
    m = mg.before_puck_drop(mkt(rows("A", [(600, 0.55), (300, 0.58), (10, 0.61)]), rows("B", [(600, 0.60), (10, 0.58)]), rows("C", [(10, 0.5)])))
    r = ms.line_moves(m)
    # A: +0.06 from a home favourite; B: -0.02 from a home favourite; C has one snapshot and is skipped
    assert r["games"] == 2 and r["mean_abs"] == pytest.approx(0.04) and r["median_abs"] == pytest.approx(0.04)
    assert r["share_ge_steam"] == 0.5 and r["mean_toward_favourite"] == pytest.approx(0.02)


def test_steam_counts_moves_of_exactly_point_03_and_ignores_rows_after_puck_drop():
    late = rows("A", [(600, 0.55), (300, 0.58), (10, 0.61)])
    late.append({**late[-1], "snapshot_utc": "2026-12-10T00:05:00Z", "home_nv_prob": 0.20, "kind": "pre"})   # after puck drop: never used
    m = mg.before_puck_drop(mkt(late, rows("B", [(600, 0.60), (10, 0.585)])))
    pred = pd.DataFrame({"game_id": ["A", "B"], "p_home": [0.70, 0.40]})
    s = ms.steam(m, pred)
    assert s["pairs"] == 3 and s["steam_moves"] == 2 and s["games_with_steam"] == 1 and s["games"] == 2   # 0.55 -> 0.58 -> 0.61, floating point included
    assert s["toward_model_share"] == 1.0 and s["with_model"] == 2   # the model (0.70) is above both earlier prices
    assert ms.line_moves(m)["mean_abs"] == pytest.approx((0.06 + 0.015) / 2)


# ---- 3: ratings ----
def test_bradley_terry_recovers_known_ratings():
    r, h = {1: 0.4, 2: 0.0, 3: -0.4}, 0.2
    pairs = [(a, b) for a in r for b in r if a != b]
    p = [expit(h + r[a] - r[b]) for a, b in pairs]
    est, hh = ms.bradley_terry([a for a, b in pairs], [b for a, b in pairs], p)
    assert hh == pytest.approx(h) and all(est[t] == pytest.approx(r[t]) for t in r) and sum(est.values()) == pytest.approx(0)


def test_implied_ratings_need_200_games_and_match_the_model_when_the_model_is_the_market():
    rng = np.random.default_rng(1)
    true = rng.normal(0, 0.3, 32)
    home, away = (rng.integers(0, 32, 400) for _ in range(2))
    keep = home != away
    home, away = home[keep], away[keep]
    p = expit(0.15 + true[home] - true[away])
    c = pd.DataFrame({"game_id": [str(i) for i in range(len(p))], "home_id": home, "away_id": away, "p": p})
    assert ms.implied_ratings(c.iloc[:50])["enough"] is False
    out = ms.implied_ratings(c, pd.DataFrame({"game_id": c["game_id"], "p_home": p}))
    assert out["enough"] and out["home_advantage"] == pytest.approx(0.15, abs=1e-6) and out["rank_corr_with_model"] == pytest.approx(1.0)


# ---- 5: best-price line ----
def graded(n_best=2):
    base = dict(p_home=0.6, y=1, home_med_price=1.9, away_med_price=1.9)
    g = pd.DataFrame([{**base, "game_id": f"g{i}", "game_date": f"2026-12-1{i}", "start_utc": f"2026-12-1{i}T00:00:00Z",
                       "home_best_price": 2.0 if i < n_best else np.nan, "away_best_price": 2.0 if i < n_best else np.nan} for i in range(3)])
    return g


def test_best_price_line_hand_worked_and_only_games_with_best_prices():
    r = ms.best_price_line(graded())                         # the 3rd game has no best price: left out of both lines
    assert r["games"] == 2
    # Bet home, EV 0.14 (median) or 0.20 (best): both capped at 2% of the bankroll. Wins pay 0.9 (median) or 1.0 (best).
    assert r["median"]["final_bankroll"] == pytest.approx(100 * (1 + 0.02 * 0.9) ** 2)
    assert r["best"]["final_bankroll"] == pytest.approx(100 * (1 + 0.02 * 1.0) ** 2)
    assert ms.best_price_line(graded(n_best=1))["games"] == 1 and "median" not in ms.best_price_line(graded(n_best=1))


def test_the_median_line_is_the_d68_line():
    g = graded(n_best=3)
    assert ms.best_price_line(g)["median"]["final_bankroll"] == pytest.approx(mg.paper_trade(g)["final_bankroll"])


# ---- 6: bias tests ----
def fake_closes(n=3000, seed=3, slope=1.0, dog_gap=0.0, leafs_gap=0.0):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.3, 0.7, n)
    q = expit(slope * logit(p))
    q = np.where(p < 0.5, q + dog_gap, q)
    home = rng.integers(1, 33, n)
    away = (home + rng.integers(1, 32, n) - 1) % 32 + 1
    home[:200], away[:200] = 10, rng.integers(11, 33, 200)                # 200 Toronto home games
    th, ta = home == 10, away == 10                                         # Toronto's own chance is its close price plus leafs_gap, home or away
    q[th], q[ta] = p[th] + leafs_gap, p[ta] - leafs_gap
    y = (rng.random(n) < np.clip(q, 0.01, 0.99)).astype(int)
    return pd.DataFrame({"game_id": [str(i) for i in range(n)], "game_date": "2027-01-05", "home_id": home, "away_id": away, "p": p, "y": y})


def test_a_fair_market_shows_no_bias():
    b = ms.bias_tests(fake_closes(seed=11))               # fixed seed: with 98.33% ranges a fair market still errs about 1.7% of the time per test
    assert b["longshot"]["low"] < 1 < b["longshot"]["high"]
    assert b["home_underdog"]["low"] < 0 < b["home_underdog"]["high"]
    assert b["leafs_tax"]["low"] < 0 < b["leafs_tax"]["high"]
    assert ms.verdicts(b) == {"longshot": False, "home_underdog": False, "leafs_tax": False}


def test_planted_biases_are_found_one_at_a_time():
    a = ms.bias_tests(fake_closes(slope=1.6))
    assert ms.verdicts(a)["longshot"] is True and a["longshot"]["low"] > 1
    b = ms.bias_tests(fake_closes(dog_gap=0.06))
    assert ms.verdicts(b)["home_underdog"] is True and b["home_underdog"]["low"] > 0
    c = ms.bias_tests(fake_closes(leafs_gap=-0.15))
    assert ms.verdicts(c)["leafs_tax"] is True and c["leafs_tax"]["high"] < 0 and c["leafs_tax"]["n"] >= 200


def test_ranges_are_98_33_percent():
    assert ms.CONF == pytest.approx(1 - 0.05 / 3)


def test_bias_estimates_equal_plain_numbers_and_are_seeded():
    c = fake_closes(n=600)
    b = ms.bias_tests(c)
    dog = c[c["p"] < 0.5]
    assert b["home_underdog"]["estimate"] == pytest.approx((dog["y"] - dog["p"]).mean()) and b["home_underdog"]["n"] == len(dog)
    t = c[(c["home_id"] == 10) | (c["away_id"] == 10)]
    home = t["home_id"] == 10
    yt, pt = np.where(home, t["y"], 1 - t["y"]), np.where(home, t["p"], 1 - t["p"])
    assert b["leafs_tax"]["estimate"] == pytest.approx((yt - pt).mean()) and b["leafs_tax"]["n"] == len(t)
    assert ms.bias_tests(c) == b


def test_toronto_as_the_away_team_is_seen_from_toronto_side():
    c = pd.DataFrame({"home_id": [5] * 40, "away_id": [10] * 40, "p": [0.7] * 40, "y": [0] * 40, "game_id": [str(i) for i in range(40)]})
    r = ms.bias_tests(c)["leafs_tax"]
    assert r["estimate"] == pytest.approx(1.0 - 0.3)       # home lost, so Toronto won (y = 1) at p = 0.3


def test_too_few_games_say_so():
    b = ms.bias_tests(fake_closes(n=300).head(20))
    assert not b["longshot"]["enough"] and ms.verdicts(b)["longshot"] is None


# ---- files, the progress text and the final run ----
def fake_live(tmp, n=240, seed=5):
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.3, 0.7, n)
    y = (rng.random(n) < p).astype(int)
    day = pd.Timestamp("2026-12-10") + pd.to_timedelta(np.arange(n) // 8, unit="D")
    ids = [f"2026{20000 + i:06d}"[:10] for i in range(n)]
    home = rng.integers(1, 33, n)
    away = (home + rng.integers(1, 32, n) - 1) % 32 + 1
    start = [(d + pd.Timedelta(hours=23)).strftime("%Y-%m-%dT%H:%M:%SZ") for d in day]
    pd.DataFrame({"game_id": ids, "game_date": day.strftime("%Y-%m-%d"), "season": 2026, "home_id": home, "away_id": away, "home_win": y.astype(bool),
                  "end_type": "REG"}).to_csv(tmp / "results.csv", index=False)
    pd.DataFrame({"game_id": ids, "game_date": day.strftime("%Y-%m-%d"), "start_utc": start, "home_id": home, "away_id": away,
                  "p_home": np.round(np.clip(p + rng.normal(0, 0.03, n), 0.2, 0.8), 6), "made_at_utc": "2026-12-10T13:00:00Z",
                  "model_version": "v5-2026"}).to_csv(tmp / "predictions.csv", index=False)
    mk = []
    for i in range(n):
        mk += rows(ids[i], [(600, float(np.clip(p[i] + 0.01, 0.05, 0.95))), (10, float(p[i]))], start=start[i])
    pd.DataFrame(mk, columns=MARKET_COLS).to_csv(tmp / "market.csv", index=False)
    return tmp


def test_grader_load_keeps_the_new_columns_when_the_file_has_them_and_blanks_them_when_not(tmp_path):
    fake_live(tmp_path, n=10)
    assert mg.load(tmp_path)[1]["med_margin"].eq(0.045).all()
    old = pd.read_csv(tmp_path / "market.csv").drop(columns=["med_margin", "home_best_price", "away_best_price"])
    old.to_csv(tmp_path / "market.csv", index=False)
    assert mg.load(tmp_path)[1]["med_margin"].isna().all()


def test_progress_text_has_no_verdict_and_says_progress_only(tmp_path):
    fake_live(tmp_path)
    s = ms.study(tmp_path)
    text = ms.show(s)
    assert text.startswith("PROGRESS ONLY") and "FOUND" not in text and "not found" not in text and "PASS" not in text and "FAIL" not in text
    assert s["close_games"] == 240 and s["ratings"]["enough"] and s["margin"]["median"] == pytest.approx(0.045)
    assert s["best_price"]["games"] > 0                                       # morning snapshots with best prices exist
    assert "Closing line value" in text


def test_final_refuses_early_runs_once_and_writes_the_guard(tmp_path):
    fake_live(tmp_path)
    guard = tmp_path / "guard.txt"
    with pytest.raises(SystemExit, match="only allowed from"):
        ms.run_final(tmp_path, today=date(2028, 4, 30), guard=guard)
    assert not guard.exists()
    text = ms.run_final(tmp_path, today=date(2028, 5, 1), guard=guard)
    assert guard.exists() and "FINAL RUN" in text and "Result:" in text
    with pytest.raises(SystemExit, match="already run"):
        ms.run_final(tmp_path, today=date(2028, 5, 2), guard=guard)


def test_closes_use_the_last_row_before_puck_drop_and_start_date():
    late = rows("A", [(600, 0.55), (10, 0.60)])
    late.append({**late[-1], "snapshot_utc": "2026-12-10T00:30:00Z", "home_nv_prob": 0.99})
    res = pd.DataFrame({"game_id": ["A", "B"], "game_date": ["2026-12-10", "2026-12-01"], "home_id": [1, 2], "away_id": [3, 4], "home_win": [True, False]})
    c = ms.closes(mkt(late, rows("B", [(10, 0.5)])), res)
    assert list(c["game_id"]) == ["A"] and c["p"].iloc[0] == 0.60          # B is dated before 2026-12-08


def test_real_live_folder_runs_and_model_code_never_imports_the_study():
    s = ms.study()
    assert "bias" in s and ms.show(s).startswith("PROGRESS ONLY")
    for f in ("live_predict", "shadow_predict", "season_sim", "game_xg_logit", "v5_fixes", "v5_walkforward", "game_elo", "live_update"):
        assert "market_study" not in (ROOT / "src" / f"{f}.py").read_text(), f
