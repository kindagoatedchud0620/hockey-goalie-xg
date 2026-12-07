"""Hierarchical goalie model (V3, D41). A second view; goalie_eval.py is unchanged.

y[goalie, season] ~ Normal(career[goalie] + wobble[goalie, season], se)
career ~ Normal(0, tau_career), wobble ~ Normal(0, tau_season), taus ~ HalfNormal(1)
(non-centred: same model, easier to sample). y = goals above the average goalie per 100
shots, se = its shot noise. A goalie's seasons now inform each other through `career`.

Usage: python src/goalie_hier.py
"""
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm

import goalie_eval as ge

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "goalie_hier.parquet"
LEAFS_OUT = ROOT / "reports" / "leafs_goalies_hier.csv"
SEED, CHAINS, TUNE, DRAWS = 42, 4, 2000, 2000  # D41, fixed
MAX_RHAT, MIN_ESS = 1.01, 400
TARGET_ACCEPTS = (0.95, 0.99)  # Manager OK (option 1): sampler step-size setting only, tried in this order
BIG_MOVE = 15
LEAFS_CAREER = ("Woll", "Stolarz", "Samsonov", "Hildeby")


def make_rows(preds: pd.DataFrame) -> pd.DataFrame:
    """One row per goalie-season: y and se in goals above the average goalie per 100 shots."""
    gs = ge.build_goalie_season(preds)
    p = preds[ge.P_COL]
    var = (p * (1 - p)).groupby([preds["goalie_id"], preds["season"]]).sum().rename("var").reset_index()
    g = gs.merge(var, on=["goalie_id", "season"], validate="one_to_one")
    g["y"] = 100 * (g["gsax_raw"] - g["league_mean_gsax"]) / g["shots_faced"]
    g["se"] = 100 * np.sqrt(g["var"]) / g["shots_faced"]
    return g


def fit_hier(rows: pd.DataFrame, seed: int = SEED, chains: int = CHAINS, tune: int = TUNE,
             draws: int = DRAWS, progressbar: bool = False, target_accept: float = TARGET_ACCEPTS[0]):
    """rows needs goalie_id, y, se. Returns arviz InferenceData: tau_career, tau_season,
    career (dim goalie), wobble and level = career + wobble (dim obs, same order as rows)."""
    goalies, gi = np.unique(rows["goalie_id"].to_numpy(), return_inverse=True)
    coords = {"goalie": goalies, "obs": np.arange(len(rows))}
    with pm.Model(coords=coords):
        tau_career = pm.HalfNormal("tau_career", 1)
        tau_season = pm.HalfNormal("tau_season", 1)
        career_raw = pm.Normal("career_raw", 0, 1, dims="goalie")
        wobble_raw = pm.Normal("wobble_raw", 0, 1, dims="obs")
        career = pm.Deterministic("career", tau_career * career_raw, dims="goalie")
        wobble = pm.Deterministic("wobble", tau_season * wobble_raw, dims="obs")
        level = pm.Deterministic("level", career[gi] + wobble, dims="obs")
        pm.Normal("y", level, rows["se"].to_numpy(), observed=rows["y"].to_numpy(), dims="obs")
        return pm.sample(draws=draws, tune=tune, chains=chains, random_seed=seed,
                         progressbar=progressbar, target_accept=target_accept)


def fit_checks(idata) -> dict:
    """D41 pass line: 0 divergences, every R-hat < 1.01, every bulk ESS >= 400."""
    names = ["tau_career", "tau_season", "career_raw", "wobble_raw"]
    rhat = az.rhat(idata, var_names=names)
    ess = az.ess(idata, var_names=names, method="bulk")
    div = int(idata.sample_stats["diverging"].sum())
    max_rhat = float(max(rhat[v].max() for v in names))
    min_ess = float(min(ess[v].min() for v in names))
    return {"divergences": (div, div == 0), "max_rhat": (max_rhat, max_rhat < MAX_RHAT),
            "min_bulk_ess": (min_ess, min_ess >= MIN_ESS)}


def summarise(rows: pd.DataFrame, idata, min_shots: int = ge.MIN_SHOTS):
    """Goalie-season table (goals above average, 95% range, rank, verdict) and per-goalie career."""
    lvl = idata.posterior["level"].stack(s=("chain", "draw")).to_numpy()  # obs x samples
    scale = (rows["shots_faced"].to_numpy() / 100)[:, None]
    goals = lvl * scale
    out = rows[["goalie_id", "season", "team", "shots_faced"]].copy()
    out["hier_above_avg"] = goals.mean(axis=1)
    out["hier_low"], out["hier_high"] = np.quantile(goals, [0.025, 0.975], axis=1)
    out["hier_rank"] = (out["hier_above_avg"].where(out["shots_faced"] >= min_shots)
                        .groupby(out["season"]).rank(ascending=False, method="min").astype("Int64"))
    out["hier_verdict"] = np.select([out["hier_high"] < 0, out["hier_low"] > 0],
                                    ["range below average", "range above average"], "range includes average")
    car = idata.posterior["career"].stack(s=("chain", "draw")).to_numpy()
    ids = idata.posterior["goalie"].to_numpy()
    career = pd.DataFrame({"goalie_id": ids, "career_per100": car.mean(axis=1),
                           "career_low": np.quantile(car, 0.025, axis=1),
                           "career_high": np.quantile(car, 0.975, axis=1)})
    return out.merge(career, on="goalie_id"), career


def main() -> None:
    preds = pd.read_parquet(ge.OOS)
    rows = make_rows(preds)
    print(f"{len(rows)} goalie-seasons, {rows['goalie_id'].nunique()} goalies, seasons {sorted(rows['season'].unique())}")
    for target in TARGET_ACCEPTS:
        idata = fit_hier(rows, target_accept=target)
        checks = fit_checks(idata)
        print(f"\nFit checks (D41), target_accept {target}:")
        for name, (val, ok) in checks.items():
            print(f"  {name}: {val:.4g}  {'PASS' if ok else 'FAIL'}")
        if all(ok for _, ok in checks.values()):
            break
    else:
        raise SystemExit("STOP: a fit check failed at every target_accept. Tell the Manager.")

    for tau in ("tau_career", "tau_season"):
        d = idata.posterior[tau].to_numpy().ravel()
        print(f"  {tau}: {d.mean():.3f} goals per 100 shots (95% range {np.quantile(d, .025):.3f} to {np.quantile(d, .975):.3f})")

    hier, career = summarise(rows, idata)
    hier.to_parquet(OUT, index=False)

    cur = rows[["goalie_id", "season", "above_avg", "above_low", "above_high", "league_rank"]]
    both = hier.merge(cur, on=["goalie_id", "season"], validate="one_to_one")
    ranked = both[both["league_rank"].notna()]
    print("\nHierarchical vs current ranks (500+ shots):")
    for season, h in ranked.groupby("season"):
        rho = h["above_avg"].corr(h["hier_above_avg"], method="spearman")
        moves = (h["hier_rank"] - h["league_rank"]).astype(int)
        print(f"  {season}: {len(h)} goalies, Spearman {rho:.3f}, move {BIG_MOVE}+ places: {int((moves.abs() >= BIG_MOVE).sum())}")
    ranked = ranked.assign(move=(ranked["hier_rank"] - ranked["league_rank"]).astype(int))
    big = ranked[ranked["move"].abs() >= BIG_MOVE].sort_values(["season", "move"])
    if len(big):
        names = ge.goalie_names(set(big["goalie_id"]), sorted(big["season"].unique()))
        big = big.assign(name=big["goalie_id"].map(names))
        print(f"\nGoalies moving {BIG_MOVE}+ places (move > 0 = hierarchical ranks them worse):\n",
              big[["name", "season", "shots_faced", "league_rank", "hier_rank", "move", "above_avg", "hier_above_avg"]]
              .round(1).to_string(index=False))

    lt = ge.leafs_table(rows, preds, ge.MIN_SHOTS)[["name", "goalie_id", "season", "tor_shots", "shots_faced",
                                                      "above_avg", "above_low", "above_high", "league_rank", "verdict"]]
    t = lt.merge(hier[["goalie_id", "season", "hier_above_avg", "hier_low", "hier_high", "hier_rank",
                       "hier_verdict", "career_per100", "career_low", "career_high"]], on=["goalie_id", "season"])
    t = t.sort_values(["season", "name"])
    LEAFS_OUT.parent.mkdir(exist_ok=True)
    t.to_csv(LEAFS_OUT, index=False)
    show = ["name", "season", "tor_shots", "above_avg", "above_low", "above_high", "league_rank", "verdict",
            "hier_above_avg", "hier_low", "hier_high", "hier_rank", "hier_verdict"]
    print("\nLeafs goalies, current method vs hierarchical (goals above the average goalie, 95% range):\n",
          t[show].round(1).to_string(index=False))
    car = t[t["name"].str.contains("|".join(LEAFS_CAREER))].drop_duplicates("goalie_id")
    car = car.assign(career_goals_per_1000=10 * car["career_per100"], low_1000=10 * car["career_low"],
                     high_1000=10 * car["career_high"])
    print("\nCareer level (goals above average per 1,000 shots, 95% range):\n",
          car[["name", "career_goals_per_1000", "low_1000", "high_1000"]].round(1).to_string(index=False))
    print(f"\nWrote {OUT} and {LEAFS_OUT}")


if __name__ == "__main__":
    main()
