"""V5-B1 (D58, D59): walk-forward harness and the plain xG logistic reference.

  python src/v5_walkforward.py

For each season S in 2024-25 and 2025-26: every input uses games before S's own games only. The plain recipe is the V4
winner: xG ratings (W = 40, K = 20, reset each season, strictly earlier dates) + logistic fitted on the single season
before S. Predictions for both seasons are pooled (2,624 games) and scored with game_eval. Baseline for each game = the
home-win rate of the games its model was fitted on (so 0.5412 for 2024-25, the 2024-25 rate for 2025-26).
All five seasons are development data now (D58); the live test later is the held-out data.
Reads xG only from predictions_oos.parquet (honest step-forward shot predictions, seasons 2023 to 2025). No betting prices.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import game_xg_logit as gx
from build_games import OUT as GAMES_PATH

W, K = 40, 20                       # frozen (D54)
FIRST_SEASON = 2023                 # first season with honest game xG
WALK_SEASONS = (2024, 2025)         # D59: scored seasons
REFERENCE_V4 = {"log_loss": 0.66925, "brier": 0.23843, "slope": 0.85897}  # V4 validation, 2024-25 (D54)


@dataclass
class Context:
    games: pd.DataFrame      # seasons 2023-24 on, sorted by date
    F: pd.DataFrame          # per-game matchup features from earlier games of the same season only
    tg: pd.DataFrame         # per team-game ratings table (for fixes that need it)
    F_carry: pd.DataFrame = None     # same features, with last season's strength carried in (V5 fix 2)
    all_games: pd.DataFrame = None   # every season, results only: for the home-ice rate (V5 fix 4)


def load_context(games_path=GAMES_PATH, oos_path=gx.OOS) -> Context:
    games = pd.read_parquet(games_path)
    games = games[games["season"] >= FIRST_SEASON].sort_values(["game_date", "game_id"]).reset_index(drop=True)
    xg = gx.load_xg(oos_path, seasons=sorted(games["season"].unique()))
    tg = gx.add_ratings(gx.team_games(games, xg), W, K)
    return Context(games, gx.features(games, tg), tg, gx.features(games, carry_ratings(tg, W, K)),
                   pd.read_parquet(games_path, columns=["season", "home_win"]))


def carry_ratings(tg: pd.DataFrame, W: int, K: int, carry: float = 0.5) -> pd.DataFrame:
    """V5 fix 2 (D59): at a season's start a team's rating = carry x last season's final rating + (1 - carry) x league average.
    As games pile up the usual shrinkage (K) lets this season's games take over. Last season's final rating comes from that
    season's own games only, so nothing from the future is used. Seasons with no earlier season are left as they are."""
    tg = tg.copy()
    tg["_n"] = tg.groupby(["season", "team"]).cumcount().clip(upper=W)  # earlier games in the W window
    final = {}
    for season, g in tg.groupby("season"):
        lm = g["xg_for"].mean()  # that season's league mean, whole season (it is over by the time it is used)
        last = g.sort_values(["game_date", "game_id"]).groupby("team").tail(W)
        n = last.groupby("team").size()
        for col in ("xg_for", "xg_against"):
            final[(season, col)] = (last.groupby("team")[col].sum() - n * lm) / (n + K)  # shrunk final rating minus league mean
    for col, name in (("xg_for", "rate_for"), ("xg_against", "rate_against")):
        dev = pd.Series([final[(s - 1, col)].get(t, 0.0) if (s - 1, col) in final else 0.0
                         for s, t in zip(tg["season"], tg["team"])], index=tg.index)
        tg[name] = tg[name] + carry * K * dev / (tg["_n"] + K)
    return tg.drop(columns="_n")


def plain_predict(ctx: Context, season: int) -> pd.Series:
    """Plain xG logistic: fitted on the single season before `season`, predicts every game of `season`."""
    fit = ctx.games[ctx.games["season"] == season - 1]
    test = ctx.games[ctx.games["season"] == season]
    assert len(fit) and fit["season"].max() < test["season"].min()
    model = gx.fit_logit(ctx.F.loc[fit["game_id"]], fit["home_win"])
    return pd.Series(model.predict_proba(ctx.F.loc[test["game_id"]])[:, 1], index=test["game_id"].to_numpy())


def walk_forward(ctx: Context, predict=plain_predict, seasons=WALK_SEASONS):
    """Pooled predictions and per-game baseline. predict(ctx, season) -> Series of p_home indexed by game_id."""
    parts, base = [], []
    for s in seasons:
        p = predict(ctx, s)
        g = ctx.games[ctx.games["season"] == s].set_index("game_id").loc[p.index]
        rate = ev.baseline_rate(ctx.games[ctx.games["season"] == s - 1]["home_win"])
        parts.append(pd.DataFrame({"season": s, "p": p.to_numpy(), "y": g["home_win"].to_numpy(int), "base": rate}, index=p.index))
    return pd.concat(parts)


def score(df: pd.DataFrame) -> dict:
    y, p, b = df["y"].to_numpy(), df["p"].to_numpy(), df["base"].to_numpy()
    gap, lo, hi = ev.bootstrap_gap(y, p, b)
    return {"games": len(df), "log_loss": ev.log_loss(y, p), "baseline_log_loss": ev.log_loss(y, b), "brier": ev.brier(y, p),
            "slope": ev.calibration_slope(y, p), "gap": gap, "gap_low": lo, "gap_high": hi}


def table(df: pd.DataFrame) -> pd.DataFrame:
    rows = [{"scope": "pooled", **score(df)}] + [{"scope": f"{s}-{str(s + 1)[2:]}", **score(g)} for s, g in df.groupby("season")]
    return pd.DataFrame(rows)


def main():
    ctx = load_context()
    ref = walk_forward(ctx)
    t = table(ref)
    pd.set_option("display.width", 170)
    print(f"V5 walk-forward, plain xG logistic (W={W}, K={K}), pooled over {list(WALK_SEASONS)}; baseline = fit-season home-win rate")
    print(t.round(5).to_string(index=False))
    s24 = t[t["scope"] == "2024-25"].iloc[0]
    for k, v in REFERENCE_V4.items():
        assert round(float(s24[k]), 5) == v, f"2024-25 {k}: {s24[k]:.5f} does not reproduce the V4 validation number {v}"
    print("\n2024-25 reproduces the V4 validation numbers (log loss 0.66925, Brier 0.23843, slope 0.85897): OK")
    p = t.iloc[0]
    print(f"REFERENCE ROW (pooled {int(p['games'])} games): log loss {p['log_loss']:.5f} (baseline {p['baseline_log_loss']:.5f}), "
          f"Brier {p['brier']:.5f}, slope {p['slope']:.3f}, gap {p['gap']:+.5f} (95% range {p['gap_low']:+.5f} to {p['gap_high']:+.5f})")
    from runs_log import log_run
    log_run("v5_walkforward.py", {"W": W, "K": K, "seasons": list(WALK_SEASONS)},
            {k: p[k] for k in ("games", "log_loss", "baseline_log_loss", "brier", "slope", "gap", "gap_low", "gap_high")})
    return ctx, ref, t


if __name__ == "__main__":
    main()
