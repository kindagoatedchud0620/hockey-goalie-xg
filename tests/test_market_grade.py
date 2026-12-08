import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, "src")
import market_grade as mg

# 20 games, one per day, the same 4 patterns five times. Every number below can be done by hand.
#            model  morning close   y   prices(home/away)
PATTERNS = [(0.60, 0.50, 0.55, 1, 2.00, 2.00),   # A: bet home (EV .20 -> capped at 2%), market moves toward the model, wins
            (0.40, 0.50, 0.45, 0, 2.00, 2.00),   # B: bet away (EV .20 -> 2%), moves toward the model, wins
            (0.52, 0.50, 0.50, 1, 1.95, 1.95),   # C: EV .014 < 3%: no bet, no move
            (0.70, 0.50, 0.40, 0, 2.00, 2.00)]   # D: bet home (EV .40 -> 2%), market moves AWAY, loses


def fake(tmp_path, extra_rows=None):
    pred, mkt, res = [], [], []
    for i in range(20):
        m, mo, cl, y, hp, ap = PATTERNS[i % 4]
        gid, day = f"20260{i:05d}", f"2026-12-{i + 1:02d}"
        start = f"{day}T23:00:00Z"
        pred.append(dict(game_id=gid, game_date=day, start_utc=start, home_id=1, away_id=2, p_home=m, made_at_utc=f"{day}T13:00:00Z", model_version="v5-2026"))
        mkt.append(dict(game_id=gid, snapshot_utc=f"{day}T13:00:00Z", start_utc=start, minutes_before_start=600, home_nv_prob=mo, n_books=5, kind="morning", home_med_price=hp, away_med_price=ap))
        mkt.append(dict(game_id=gid, snapshot_utc=f"{day}T22:45:00Z", start_utc=start, minutes_before_start=15, home_nv_prob=cl, n_books=5, kind="pre", home_med_price=hp, away_med_price=ap))
        res.append(dict(game_id=gid, game_date=day, season=2026, home_id=1, away_id=2, home_win=bool(y), end_type="REG"))
    mkt += (extra_rows or [])
    pd.DataFrame(pred).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(mkt).to_csv(tmp_path / "market.csv", index=False)
    pd.DataFrame(res).to_csv(tmp_path / "results.csv", index=False)
    return tmp_path


def graded(tmp_path, extra=None):
    return mg.graded_games(*mg.load(fake(tmp_path, extra)))


def test_model_vs_market_log_loss_by_hand(tmp_path):
    g = graded(tmp_path)
    assert len(g) == 20
    a = mg.model_vs_market(g)
    model = (-math.log(.6) - math.log(.6) - math.log(.52) - math.log(.3)) / 4
    close = (-math.log(.55) - math.log(.55) - math.log(.5) - math.log(.6)) / 4
    morning = (-math.log(.5) * 3 - math.log(.5)) / 4  # all four morning prices are 0.5; y=1,0,1,0
    assert a["model_log_loss"] == pytest.approx(model, abs=1e-12)
    assert a["close"]["market_log_loss"] == pytest.approx(close, abs=1e-12)
    assert a["morning"]["market_log_loss"] == pytest.approx(morning, abs=1e-12)
    assert a["close"]["gap"] == pytest.approx(close - model, abs=1e-12) and a["close"]["low"] < a["close"]["gap"] < a["close"]["high"]


def test_clv_by_hand(tmp_path):
    c = mg.clv(graded(tmp_path))
    # A and B move toward the model, C does not move, D moves away: 50% / 25% / 25%.
    # Mean move toward the model: (+5 +5 +0 -10) / 4 = 0 points.
    assert (c["toward"], c["away"], c["unchanged"]) == (0.5, 0.25, 0.25)
    assert c["mean_move_points"] == pytest.approx(0.0, abs=1e-9)


def test_paper_trading_by_hand(tmp_path):
    g = graded(tmp_path)
    b = mg.place_bets(g)
    assert list(b["bet"][:4]) == [True, True, False, True] and b["bet"].sum() == 15
    assert list(b["home"][:4])[:2] == [True, False]
    assert b["ev"].iloc[0] == pytest.approx(0.20) and b["ev"].iloc[2] == pytest.approx(1.95 * 0.52 - 1)
    t = mg.paper_trade(g)
    # every stake is the 2% cap of the bankroll that day; per cycle: +2%, +2%, (no bet), -2%
    assert t["bets"] == 15
    assert t["final_bankroll"] == pytest.approx(100 * 1.02 ** 10 * 0.98 ** 5, rel=1e-12)
    assert t["profit"] == pytest.approx(t["final_bankroll"] - 100, rel=1e-12)
    bank, staked = 100.0, 0.0
    for i in range(20):
        if i % 4 != 2:
            staked += 0.02 * bank
            bank *= 0.98 if i % 4 == 3 else 1.02
    assert t["staked"] == pytest.approx(staked, rel=1e-12)
    assert t["return_on_stakes"] == pytest.approx((bank - 100) / staked, rel=1e-12)
    assert t["max_drawdown_pct"] == pytest.approx(2.0, abs=1e-9)  # after each D, down 2% from the peak after B
    mean, sd = 1 / 3, math.sqrt((10 * (2 / 3) ** 2 + 5 * (4 / 3) ** 2) / 14)  # ten +1, five -1 per unit staked
    assert t["per_bet_sharpe"] == pytest.approx(mean / sd, rel=1e-12)
    assert t["win_rate"] == pytest.approx(10 / 15)


def test_stake_uses_quarter_kelly_when_below_the_cap(tmp_path):
    g = graded(tmp_path).iloc[[2]].copy()  # pattern C: model .52, price 1.95: EV .014, no bet
    assert mg.paper_trade(g)["bets"] == 0
    g["p_home"], g["home_med_price"], g["away_med_price"] = 0.55, 2.0, 1.6  # EV home 0.10, Kelly 0.10, quarter 0.025 > cap 0.02
    g["p_home"], g["home_med_price"] = 0.535, 2.0  # EV 0.07, Kelly 0.07, quarter 0.0175 < cap: stake 1.75% of 100
    t = mg.paper_trade(g)
    assert t["bets"] == 1 and t["staked"] == pytest.approx(1.75)  # game C has y=1: home bet wins
    assert t["profit"] == pytest.approx(1.75 * 1.0)


def test_snapshot_rules_morning_is_last_morning_close_is_last_before_puck_drop(tmp_path):
    day, gid, start = "2026-12-01", "2026000000", "2026-12-01T23:00:00Z"
    extra = [  # an earlier morning row, a later morning row, a row AFTER puck drop that must be ignored
        dict(game_id=gid, snapshot_utc=f"{day}T09:00:00Z", start_utc=start, minutes_before_start=840, home_nv_prob=.30, n_books=5, kind="morning", home_med_price=3.0, away_med_price=1.4),
        dict(game_id=gid, snapshot_utc=f"{day}T23:30:00Z", start_utc=start, minutes_before_start=-30, home_nv_prob=.99, n_books=5, kind="pre", home_med_price=1.01, away_med_price=50.0)]
    g = graded(tmp_path, extra).set_index("game_id")
    assert g.loc[gid, "p_morning"] == 0.50 and g.loc[gid, "home_med_price"] == 2.0  # the 13:00 row, not the 09:00 one
    assert g.loc[gid, "p_close"] == 0.55  # the 22:45 row, not the 23:30 one after puck drop


def test_game_without_a_morning_snapshot_or_close_or_result_is_left_out(tmp_path):
    fake(tmp_path)
    m = pd.read_csv(tmp_path / "market.csv", dtype={"game_id": str})
    m = m[~((m["game_id"] == "2026000000") & (m["kind"] == "morning"))]   # no morning for game 0
    m = m[~((m["game_id"] == "2026000001") & (m["kind"] == "pre"))]       # game 1 has only the morning row: it is its own close
    m.to_csv(tmp_path / "market.csv", index=False)
    r = pd.read_csv(tmp_path / "results.csv", dtype={"game_id": str})
    r[r["game_id"] != "2026000002"].to_csv(tmp_path / "results.csv", index=False)  # game 2 not played yet
    g = mg.graded_games(*mg.load(tmp_path))
    assert set(g["game_id"]) == {f"20260{i:05d}" for i in range(20)} - {"2026000000", "2026000002"}
    assert g.set_index("game_id").loc["2026000001", "p_close"] == 0.50  # morning row is the last before puck drop


def test_market_columns_are_checked(tmp_path):
    fake(tmp_path)
    pd.read_csv(tmp_path / "market.csv").drop(columns=["home_med_price"]).to_csv(tmp_path / "market.csv", index=False)
    with pytest.raises(AssertionError):
        mg.load(tmp_path)


def test_main_prints_progress_only(tmp_path, capsys):
    mg.main(fake(tmp_path))
    out = capsys.readouterr().out
    assert "PROGRESS ONLY" in out and "20 games" in out and "Paper trading" in out


def test_model_code_reads_no_market_file():
    for f in ("src/live_predict.py", "src/live_update.py", "src/v5_fixes.py", "src/v5_walkforward.py", "src/game_xg_logit.py"):
        txt = Path(f).read_text().lower()
        assert "market" not in txt and "odds" not in txt, f


def test_grader_reads_a_file_in_the_writer_layout(tmp_path):
    # D71: the real market.csv is written by market_fetch; its column order must load here.
    import market_fetch as mf
    pd.DataFrame(columns=mf.MARKET_COLS).to_csv(tmp_path / "market.csv", index=False)
    pd.DataFrame(columns=["game_id", "game_date", "start_utc", "home_id", "away_id", "p_home", "made_at_utc", "model_version"]).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(columns=["game_id", "game_date", "season", "home_id", "away_id", "home_win", "end_type"]).to_csv(tmp_path / "results.csv", index=False)
    mg.load(tmp_path)
