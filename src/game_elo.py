"""Rung 1: Elo ratings for NHL games (V4, D50). Predicts P(home team wins, OT and SO count).

Each team starts at 1500. Before a game: p_home = 1 / (1 + 10 ** (-(r_home + HOME - r_away) / 400)).
After it: r_home += K * (home_win - p_home), r_away -= the same, so the rating total never changes
inside a season. At the start of a new season every rating moves REVERT of the way back to 1500.
A team's two ratings only change on dates before the game (a team plays once a day), so a game never
sees the future. K, HOME and REVERT are fitted on 2021-22 and 2022-23 games only.

Reads games only through build_games.load_games_dev(): 2025-26 results are never loaded.
Writes data/processed/pred_elo.parquet (game_id, p_home) for 2023-24 and 2024-25.

Usage: python src/game_elo.py
"""
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

import build_games
import game_eval

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "pred_elo.parquet"
GRID_OUT = ROOT / "data" / "processed" / "elo_grid.csv"
START = 1500.0
FIT_SEASONS = (2021, 2022)
PREDICT_SEASONS = (2023, 2024)
GRID = {"K": [2, 4, 6, 8, 10, 12, 16, 20], "HOME": [0, 10, 20, 30, 40, 50, 60, 70], "REVERT": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]}


def run_elo(games: pd.DataFrame, K: float, HOME: float, REVERT: float, rating0=None, season0=None):
    """Go through games in date order, predict each BEFORE updating. Returns (p_home array, ratings dict).
    The p_home order follows the games sorted by (game_date, game_id).
    rating0, season0 (V6 shadow model): start from saved ratings of season0 instead of 1500; default unchanged."""
    g = games.sort_values(["game_date", "game_id"])
    rating, season, p = (dict(rating0) if rating0 else {}), season0, np.empty(len(g))
    for i, (s, h, a, win) in enumerate(zip(g["season"], g["home_id"], g["away_id"], g["home_win"])):
        if s != season:  # new season: every team moves part of the way back to 1500
            rating = {t: r + REVERT * (START - r) for t, r in rating.items()}
            season = s
        rh, ra = rating.get(h, START), rating.get(a, START)
        p[i] = 1 / (1 + 10 ** (-(rh + HOME - ra) / 400))
        delta = K * (float(win) - p[i])
        rating[h], rating[a] = rh + delta, ra - delta
    return p, rating


def fit_settings(games: pd.DataFrame):
    """Grid search on FIT_SEASONS only. Returns (best settings dict, grid DataFrame)."""
    fit = games[games["season"].isin(FIT_SEASONS)]
    y = fit.sort_values(["game_date", "game_id"])["home_win"].to_numpy()
    rows = []
    for K, HOME, REVERT in itertools.product(*GRID.values()):
        p, _ = run_elo(fit, K, HOME, REVERT)
        rows.append({"K": K, "HOME": HOME, "REVERT": REVERT, "log_loss": game_eval.log_loss(y, p)})
    grid = pd.DataFrame(rows).sort_values("log_loss").reset_index(drop=True)
    return grid.iloc[0][["K", "HOME", "REVERT"]].to_dict(), grid


def main() -> None:
    games = build_games.load_games_dev()  # 2021-22 to 2024-25 only
    best, grid = fit_settings(games)
    grid.to_csv(GRID_OUT, index=False)
    y_fit = games[games["season"].isin(FIT_SEASONS)].sort_values(["game_date", "game_id"])["home_win"]
    print(f"Grid searched on 2021-22 and 2022-23 only ({int(y_fit.size):,} games), {len(grid)} combinations:")
    for k, v in GRID.items():
        print(f"  {k}: {v}")
    print(f"Fit-period baseline (always the home-win rate {y_fit.mean():.4f}): log loss {game_eval.log_loss(y_fit, np.full(len(y_fit), y_fit.mean())):.5f}")
    print("Best log loss for each value of one setting (others free):")
    for k in GRID:
        print(f"  {k}: " + ", ".join(f"{v}: {grid[grid[k] == v]['log_loss'].min():.5f}" for v in GRID[k]))
    print("Top 5 combinations:\n" + grid.head(5).round(5).to_string(index=False))
    edge = [k for k in GRID if best[k] in (min(GRID[k]), max(GRID[k]))]
    print(f"WINNER: K={best['K']:g}, HOME={best['HOME']:g}, REVERT={best['REVERT']:g}, fit log loss {grid.iloc[0]['log_loss']:.5f}"
          + (f"  (on the grid edge for {edge}; widen the grid if you want)" if edge else "  (inside the grid)"))

    p, ratings = run_elo(games, best["K"], best["HOME"], best["REVERT"])  # one pass through all dev seasons
    g = games.sort_values(["game_date", "game_id"]).assign(p_home=p)
    out = g[g["season"].isin(PREDICT_SEASONS)][["game_id", "p_home"]].reset_index(drop=True)
    out.to_parquet(OUT, index=False)
    print(f"\nWrote {len(out):,} predictions (2023-24 and 2024-25) to {OUT}")

    train_before = {2023: games[games["season"] < 2023], 2024: games[games["season"] < 2024]}
    print("\nForward numbers (settings fixed; each game predicted before its result is used):")
    for season in PREDICT_SEASONS:
        s = g[g["season"] == season]
        y, ps = s["home_win"].to_numpy(), s["p_home"].to_numpy()
        base = game_eval.baseline_rate(train_before[season]["home_win"])
        pb = np.full(len(y), base)
        gap, lo, hi = game_eval.bootstrap_gap(y, ps, pb)
        print(f"  {season}-{str(season + 1)[2:]}: {len(y):,} games | home-win rate {y.mean():.4f} | baseline rate {base:.4f} (all earlier games)")
        print(f"     log loss: Elo {game_eval.log_loss(y, ps):.5f}  baseline {game_eval.log_loss(y, pb):.5f} | Brier: Elo {game_eval.brier(y, ps):.5f}  baseline {game_eval.brier(y, pb):.5f}")
        print(f"     calibration slope {game_eval.calibration_slope(y, ps):.3f} | baseline minus Elo log loss {gap:+.5f} (95% bootstrap {lo:+.5f} to {hi:+.5f})")
        print(f"     predicted range {ps.min():.3f} to {ps.max():.3f}, mean {ps.mean():.4f}")
    base_23 = game_eval.baseline_rate(games[games["season"] == 2023]["home_win"])
    s = g[g["season"] == 2024]
    pb = np.full(len(s), base_23)
    print(f"  2024-25 with the other baseline (2023-24 games only, rate {base_23:.4f}): baseline log loss {game_eval.log_loss(s['home_win'], pb):.5f}, "
          f"gap {game_eval.bootstrap_gap(s['home_win'].to_numpy(), s['p_home'].to_numpy(), pb)[0]:+.5f}")
    from runs_log import log_run
    s = g[g["season"] == PREDICT_SEASONS[-1]]
    log_run("game_elo.py", {k: float(best[k]) for k in GRID}, {"season": int(PREDICT_SEASONS[-1]), "log_loss": game_eval.log_loss(s["home_win"], s["p_home"]),
                                                          "slope": game_eval.calibration_slope(s["home_win"], s["p_home"])})


if __name__ == "__main__":
    main()
