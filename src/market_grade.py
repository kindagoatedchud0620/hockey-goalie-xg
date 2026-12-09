"""V6-A3 (D68, D70): model vs market, closing line value and paper trading, by rules fixed BEFORE any odds are seen.

  python src/market_grade.py

PROGRESS ONLY until the end of 2027-28. The market is a benchmark, never model input: the model code reads no market file.
Inputs: live/predictions.csv, live/market.csv (A's columns, MARKET_COLS), live/results.csv. Nothing is written.

Rules (D68, D70). Games: have a prediction, a result, a morning snapshot and a close.
  Morning snapshot = the game's LAST row with kind 'morning' before puck drop (start_utc). Close = its LAST row of any kind
  before puck drop. Rows at or after puck drop are never used.
  1. Model vs market: log loss of p_home and of the market's no-vig home probability on the same games; paired bootstrap of the
     per-game difference (2,000 resamples, seed 42). Primary market = the close; the morning snapshot (same moment as the model) is a second line.
  2. Closing line value: the home no-vig probability moves from morning to close. "Toward the model" = it moves in the direction
     of (model - morning). Report the share toward / away / unchanged and the mean move toward the model in probability points.
  3. Paper trading, fake money only: at most one bet per game, at the morning snapshot's MEDIAN-book price (home_med_price or
     away_med_price, no line shopping). Model expected return EV = p x price - 1 for each side; bet the side with the larger EV, only if EV > 3%.
     Stake = quarter Kelly (0.25 x EV / (price - 1)) capped at 2% of the bankroll. Bankroll starts at 100 units. Stakes use the bankroll
     at the start of the game's date (every earlier date settled), since all bets of a day are placed in the morning.
     Report profit, return on stakes, maximum drawdown (of the bankroll after each date, from its peak) and a per-bet Sharpe ratio
     (mean / sample sd of profit per unit staked over the bets).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
from market_fetch import MARKET_COLS, NEW_COLS  # one source of truth for the file layout (D71)

LIVE = Path(__file__).resolve().parent.parent / "live"
MIN_EV = 0.03
KELLY_FRACTION = 0.25
STAKE_CAP = 0.02
BANKROLL0 = 100.0
BOOT, SEED = 2000, 42
FEW_GAMES = 100  # below this, say plainly that the numbers mean little


def load(live=LIVE):
    live = Path(live)
    pred = pd.read_csv(live / "predictions.csv", dtype={"game_id": str})
    res = pd.read_csv(live / "results.csv", dtype={"game_id": str})[["game_id", "home_win"]]
    mkt = pd.read_csv(live / "market.csv", dtype={"game_id": str})
    if set(mkt.columns) == set(MARKET_COLS) - set(NEW_COLS):  # file not yet upgraded to the W1 layout: blanks (a file that has the columns keeps them)
        for c in NEW_COLS:
            mkt[c] = float("nan")
    assert set(mkt.columns) == set(MARKET_COLS), f"market.csv columns are {list(mkt.columns)}"
    assert pred["game_id"].is_unique, "predictions.csv has a game twice"
    return pred, mkt, res


def before_puck_drop(mkt: pd.DataFrame) -> pd.DataFrame:
    """Market rows strictly before puck drop, sorted by game and time, with parsed `snap` and `start` times. The one place that rule lives."""
    m = mkt.copy()
    m["snap"] = pd.to_datetime(m["snapshot_utc"], utc=True)
    m["start"] = pd.to_datetime(m["start_utc"], utc=True)
    return m[m["snap"] < m["start"]].sort_values(["game_id", "snap"])


def snapshots(pred: pd.DataFrame, mkt: pd.DataFrame) -> pd.DataFrame:
    """One row per predicted game with its morning snapshot and close. Rows at or after puck drop are dropped first."""
    m = before_puck_drop(mkt)
    close = m.groupby("game_id").tail(1).set_index("game_id")
    morning = m[m["kind"] == "morning"].groupby("game_id").tail(1).set_index("game_id")
    extra = ["home_best_price", "away_best_price", "med_margin"]  # W1 columns: blank (NaN) for rows from before they existed
    out = pred.set_index("game_id")[["game_date", "start_utc", "p_home"]].join(
        morning.reindex(columns=["home_nv_prob", "home_med_price", "away_med_price", *extra, "snap"]).rename(
            columns={"home_nv_prob": "p_morning", "snap": "morning_at"}), how="inner").join(
        close[["home_nv_prob", "snap"]].rename(columns={"home_nv_prob": "p_close", "snap": "close_at"}), how="inner")
    return out.reset_index()


def graded_games(pred, mkt, res) -> pd.DataFrame:
    g = snapshots(pred, mkt).merge(res, on="game_id", how="inner")
    g["y"] = g["home_win"].astype(int)
    return g.sort_values(["game_date", "start_utc", "game_id"]).reset_index(drop=True)


def model_vs_market(g: pd.DataFrame) -> dict:
    y, p = g["y"].to_numpy(), g["p_home"].to_numpy()
    out = {"games": len(g), "model_log_loss": ev.log_loss(y, p)}
    for name, col in (("close", "p_close"), ("morning", "p_morning")):
        pm = g[col].to_numpy()
        gap, lo, hi = ev.bootstrap_gap(y, p, pm, n=BOOT, seed=SEED)  # market minus model; positive = model better
        out[name] = {"market_log_loss": ev.log_loss(y, pm), "gap": gap, "low": lo, "high": hi}
    return out


def clv(g: pd.DataFrame) -> dict:
    to_model = np.sign(g["p_home"] - g["p_morning"]).to_numpy()
    move = (g["p_close"] - g["p_morning"]).to_numpy()
    sgn = np.sign(np.round(move, 12))
    toward, away, same = (sgn == to_model) & (sgn != 0), (sgn == -to_model) & (sgn != 0), sgn == 0
    n = len(g)
    return {"games": n, "toward": float(toward.sum() / n), "away": float(away.sum() / n), "unchanged": float(same.sum() / n),
            "mean_move_points": float((move * to_model).mean() * 100)}


def place_bets(g: pd.DataFrame) -> pd.DataFrame:
    """The bet each game would get BEFORE sizing: side, price, EV (or no bet)."""
    p = g["p_home"].to_numpy()
    ev_h = p * g["home_med_price"].to_numpy() - 1
    ev_a = (1 - p) * g["away_med_price"].to_numpy() - 1
    side_home = ev_h >= ev_a
    ev_best = np.where(side_home, ev_h, ev_a)
    price = np.where(side_home, g["home_med_price"].to_numpy(), g["away_med_price"].to_numpy())
    ok = np.isfinite(ev_best) & (ev_best > MIN_EV)
    return pd.DataFrame({"game_id": g["game_id"], "game_date": g["game_date"], "bet": ok, "home": side_home, "price": price,
                         "ev": ev_best, "won": np.where(side_home, g["y"] == 1, g["y"] == 0)})


def paper_trade(g: pd.DataFrame) -> dict:
    b = place_bets(g)
    bank, peak, max_dd, per_bet, staked, profit_total = BANKROLL0, BANKROLL0, 0.0, [], 0.0, 0.0
    path, dates = [BANKROLL0], []
    for date_, day in b.groupby("game_date", sort=True):
        start_bank, day_profit = bank, 0.0  # all of a day's stakes use the bankroll at the start of the day
        for r in day[day["bet"]].itertuples():
            stake = start_bank * min(KELLY_FRACTION * r.ev / (r.price - 1), STAKE_CAP)
            profit = stake * (r.price - 1) if r.won else -stake
            day_profit += profit
            staked += stake
            per_bet.append(profit / stake)
        bank = start_bank + day_profit
        path.append(bank)
        dates.append(date_)
        peak = max(peak, bank)
        max_dd = max(max_dd, (peak - bank) / peak)
        profit_total += day_profit
    pb = np.array(per_bet)
    return {"games": len(g), "bets": int(b["bet"].sum()), "staked": staked, "profit": profit_total, "final_bankroll": bank,
            "return_on_stakes": profit_total / staked if staked else float("nan"), "max_drawdown_pct": max_dd * 100,
            "max_drawdown_units": float(max(np.maximum.accumulate(path) - np.array(path))),
            "per_bet_sharpe": float(pb.mean() / pb.std(ddof=1)) if len(pb) > 1 and pb.std(ddof=1) > 0 else float("nan"),
            "win_rate": float(np.mean(pb > 0)) if len(pb) else float("nan"),
            "bankroll_path": path, "path_dates": dates}  # path[0] = start, path[i+1] = after dates[i]


def main(live=LIVE):
    pred, mkt, res = load(live)
    g = graded_games(pred, mkt, res)
    print("PROGRESS ONLY. The market is a benchmark, not model input. Paper trading uses fake money. Real grade: end of 2027-28.")
    print(f"{len(g)} games with a prediction, result, morning snapshot and close "
          f"(of {len(pred)} predictions; {len(pred) - len(g)} lack a result, a morning snapshot or a close).")
    if len(g) < 2:
        print("Too few games to grade yet.")
        return None
    if len(g) < FEW_GAMES:
        print(f"Only {len(g)} games: these numbers mean very little yet (a season is about 1,300).")
    a = model_vs_market(g)
    print(f"\n1. Model vs market (log loss, lower is better), same {a['games']} games. Gap = market minus model; positive = model better.")
    print(f"   model {a['model_log_loss']:.5f}")
    for k in ("close", "morning"):
        r = a[k]
        print(f"   market {k:8s} {r['market_log_loss']:.5f} | gap {r['gap']:+.5f}, 95% range {r['low']:+.5f} to {r['high']:+.5f}")
    c = clv(g)
    print(f"\n2. Closing line value: from morning to close the market moved toward the model in {c['toward']:.1%} of games, "
          f"away in {c['away']:.1%}, not at all in {c['unchanged']:.1%}. Mean move toward the model: {c['mean_move_points']:+.2f} probability points.")
    t = paper_trade(g)
    print(f"\n3. Paper trading (fake money, bankroll {BANKROLL0:.0f} units, bet when EV > {MIN_EV:.0%}, quarter Kelly capped at {STAKE_CAP:.0%}):")
    print(f"   {t['bets']} bets in {t['games']} games, staked {t['staked']:.2f}, profit {t['profit']:+.2f}, final bankroll {t['final_bankroll']:.2f}")
    print(f"   return on stakes {t['return_on_stakes']:+.2%}, max drawdown {t['max_drawdown_pct']:.2f}% ({t['max_drawdown_units']:.2f} units), "
          f"per-bet Sharpe {t['per_bet_sharpe']:.3f}, win rate {t['win_rate']:.1%}")
    return {"model_vs_market": a, "clv": c, "paper": t}


if __name__ == "__main__":
    main()
