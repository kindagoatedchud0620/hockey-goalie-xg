"""W1-B2 (D79 H): market study. Line movement, steam, market-implied ratings, a best-price paper line and three bias tests.

  python src/market_study.py            PROGRESS ONLY numbers (never a verdict)
  python src/market_study.py --final    the one graded run of the bias tests; refuses before the end of 2027-28, and a second time

The market is a benchmark, never model input: no model code reads a market file. Reads live/market.csv, predictions.csv, results.csv. Writes
nothing, except the one --final run, which writes reports/market_study_final.txt (that file is also the "already run" guard).
Rows at or after puck drop are never used (market_grade.before_puck_drop). Close = a game's last row before puck drop.

1. Line movement (43): per game, the home no-vig probability from its FIRST recorded snapshot to its close. Reports the mean, median and 90th
   percentile of the absolute move, and the share of games that moved at least STEAM. (Our first snapshot is not the market's opening line.)
2. Steam (44): a no-vig move of at least 0.03 between two snapshots in a row of the same game. Reports the number of such moves, the games with
   at least one, and the share of steam moves that went in the direction of the model's probability (information only).
3. Market-implied ratings (48): Bradley-Terry fit on the close no-vig probabilities with a home advantage: logit(p_close) = h + r_home - r_away,
   least squares (min-norm, so ratings sum to zero), logit scale. Needs MIN_BT_GAMES games. Compared with the same fit on the model's logits
   (Spearman rank correlation of the team ratings).
4. Margin: median bookmaker overround per snapshot (`med_margin`), where recorded.
5. Best-price paper line: the D68 rule (market_grade.paper_trade) with the BEST recorded price per side instead of the median, next to the median line
   on the SAME games. Fake money only.
6. Bias tests, graded ONCE (D79). Games: every game with a close and a result from START (2026-12-08). p = the close no-vig home probability,
   y = home win. Paired bootstrap (games resampled with their outcomes), 2,000 resamples, seed 42, Bonferroni for 3 tests = 98.33% ranges.
   50 Longshot bias: b from y ~ a + b logit(p). Bias found only if the range of b excludes 1 (b > 1: favourites are underpriced).
   51 Home underdog: games with p < 0.5. Bias found only if the range of mean(y - p) is entirely above 0.
   52 Leafs tax: Toronto games, y and p from Toronto's side. Tax found only if the range of mean(y - p) is entirely below 0.
      Low power (about 150 games) is said up front.
   Any number before the end of 2027-28 is PROGRESS ONLY: it prints the estimate and the range, and no "found" or "not found".
"""
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import market_grade as mg
from market_fetch import NEW_COLS
from shadow_grade import CONF

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
START = "2026-12-08"
FINAL_DATE = date(2028, 5, 1)     # the 2027-28 regular season ends in April 2028; --final refuses before this day
FINAL_GUARD = ROOT / "reports" / "market_study_final.txt"
STEAM = 0.03
MIN_GAMES = 30                    # below this a test prints "not enough games yet"
MIN_BT_GAMES = 200                # about 12 games per team, the least a 32-team rating fit can say anything with
BOOT, SEED = 2000, 42
LEAFS = 10                        # Toronto's NHL team id
PROGRESS = "PROGRESS ONLY. The market is a benchmark, not model input. Fake money only. The bias tests are graded once, after 2027-28."


# ---------- data ----------
def load(live=LIVE):
    pred, mkt, _ = mg.load(live)
    res = pd.read_csv(Path(live) / "results.csv", dtype={"game_id": str})[["game_id", "game_date", "home_id", "away_id", "home_win"]]
    return pred, mkt, res


def closes(mkt: pd.DataFrame, res: pd.DataFrame, start: str = START) -> pd.DataFrame:
    """One row per game with a close and a result, dated from `start`: p (close no-vig home probability), y, ids."""
    last = mg.before_puck_drop(mkt).groupby("game_id").tail(1)[["game_id", "home_nv_prob"]].rename(columns={"home_nv_prob": "p"})
    c = last.merge(res, on="game_id", how="inner")
    c["y"] = c["home_win"].astype(int)
    return c[c["game_date"] >= start].sort_values(["game_date", "game_id"]).reset_index(drop=True)


# ---------- 1-2 line movement and steam ----------
def line_moves(m: pd.DataFrame) -> dict:
    """m = market rows before puck drop. First snapshot to last, per game with at least two snapshots."""
    first, last = m.groupby("game_id")["home_nv_prob"].first(), m.groupby("game_id")["home_nv_prob"].last()
    n = m.groupby("game_id").size()
    ok = n[n >= 2].index
    if len(ok) == 0:
        return {"games": 0}
    move = (last[ok] - first[ok]).to_numpy()
    fav = np.sign(first[ok].to_numpy() - 0.5)                              # +1 when home started as the favourite
    a = np.abs(move)
    return {"games": int(len(ok)), "mean_abs": float(a.mean()), "median_abs": float(np.median(a)), "p90_abs": float(np.percentile(a, 90)),
            "share_ge_steam": float((np.round(a, 10) >= STEAM).mean()), "mean_toward_favourite": float((move * fav).mean())}


def steam(m: pd.DataFrame, pred: pd.DataFrame | None = None) -> dict:
    """Moves of at least STEAM between two snapshots in a row of the same game. `pred` (game_id, p_home) adds the toward-the-model share."""
    d = m.assign(prev=m.groupby("game_id")["home_nv_prob"].shift(1)).dropna(subset=["prev"])
    d = d.assign(move=d["home_nv_prob"] - d["prev"])
    s = d[np.round(d["move"].abs(), 10) >= STEAM]
    out = {"pairs": int(len(d)), "steam_moves": int(len(s)), "games_with_steam": int(s["game_id"].nunique()), "games": int(m["game_id"].nunique())}
    if pred is not None and len(s):
        s = s.merge(pred[["game_id", "p_home"]], on="game_id", how="inner")
        if len(s):
            out["toward_model_share"] = float((np.sign(s["move"]) == np.sign(s["p_home"] - s["prev"])).mean())
            out["with_model"] = int(len(s))
    return out


def margin(mkt: pd.DataFrame) -> dict:
    v = pd.to_numeric(mkt.get("med_margin"), errors="coerce").dropna() if "med_margin" in mkt else pd.Series(dtype=float)
    if v.empty:
        return {"rows": 0}
    return {"rows": int(len(v)), "median": float(v.median()), "p25": float(v.quantile(0.25)), "p75": float(v.quantile(0.75))}


# ---------- 3 market-implied ratings ----------
def bradley_terry(home_ids, away_ids, p) -> tuple[dict, float]:
    """Least squares of logit(p) on h + r_home - r_away. Returns ({team: rating}, home advantage), logit scale, ratings sum to zero."""
    teams = sorted(set(home_ids) | set(away_ids))
    col = {t: i + 1 for i, t in enumerate(teams)}
    X = np.zeros((len(p), len(teams) + 1))
    X[:, 0] = 1
    X[np.arange(len(p)), [col[t] for t in home_ids]] = 1
    X[np.arange(len(p)), [col[t] for t in away_ids]] = -1
    beta = np.linalg.lstsq(X, logit(np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)), rcond=None)[0]
    return {t: float(beta[col[t]]) for t in teams}, float(beta[0])


def implied_ratings(c: pd.DataFrame, pred: pd.DataFrame | None = None) -> dict:
    if len(c) < MIN_BT_GAMES:
        return {"games": len(c), "enough": False}
    r, h = bradley_terry(c["home_id"], c["away_id"], c["p"])
    out = {"games": len(c), "enough": True, "ratings": r, "home_advantage": h,
           "home_advantage_prob": float(1 / (1 + np.exp(-h)))}
    if pred is not None:
        j = c.merge(pred[["game_id", "p_home"]], on="game_id", how="inner")
        if len(j) >= MIN_BT_GAMES:
            rm, _ = bradley_terry(j["home_id"], j["away_id"], j["p_home"])
            rk, _ = bradley_terry(j["home_id"], j["away_id"], j["p"])
            teams = sorted(rm)
            out["rank_corr_with_model"] = float(spearmanr([rk[t] for t in teams], [rm[t] for t in teams])[0])
            out["corr_games"] = int(len(j))
    return out


# ---------- 5 best-price paper line ----------
def best_price_line(g: pd.DataFrame) -> dict:
    """g = market_grade.graded_games. Median-price line on the games that have best prices, and the best-price line on the same games."""
    ok = g[(g["home_best_price"] > 1) & (g["away_best_price"] > 1)]
    if len(ok) < 2:
        return {"games": int(len(ok))}
    med = mg.paper_trade(ok)
    best = mg.paper_trade(ok.assign(home_med_price=ok["home_best_price"], away_med_price=ok["away_best_price"]))
    keep = ["games", "bets", "staked", "profit", "final_bankroll", "return_on_stakes", "max_drawdown_pct"]
    return {"games": int(len(ok)), "median": {k: med[k] for k in keep}, "best": {k: best[k] for k in keep}}


# ---------- 6 bias tests ----------
def _bootstrap(stat, arrays, n=BOOT, seed=SEED, conf=CONF):
    """Paired bootstrap: games are resampled with their outcomes. Returns (low, high) of the central `conf` range."""
    rng = np.random.default_rng(seed)
    size = len(arrays[0])
    vals = np.empty(n)
    for i, idx in enumerate(rng.integers(0, size, size=(n, size))):
        try:
            vals[i] = stat(*[a[idx] for a in arrays])
        except np.linalg.LinAlgError:
            vals[i] = np.nan
    tail = (1 - conf) / 2 * 100
    lo, hi = np.nanpercentile(vals, [tail, 100 - tail])
    return float(lo), float(hi)


def _slope(y, p):
    """Calibration slope, or NaN when the data cannot identify it (all outcomes equal, no spread in p)."""
    try:
        return ev.calibration_slope(y, p)
    except np.linalg.LinAlgError:
        return float("nan")


def _mean_gap(y, p):
    return float(np.mean(y - p))


def bias_tests(c: pd.DataFrame) -> dict:
    """The three D79 tests on `closes()` output. Each entry: n, estimate, low, high (98.33%), or {'n': .., 'enough': False}."""
    out = {}
    y, p = c["y"].to_numpy(float), c["p"].to_numpy(float)
    out["longshot"] = ({"n": len(c), "enough": False} if len(c) < MIN_GAMES or not np.isfinite(_slope(y, p)) else
                       {"n": len(c), "enough": True, "estimate": _slope(y, p), **dict(zip(("low", "high"), _bootstrap(_slope, (y, p))))})
    dog = c["p"] < 0.5
    out["home_underdog"] = ({"n": int(dog.sum()), "enough": False} if dog.sum() < MIN_GAMES else
                            {"n": int(dog.sum()), "enough": True, "estimate": _mean_gap(y[dog], p[dog]),
                             **dict(zip(("low", "high"), _bootstrap(_mean_gap, (y[dog], p[dog]))))})
    t = c[(c["home_id"] == LEAFS) | (c["away_id"] == LEAFS)]
    home = (t["home_id"] == LEAFS).to_numpy()
    yt, pt = np.where(home, t["y"], 1 - t["y"]).astype(float), np.where(home, t["p"], 1 - t["p"]).astype(float)
    out["leafs_tax"] = ({"n": len(t), "enough": False} if len(t) < MIN_GAMES else
                        {"n": len(t), "enough": True, "estimate": _mean_gap(yt, pt), **dict(zip(("low", "high"), _bootstrap(_mean_gap, (yt, pt))))})
    return out


def verdicts(b: dict) -> dict:
    """Bias found or not, by the D79 rules. Used only by --final."""
    def found(k, rule):
        r = b[k]
        return None if not r["enough"] else bool(rule(r))
    return {"longshot": found("longshot", lambda r: r["low"] > 1 or r["high"] < 1),
            "home_underdog": found("home_underdog", lambda r: r["low"] > 0),
            "leafs_tax": found("leafs_tax", lambda r: r["high"] < 0)}


# ---------- the study ----------
def study(live=LIVE) -> dict:
    pred, mkt, res = load(live)
    m = mg.before_puck_drop(mkt)
    g = mg.graded_games(pred, mkt, res[["game_id", "home_win"]])
    c = closes(mkt, res)
    return {"moves": line_moves(m), "steam": steam(m, pred), "margin": margin(mkt), "ratings": implied_ratings(c, pred),
            "best_price": best_price_line(g) if len(g) else {"games": 0}, "d68": mg.paper_trade(g) if len(g) > 1 else None,
            "clv": mg.clv(g) if len(g) > 1 else None, "bias": bias_tests(c), "close_games": len(c)}


def _r(r, f="{:+.4f}"):
    return "not enough games yet (%d)" % r["n"] if not r["enough"] else f"{f.format(r['estimate'])}, {CONF:.2%} range {f.format(r['low'])} to {f.format(r['high'])} ({r['n']} games)"


def show(s: dict, final: bool = False, verdict: dict | None = None) -> str:
    L = [PROGRESS if not final else "FINAL RUN of the three bias tests (D79). Graded once."]
    c = s["clv"]
    L.append("\nHeadline. Closing line value (morning to close): " + (
        f"the market moved toward the model in {c['toward']:.1%} of {c['games']} games, away in {c['away']:.1%}; mean move toward the model "
        f"{c['mean_move_points']:+.2f} points." if c else "no graded games yet."))
    m = s["moves"]
    L.append("\n1. Line movement (first snapshot to close): " + (
        f"{m['games']} games; mean absolute move {m['mean_abs']:.4f}, median {m['median_abs']:.4f}, 90th percentile {m['p90_abs']:.4f}; "
        f"{m['share_ge_steam']:.1%} moved at least {STEAM}; mean move toward the favourite {m['mean_toward_favourite']:+.4f}." if m["games"] else "no game has two snapshots yet."))
    st = s["steam"]
    L.append(f"2. Steam (a move of at least {STEAM} between two snapshots in a row): {st['steam_moves']} of {st['pairs']} snapshot pairs, "
             f"{st['games_with_steam']} of {st['games']} games" + (f"; {st['toward_model_share']:.1%} of {st['with_model']} moves went toward the model." if "toward_model_share" in st else "."))
    r = s["ratings"]
    if r["enough"]:
        top = sorted(r["ratings"].items(), key=lambda kv: -kv[1])
        L.append(f"3. Market-implied ratings ({r['games']} games): home advantage {r['home_advantage']:+.3f} logit ({r['home_advantage_prob']:.1%} for equal teams). "
                 f"Top 3 team ids {[t for t, _ in top[:3]]}, bottom 3 {[t for t, _ in top[-3:]]}." +
                 (f" Rank correlation with the model's ratings {r['rank_corr_with_model']:+.2f} ({r['corr_games']} games)." if "rank_corr_with_model" in r else ""))
    else:
        L.append(f"3. Market-implied ratings: not enough games yet ({r['games']} of {MIN_BT_GAMES}).")
    mg_ = s["margin"]
    L.append("4. Bookmaker margin (median per snapshot): " + (f"median {mg_['median']:.2%}, middle half {mg_['p25']:.2%} to {mg_['p75']:.2%} ({mg_['rows']} snapshots)." if mg_["rows"] else "not recorded yet."))
    b = s["best_price"]
    if "median" in b:
        L.append(f"5. Paper trading, fake money, same {b['games']} games with best prices: ")
        for k, name in (("median", "median price (the D68 line)"), ("best", "best price")):
            x = b[k]
            L.append(f"   {name}: {x['bets']} bets, profit {x['profit']:+.2f}, final bankroll {x['final_bankroll']:.2f}, return on stakes {x['return_on_stakes']:+.2%}, max drawdown {x['max_drawdown_pct']:.1f}%")
    else:
        L.append(f"5. Best-price paper line: not enough games with best prices yet ({b['games']}).")
    L.append(f"\n6. Bias tests on {s['close_games']} games with a close from {START} (p = close no-vig home probability). Ranges are {CONF:.2%} (3 tests).")
    bt = s["bias"]
    rules = {"longshot": ("50 Longshot bias: slope b (1 = none; above 1 = favourites underpriced)", "{:.3f}", "bias if the range excludes 1"),
             "home_underdog": ("51 Home underdog: mean(y - p), games with p < 0.5", "{:+.4f}", "bias if the range is entirely above 0"),
             "leafs_tax": ("52 Leafs tax: mean(y - p) from Toronto's side (low power, about 150 games a season)", "{:+.4f}", "tax if the range is entirely below 0")}
    for k, (title, f, rule) in rules.items():
        line = f"   {title}: {_r(bt[k], f)}."
        if final:
            line += f" Rule: {rule}. Result: " + ("not enough games" if verdict[k] is None else ("FOUND" if verdict[k] else "not found"))
        L.append(line)
    if not final:
        L.append("   (No verdict before the end of 2027-28. These numbers can still move a lot.)")
    return "\n".join(L)


def run_final(live=LIVE, today: date | None = None, guard: Path = FINAL_GUARD) -> str:
    today = today or datetime.now(timezone.utc).astimezone(ZoneInfo("America/New_York")).date()
    if today < FINAL_DATE:
        sys.exit(f"STOP: --final is only allowed from {FINAL_DATE} (after the 2027-28 regular season). Today is {today}.")
    if Path(guard).exists():
        sys.exit(f"STOP: the final bias tests were already run ({guard}). They are graded once.")
    s = study(live)
    text = show(s, final=True, verdict=verdicts(s["bias"]))
    Path(guard).write_text(text + "\n")
    return text


def main():
    if "--final" in sys.argv:
        print(run_final())
    else:
        print(show(study()))


if __name__ == "__main__":
    main()
