"""V4-B1 rung 2 (D50, D53): team xG ratings from earlier games + logistic regression for P(home wins).

  python src/game_xg_logit.py

xG for each game = sum of p_boost_cal over its shots, from the step-forward shot model that never saw that season
(predictions_oos.parquet, read for seasons 2023 and 2024 only). A team's rating before a game = its xG for/against
per game over its last W games THIS season (strictly earlier dates), pulled toward the league mean of this season's
earlier games with K pseudo-games. Ratings reset every season. W and K are chosen on 2023-24 only (first half of the
season fits, second half scores), then refit on all of 2023-24 and applied to 2024-25. Never reads 2025-26 results,
2025 shots or bookmaker prices.
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
from build_games import load_games_dev

ROOT = Path(__file__).resolve().parent.parent
OOS = ROOT / "data" / "processed" / "predictions_oos.parquet"
OUT = ROOT / "data" / "processed" / "pred_xg_logit.parquet"
FIT_SEASON, VALID_SEASON = 2023, 2024
W_GRID, K_GRID = (10, 20, 40, 10_000), (5, 10, 20, 40)  # 10_000 = every earlier game this season ("all")
XG_COL = "p_boost_cal"


def load_xg(path=OOS, seasons=(FIT_SEASON, VALID_SEASON)):
    """Per game: xG for and against each side. Season filter runs inside the read (D53).
    Only the one-time final test passes a wider `seasons` (final_test_games.py)."""
    shots = pd.read_parquet(path, filters=[("season", "in", list(seasons))],
                            columns=["game_id", "season", "defending_team_id", XG_COL])
    assert set(shots["season"]) <= set(seasons)
    return shots.groupby(["game_id", "defending_team_id"])[XG_COL].sum().rename("xg_against_team")


def team_games(games, xg):
    """Long table: one row per team per game with xg_for / xg_against. Needs xG for both sides of every game."""
    a = xg.rename_axis(["game_id", "team"])
    rows = []
    for side, opp in (("home", "away"), ("away", "home")):
        t = games[["game_id", "season", "game_date", f"{side}_id", f"{opp}_id"]].rename(
            columns={f"{side}_id": "team", f"{opp}_id": "opp"})
        t["is_home"] = side == "home"
        t["xg_against"] = a.reindex(pd.MultiIndex.from_frame(t[["game_id", "team"]])).to_numpy()
        t["xg_for"] = a.reindex(pd.MultiIndex.from_frame(t[["game_id", "opp"]])).to_numpy()
        rows.append(t)
    out = pd.concat(rows, ignore_index=True)
    assert out[["xg_for", "xg_against"]].notna().all().all(), "a game has no xG for one side"
    return out.sort_values(["season", "game_date", "game_id"]).reset_index(drop=True)


def add_ratings(tg, W, K):
    """Rating of each team BEFORE each game: shrunk mean xG for / against over its last W earlier games this season.
    League mean uses only games on strictly earlier dates. No result or xG of this or any later game is used."""
    tg = tg.copy()
    g = tg.groupby(["season", "team"], sort=False)
    out = {}
    for col in ("xg_for", "xg_against"):
        prev = g[col].shift(1)  # earlier games of this team; this game excluded
        s = prev.groupby([tg["season"], tg["team"]]).rolling(W, min_periods=0).sum().reset_index(level=[0, 1], drop=True)
        n = prev.groupby([tg["season"], tg["team"]]).rolling(W, min_periods=0).count().reset_index(level=[0, 1], drop=True)
        out[col] = (s.sort_index(), n.sort_index())
    day = tg.groupby(["season", "game_date"])["xg_for"].agg(["sum", "size"]).sort_index()
    cum = day.groupby(level="season").cumsum() - day  # strictly earlier dates only
    m = (cum["sum"] / cum["size"]).fillna(0.0)
    tg["league_mean"] = m.reindex(pd.MultiIndex.from_frame(tg[["season", "game_date"]])).to_numpy()
    for col, name in (("xg_for", "rate_for"), ("xg_against", "rate_against")):
        s, n = out[col]
        tg[name] = (s + K * tg["league_mean"]) / (n + K)
    return tg


def features(games, tg):
    """Two matchup features per game: expected xG for each side = own attack + opponent's leakiness - league mean."""
    h = tg[tg.is_home].set_index("game_id")
    a = tg[~tg.is_home].set_index("game_id")
    f = pd.DataFrame(index=h.index)
    f["home_exp"] = h["rate_for"] + a["rate_against"] - h["league_mean"]
    f["away_exp"] = a["rate_for"] + h["rate_against"] - h["league_mean"]
    return games[["game_id"]].merge(f.reset_index(), on="game_id", how="left").set_index("game_id")


def fit_logit(X, y):
    return LogisticRegression(penalty=None, max_iter=2000).fit(X, np.asarray(y, int))


def select_settings(games, tg_raw):
    """Forward chaining inside the fit season only: games before the cut date fit, later games score."""
    g = games[games["season"] == FIT_SEASON].sort_values(["game_date", "game_id"])
    cut = g["game_date"].iloc[len(g) // 2]
    first, second = g[g["game_date"] < cut], g[g["game_date"] >= cut]
    rows = []
    for W, K in itertools.product(W_GRID, K_GRID):
        F = features(g, add_ratings(tg_raw[tg_raw["season"] == FIT_SEASON], W, K))
        m = fit_logit(F.loc[first["game_id"]], first["home_win"])
        p = m.predict_proba(F.loc[second["game_id"]])[:, 1]
        rows.append((W, K, ev.log_loss(second["home_win"], p)))
    grid = pd.DataFrame(rows, columns=["W", "K", "log_loss_second_half"])
    base = ev.log_loss(second["home_win"], np.full(len(second), ev.baseline_rate(first["home_win"])))
    return grid, base, grid.loc[grid["log_loss_second_half"].idxmin()], (len(first), len(second), cut)


def main():
    games = load_games_dev()  # 2025-26 results never enter memory
    games = games[games["season"].isin([FIT_SEASON, VALID_SEASON])]
    tg_raw = team_games(games, load_xg())
    grid, base, best, (n1, n2, cut) = select_settings(games, tg_raw)
    W, K = int(best["W"]), int(best["K"])
    pd.set_option("display.width", 120)
    print(f"Choosing W and K on {FIT_SEASON}-{str(FIT_SEASON + 1)[2:]} only: fit on {n1} games before {cut}, score {n2} later games.")
    print(grid.pivot(index="W", columns="K", values="log_loss_second_half").round(5).to_string())
    print(f"(second half, always predict the first-half home-win rate: {base:.5f})")
    print(f"WINNER: W = {W if W < 10_000 else 'all'}, K = {K} (log loss {best['log_loss_second_half']:.5f})\n")

    tg = add_ratings(tg_raw, W, K)
    F = features(games, tg)
    fit, valid = games[games["season"] == FIT_SEASON], games[games["season"] == VALID_SEASON].sort_values(["game_date", "game_id"])
    model = fit_logit(F.loc[fit["game_id"]], fit["home_win"])
    print(f"Refit on all {len(fit)} games of 2023-24: intercept (home ice) {model.intercept_[0]:+.4f}, "
          f"home_exp {model.coef_[0][0]:+.4f}, away_exp {model.coef_[0][1]:+.4f}")
    p = model.predict_proba(F.loc[valid["game_id"]])[:, 1]
    pd.DataFrame({"game_id": valid["game_id"].to_numpy(), "p_home": p}).to_parquet(OUT, index=False)

    y = valid["home_win"].to_numpy(int)
    pb = np.full(len(y), ev.baseline_rate(fit["home_win"]))
    gap, lo, hi = ev.bootstrap_gap(y, p, pb)
    print(f"\n2024-25 validation, {len(y)} games (baseline = 2023-24 home-win rate {pb[0]:.4f}):")
    print(f"  log loss   model {ev.log_loss(y, p):.5f}   baseline {ev.log_loss(y, pb):.5f}")
    print(f"  Brier      model {ev.brier(y, p):.5f}   baseline {ev.brier(y, pb):.5f}")
    print(f"  calibration slope {ev.calibration_slope(y, p):.3f}   (1 = calibrated)")
    print(f"  gap (baseline minus model log loss): {gap:+.5f}, 95% range {lo:+.5f} to {hi:+.5f}")
    print(f"  predicted home-win chance: mean {p.mean():.3f}, min {p.min():.3f}, max {p.max():.3f}; actual rate {y.mean():.3f}")
    print(f"Wrote {OUT}")
    from runs_log import log_run
    log_run("game_xg_logit.py", {"W": W, "K": K, "fit_season": FIT_SEASON, "valid_season": VALID_SEASON},
            {"log_loss": ev.log_loss(y, p), "baseline_log_loss": ev.log_loss(y, pb), "brier": ev.brier(y, p), "slope": ev.calibration_slope(y, p),
             "gap": gap, "gap_low": lo, "gap_high": hi})


if __name__ == "__main__":
    main()
