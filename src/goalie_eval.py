"""Goalie evaluator: goals saved above expected (GSAx) per goalie-season.

GSAx = expected goals against - actual goals against (positive = better than
the model expects). Each goalie-season is shrunk toward the league average by
empirical Bayes (normal-normal, closed form), so few-shot goalies are pulled
hardest. Writes data/processed/goalie_season.parquet (data contract 3) and
reports/leafs_goalies.csv.

Input (D23, contract 4): predictions_oos.parquet only. Its rows come from
step-forward models, so they are out-of-sample. Never read in-sample rows.
Seasons are whatever the file holds (2025 appears only after the final test).

Usage: python src/goalie_eval.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OOS = PROC / "predictions_oos.parquet"
OUT = PROC / "goalie_season.parquet"
LEAFS_OUT = ROOT / "reports" / "leafs_goalies.csv"

P_COL = "p_boost_cal"
MIN_SHOTS = 500  # PROPOSED, waiting for Manager OK (see docs/status/engineer-a.md)
TORONTO_ID = 10
Z95 = 1.96


def shrink(d: np.ndarray, s2: np.ndarray):
    """Normal-normal empirical Bayes on per-shot GSAx.

    d = observed (expected - actual) per shot, s2 = its sampling variance.
    Returns league mean mu, true-skill variance tau2, shrunk estimate, posterior variance.
    shortcut: treats every goalie-season as independent, ignores that a goalie
    repeats across seasons; upgrade with the hierarchical model (Version 3).
    """
    w = 1 / s2
    mu0 = np.sum(w * d) / np.sum(w)
    q = np.sum(w * (d - mu0) ** 2)
    # DerSimonian-Laird method of moments
    tau2 = max(0.0, (q - (len(d) - 1)) / (np.sum(w) - np.sum(w**2) / np.sum(w))) if len(d) > 1 else 0.0
    w2 = 1 / (s2 + tau2)
    mu = np.sum(w2 * d) / np.sum(w2)
    b = tau2 / (tau2 + s2)  # 1 = trust the goalie's own number, 0 = pull fully to average
    return mu, tau2, mu + b * (d - mu), b * s2


def build_goalie_season(preds: pd.DataFrame, min_shots: int = MIN_SHOTS):
    """One row per goalie per season (contract 3) plus league_mean_gsax and tau2 helper columns."""
    p = preds[P_COL]
    df = preds.assign(var=p * (1 - p))
    team = (df.groupby(["goalie_id", "season"])["defending_team_id"]
              .agg(lambda s: s.mode().iloc[0]).rename("team"))
    g = df.groupby(["goalie_id", "season"]).agg(
        shots_faced=("is_goal", "size"), goals_against=("is_goal", "sum"),
        expected_goals_against=(P_COL, "sum"), var=("var", "sum")).join(team).reset_index()
    n = g["shots_faced"].to_numpy()
    d = (g["expected_goals_against"] - g["goals_against"]).to_numpy() / n
    # one fit per season: each season's model has its own small bias, so its own "average"
    theta, post_var, mu, tau2 = (np.empty(len(g)), np.empty(len(g)),
                                 np.empty(len(g)), np.empty(len(g)))
    for _, idx in g.groupby("season").indices.items():
        mu[idx], tau2[idx], theta[idx], post_var[idx] = shrink(
            d[idx], g["var"].to_numpy()[idx] / n[idx] ** 2)
    g["gsax_raw"] = d * n
    g["gsax_shrunk"] = theta * n
    g["interval_low"] = (theta - Z95 * np.sqrt(post_var)) * n
    g["interval_high"] = (theta + Z95 * np.sqrt(post_var)) * n
    g["league_mean_gsax"] = mu * n  # what "average" means for this goalie's workload
    ranked = g["shots_faced"] >= min_shots
    g["league_rank"] = (g["gsax_shrunk"].where(ranked)
                        .groupby(g["season"]).rank(ascending=False, method="min").astype("Int64"))  # ties share a rank
    cols = ["goalie_id", "season", "team", "shots_faced", "goals_against",
            "expected_goals_against", "gsax_raw", "gsax_shrunk", "interval_low",
            "interval_high", "league_rank"]
    g["tau2"] = tau2
    g["mu"] = mu
    return g[cols + ["league_mean_gsax", "tau2", "mu"]]


def goalie_names(ids: set, seasons) -> dict:
    """Names come from the raw files' rosterSpots (only for the few goalies asked for)."""
    names = {}
    for season in seasons:
        for path in sorted((ROOT / "data" / "raw").glob(f"{season}02*.json")):
            for r in json.loads(path.read_text())["rosterSpots"]:
                if r["playerId"] in ids and r["playerId"] not in names:
                    names[r["playerId"]] = f'{r["firstName"]["default"]} {r["lastName"]["default"]}'
            if names.keys() >= ids:
                break
    return names


def leafs_table(gs: pd.DataFrame, preds: pd.DataFrame, min_shots: int) -> pd.DataFrame:
    tor = preds[preds["defending_team_id"] == TORONTO_ID].groupby(
        ["goalie_id", "season"]).size().rename("tor_shots").reset_index()
    t = gs.merge(tor, on=["goalie_id", "season"])
    t["of_n_ranked"] = t["season"].map(gs[gs["league_rank"].notna()].groupby("season").size())

    def verdict(r):
        if r["shots_faced"] < min_shots:
            return "too few shots to rank"
        if r["interval_high"] < r["league_mean_gsax"]:
            return "clearly below average"
        if r["interval_low"] > r["league_mean_gsax"]:
            return "clearly above average"
        return "range overlaps average"
    t["verdict"] = t.apply(verdict, axis=1)
    names = goalie_names(set(t["goalie_id"]), sorted(t["season"].unique()))
    t.insert(0, "name", t["goalie_id"].map(names))
    return t.drop(columns=["league_mean_gsax", "tau2", "mu"]).sort_values(["season", "league_rank"])


def leafs_team(gs: pd.DataFrame, preds: pd.DataFrame) -> pd.DataFrame:
    """All Toronto shots against, per season, whoever was in net. Range is plain shot noise.

    vs_league = Toronto's GSAx minus what an average goalie would add on the same shots.
    """
    t = preds[preds["defending_team_id"] == TORONTO_ID]
    g = t.groupby("season").agg(shots=("is_goal", "size"), goals_against=("is_goal", "sum"),
                                expected=(P_COL, "sum"),
                                var=(P_COL, lambda p: (p * (1 - p)).sum()))
    mu = gs.groupby("season")["mu"].first()
    g["gsax"] = g["expected"] - g["goals_against"]
    g["vs_league"] = g["gsax"] - mu * g["shots"]
    g["low"] = g["vs_league"] - Z95 * np.sqrt(g["var"])
    g["high"] = g["vs_league"] + Z95 * np.sqrt(g["var"])
    return g.reset_index()  # keeps `var` (sum of p(1-p)) so seasons can be combined


def leafs_combined(t: pd.DataFrame) -> pd.DataFrame:
    """All seasons in `t` added up. Noise = square root of the summed variances."""
    vs, half = t["vs_league"].sum(), Z95 * np.sqrt(t["var"].sum())
    return pd.DataFrame([{"seasons": f'{t["season"].min()}-{t["season"].max()} combined',
                          "shots": t["shots"].sum(), "goals_against": t["goals_against"].sum(),
                          "expected": t["expected"].sum(), "gsax": t["gsax"].sum(),
                          "vs_league": vs, "low": vs - half, "high": vs + half}])


def main() -> None:
    preds = pd.read_parquet(OOS)
    gs = build_goalie_season(preds)
    gs.drop(columns=["league_mean_gsax", "tau2", "mu"]).to_parquet(OUT, index=False)
    print(f"Input: predictions_oos.parquet, seasons {sorted(preds['season'].unique())}, {len(preds):,} shots")
    print(f"{len(gs)} goalie-seasons, {gs['league_rank'].notna().sum()} ranked (>= {MIN_SHOTS} shots)")
    for season, h in gs.groupby("season"):
        print(f"  {season}: league mean GSAx per 100 shots {100 * h['mu'].iloc[0]:+.3f}, "
              f"true-skill spread (sd) per 100 shots {100 * h['tau2'].iloc[0] ** 0.5:.3f}")
    show = ["goalie_id", "season", "team", "shots_faced", "gsax_raw", "gsax_shrunk",
            "interval_low", "interval_high", "league_rank"]
    r = gs.dropna(subset=["league_rank"]).sort_values(["season", "league_rank"])
    print("\nTop 5 / bottom 5:\n", pd.concat([r.head(5), r.tail(5)])[show].round(1).to_string(index=False))
    team = leafs_team(gs, preds)
    print("\nToronto as a team (all goalies together; vs_league = GSAx minus the average goalie's on the same shots):\n",
          team.drop(columns="var").round(1).to_string(index=False))
    print("\nToronto, all seasons added up (noise = square root of summed variances):\n",
          leafs_combined(team).round(1).to_string(index=False))
    lt = leafs_table(gs, preds, MIN_SHOTS)
    LEAFS_OUT.parent.mkdir(exist_ok=True)
    lt.to_csv(LEAFS_OUT, index=False)
    print("\nLeafs goalies:\n", lt[["name", "season", "tor_shots", "shots_faced", "gsax_raw", "gsax_shrunk",
                                 "interval_low", "interval_high", "league_rank", "of_n_ranked",
                                 "verdict"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
