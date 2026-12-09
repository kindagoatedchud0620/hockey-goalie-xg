"""Tests for src/risk_lab.py (W1-B3, D79 I): simulated games only."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import market_grade as mg
import risk_lab as rl
import sim_study as ss


def bets(pm, price, won, ev=None):
    """Bets of one simulated season shaped (1, days, games): each argument is a list of days, each day a list of games."""
    pm, price = np.array(pm, float)[None], np.array(price, float)[None]
    ev = pm * price - 1 if ev is None else np.array(ev, float)[None]
    return {"pm": pm, "price": price, "ev": ev, "won": np.array(won, bool)[None], "mask": ev > mg.MIN_EV}


def test_simultaneous_kelly_hand_worked():
    # One bet: p 0.6, price 2.0. EV 0.2, single Kelly 0.2, variance 4 x 0.24 = 0.96, A = 0.04 / 0.96 = 1/24.
    # Quarter of the simultaneous fraction = 0.25 x 0.2 / (1 + 1/24) = 0.048. A win pays price - 1 = 1, so 100 -> 104.8.
    one = bets([[0.6]], [[2.0]], [[True]])
    assert rl.play(one, "simul_1/4")[0, -1] == pytest.approx(104.8)
    # Two such bets on the same day: A = 2/24, each stake 0.05 / (1 + 1/12) = 0.046154; both win -> 100 x (1 + 2 x 0.046154).
    two = bets([[0.6, 0.6]], [[2.0, 2.0]], [[True, True]])
    assert rl.play(two, "simul_1/4")[0, -1] == pytest.approx(100 * (1 + 2 * 0.05 / (1 + 1 / 12)))
    # Plain quarter Kelly (no cap) would stake 0.05 on each: the day-level rule stakes less.
    assert rl.play(two, "kelly_1/4")[0, -1] == pytest.approx(110.0)


def test_flat_and_kelly_fractions_hand_worked():
    two_lose = bets([[0.6, 0.6]], [[2.0, 2.0]], [[False, False]])
    assert rl.play(two_lose, "flat_1pct")[0, -1] == pytest.approx(98.0)             # 2 x 1% lost
    assert rl.play(two_lose, "kelly_1/8")[0, -1] == pytest.approx(100 * (1 - 2 * 0.025))  # 1/8 x 0.2
    no_bet = bets([[0.5]], [[2.0]], [[True]])                                       # EV 0: no bet
    assert rl.play(no_bet, "kelly_full")[0, -1] == 100.0


def test_a_day_never_stakes_more_than_the_bankroll():
    many = bets([[0.9] * 7], [[2.0] * 7], [[False] * 7])                            # full Kelly 0.8 each: 5.6 of the bankroll
    out = rl.play(many, "kelly_full")
    assert out[0, -1] >= 0 and out[0, -1] == pytest.approx(0.0, abs=1e-9)           # lost the whole day's stake, never below zero


def test_capped_rule_equals_market_grade_paper_trade():
    pm = [[0.62, 0.55, 0.70], [0.50, 0.51, 0.52], [0.66, 0.60, 0.58], [0.57, 0.75, 0.64]]
    price = [[2.1, 1.9, 1.7], [2.0, 2.0, 2.0], [1.8, 1.95, 2.2], [2.05, 1.6, 1.85]]
    won = [[1, 0, 1], [0, 1, 0], [1, 1, 0], [0, 1, 1]]
    b = bets(pm, price, won)
    rows = [dict(game_id=f"{d}{k}", game_date=f"2027-01-0{d + 1}", p_home=pm[d][k], home_med_price=price[d][k], away_med_price=1.2,
                 y=won[d][k]) for d in range(4) for k in range(3)]       # every bet is on the home side (away price is too low to win the EV race)
    t = mg.paper_trade(pd.DataFrame(rows))
    assert t["bets"] == int(b["mask"].sum()) > 0
    assert rl.play(b, "capped_1/4")[0, -1] == pytest.approx(t["final_bankroll"])


def test_ruin_and_summary_columns():
    lose = bets([[0.6]] * 40, [[2.0]] * 40, [[False]] * 40)
    paths = {"kelly_full": rl.play(lose, "kelly_full"), "flat_1pct": rl.play(lose, "flat_1pct")}
    t = rl.summarize(paths).set_index("rule")
    assert t.loc["kelly_full", "risk_of_ruin"] == 1.0 and t.loc["flat_1pct", "risk_of_ruin"] == 0.0   # flat 1%: 100 x 0.99^40 = 66.9
    assert t.loc["flat_1pct", "median_final"] == pytest.approx(100 * 0.99 ** 40)
    assert t.loc["flat_1pct", "median_max_drawdown_pct"] == pytest.approx((1 - 0.99 ** 40) * 100)


def test_sharpe_hand_worked_and_range_is_seeded():
    r = [1, -1, 1, 1]                                      # mean 0.5, sd (n-1) = 1, so Sharpe 0.5
    assert rl.sharpe(r) == pytest.approx(0.5)
    rng = np.random.default_rng(1)
    big = np.where(rng.random(400) < 0.52, 1.0, -1.0)
    s, lo, hi = rl.sharpe_with_range(big)
    assert lo < s < hi and rl.sharpe_with_range(big) == (s, lo, hi)


def test_expected_max_sharpe_and_deflation():
    # (1 - 0.5772) x 1.2816 + 0.5772 x 1.7893 = 1.5746; x sqrt(0.01) = 0.15746
    assert rl.expected_max_sharpe(10, 0.01) == pytest.approx(0.1575, abs=0.001)
    assert rl.expected_max_sharpe(1, 0.01) == 0.0
    r = np.random.default_rng(3).normal(0.15, 1.0, 500)   # a clear positive Sharpe
    one, _ = rl.deflated_sharpe(r, 1)
    many, sr0 = rl.deflated_sharpe(r, 400)
    assert one > many and sr0 > 0 and one > 0.95
    # N = 1: DSR = Phi(SR x sqrt(T-1) / sqrt(1 - skew x SR + (kurt-1)/4 x SR^2)); for a symmetric +/-1 series the denominator is below 1.3
    assert 0.0 < many < 1.0


def test_trial_count_reads_the_total(tmp_path):
    f = tmp_path / "TRIES.md"
    assert rl.trial_count(f) is None
    f.write_text("- rows 3, 4, 19 failed. These count in the total.\n- Total **428 trials**.\n- Failed in A: rows 3, 4, 19. These count in the total.\n")
    assert rl.trial_count(f) == 428
    f.write_text("nothing useful here 12\n")
    assert rl.trial_count(f) is None
    real = ROOT / "docs" / "TRIES.md"
    if real.exists():
        assert rl.trial_count(real) is None or rl.trial_count(real) > 0


def test_recorded_overround_needs_300_rows(tmp_path):
    base = dict(home_med_price=1.9, away_med_price=1.9)
    pd.DataFrame([base] * 299).to_csv(tmp_path / "market.csv", index=False)
    assert rl.recorded_overround(tmp_path) is None
    pd.DataFrame([base] * 300).to_csv(tmp_path / "market.csv", index=False)
    assert rl.recorded_overround(tmp_path) == pytest.approx(2 / 1.9 - 1)
    assert rl.recorded_overround(tmp_path / "nowhere") is None


def test_small_lab_run_is_seeded_and_complete(monkeypatch):
    monkeypatch.setattr(ss, "BIG", 20_000)
    monkeypatch.setattr(rl, "DAYS", 25)
    monkeypatch.setattr(rl, "CHUNK", 40)
    pw = np.clip(np.random.default_rng(0).normal(0.54, 0.10, 600), 0.2, 0.85)
    a = rl.run(pw, paths=80, log=lambda *x: None)
    b = rl.run(pw, paths=80, log=lambda *x: None)
    pd.testing.assert_frame_equal(a["table"], b["table"])
    assert len(a["table"]) == 2 * len(rl.RULES) and set(a["table"]["rule"]) == set(rl.RULES)
    assert a["table"]["risk_of_ruin"].between(0, 1).all() and (a["table"]["mean_bets"] > 0).all()
    text = rl.report(a, 428, "assumed")
    assert "SIMULATED" in text and "PROGRESS ONLY" in text and "deflated sharpe" in text.lower()
    assert "not computed" in rl.report(a, None, "assumed")


def test_lab_never_reads_the_prediction_or_result_files():
    src = (ROOT / "src" / "risk_lab.py").read_text()
    code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
    for word in ("predictions.csv", "results.csv", "model_2026", "shadow_predictions"):
        assert word not in code.replace('"""', ""), f"risk_lab must not read {word}"
    assert "to_csv(" in src and "live" not in src.split("to_csv(")[1].split("\n")[0]   # writes only under reports/
