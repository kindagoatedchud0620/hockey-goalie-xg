"""V4-B2 rung 3 (D50): Bayesian Poisson goals model, refitted every 7 days on past games only.

  python src/game_poisson.py            all weekly fits for 2024-25 (a few minutes)
  python src/game_poisson.py --weeks 2  quick check: first 2 weeks only (writes nothing)

Regulation goals: home ~ Poisson(exp(base + home + attack[home] - defense[away])),
                  away ~ Poisson(exp(base + attack[away] - defense[home])).
attack and defense are per team, partially pooled (non-centred, HalfNormal spread). A game that went to overtime or a
shootout was tied after regulation, so its regulation score is the loser's score for both sides (the final score gives
the winner one extra goal). P(home wins) = P(home goals > away goals) + P(tie) x home OT/SO win rate of past games.
Window k covers 7 days starting at the first game of 2024-25. It is predicted by a model fitted on every game from the
start of 2023-24 up to the day BEFORE that window (so 2023-24 plus earlier 2024-25 weeks). Same data as rung 2.
Reads games only through load_games_dev(): the held-out season's results are never loaded. Writes pred_poisson.parquet.
"""
import sys
from pathlib import Path

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_games import load_games_dev

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "pred_poisson.parquet"
FITS_OUT = ROOT / "data" / "processed" / "poisson_fits.csv"
TRAIN_START_SEASON, PREDICT_SEASON = 2023, 2024
CHAINS, TUNE, DRAWS, SEED, TARGET_ACCEPT = 4, 1000, 1000, 42, 0.95
MAX_RHAT, MIN_ESS = 1.01, 400  # D41 thresholds
MAX_GOALS = 20  # regulation goals counted when turning rates into win chances
PARAMS = ["base", "home", "sigma_att", "sigma_def", "att_raw", "def_raw"]


def regulation_goals(games: pd.DataFrame) -> pd.DataFrame:
    """Add reg_home / reg_away. OT and SO games were tied after regulation: take one goal off the winner."""
    extra = games["end_type"].isin(["OT", "SO"])
    g = games.copy()
    g["reg_home"] = g["home_goals"] - (extra & g["home_win"]).astype(int)
    g["reg_away"] = g["away_goals"] - (extra & ~g["home_win"]).astype(int)
    assert (g.loc[extra, "reg_home"] == g.loc[extra, "reg_away"]).all(), "an OT/SO game was not tied in regulation"
    return g


def windows(games: pd.DataFrame, season: int = PREDICT_SEASON):
    """7-day windows over the predicted season: (start, games in window)."""
    s = games[games["season"] == season]
    start0 = pd.Timestamp(s["game_date"].min())
    ds = pd.to_datetime(s["game_date"])
    k = ((ds - start0).dt.days // 7).to_numpy()
    for i in sorted(set(k)):
        yield start0 + pd.Timedelta(days=7 * i), s[k == i]


def past_games(games: pd.DataFrame, window_start: pd.Timestamp) -> pd.DataFrame:
    """Everything the fit may see for a window: 2023-24 on, strictly before the window starts."""
    d = pd.to_datetime(games["game_date"])
    return games[(games["season"] >= TRAIN_START_SEASON) & (d < window_start)]


def fit(train: pd.DataFrame, team_index: dict, seed: int = SEED, chains=CHAINS, tune=TUNE, draws=DRAWS, target_accept=TARGET_ACCEPT):
    h = train["home_id"].map(team_index).to_numpy()
    a = train["away_id"].map(team_index).to_numpy()
    with pm.Model():
        base = pm.Normal("base", 1.1, 0.5)
        home = pm.Normal("home", 0, 0.2)
        sigma_att, sigma_def = pm.HalfNormal("sigma_att", 0.3), pm.HalfNormal("sigma_def", 0.3)
        att_raw = pm.Normal("att_raw", 0, 1, shape=len(team_index))
        def_raw = pm.Normal("def_raw", 0, 1, shape=len(team_index))
        att, dfn = sigma_att * att_raw, sigma_def * def_raw
        pm.Poisson("home_goals", pm.math.exp(base + home + att[h] - dfn[a]), observed=train["reg_home"].to_numpy())
        pm.Poisson("away_goals", pm.math.exp(base + att[a] - dfn[h]), observed=train["reg_away"].to_numpy())
        return pm.sample(draws=draws, tune=tune, chains=chains, random_seed=seed, progressbar=False,
                         target_accept=target_accept, compute_convergence_checks=False)


def fit_checks(idata) -> dict:
    div = int(idata.sample_stats["diverging"].sum())
    rhat = az.rhat(idata, var_names=PARAMS)
    ess = az.ess(idata, var_names=PARAMS, method="bulk")
    max_rhat = float(max(rhat[v].max() for v in PARAMS))
    min_ess = float(min(ess[v].min() for v in PARAMS))
    return {"divergences": div, "max_rhat": max_rhat, "min_bulk_ess": min_ess,
            "pass": div == 0 and max_rhat < MAX_RHAT and min_ess >= MIN_ESS}


def win_probability(lam_h: np.ndarray, lam_a: np.ndarray, p_home_extra: float) -> np.ndarray:
    """lam_*: (draws, games) regulation goal rates. Returns P(home wins), averaged over draws."""
    k = np.arange(MAX_GOALS + 1)[:, None, None]
    ph, pa = poisson.pmf(k, lam_h[None]), poisson.pmf(k, lam_a[None])  # (goals, draws, games)
    cdf_a = np.cumsum(pa, axis=0)
    p_win = (ph[1:] * cdf_a[:-1]).sum(axis=0)  # P(H = k) * P(A < k)
    p_tie = (ph * pa).sum(axis=0)
    return (p_win + p_tie * p_home_extra).mean(axis=0)


def predict(idata, games_w: pd.DataFrame, team_index: dict, p_home_extra: float) -> np.ndarray:
    post = idata.posterior

    def draws(name):  # (..., draws): chains and draws flattened
        return post[name].stack(s=("chain", "draw")).to_numpy()

    base, home = draws("base")[:, None], draws("home")[:, None]
    att = (draws("sigma_att")[None, :] * draws("att_raw")).T  # (draws, teams)
    dfn = (draws("sigma_def")[None, :] * draws("def_raw")).T
    h = games_w["home_id"].map(team_index).to_numpy()
    a = games_w["away_id"].map(team_index).to_numpy()
    lam_h = np.exp(base + home + att[:, h] - dfn[:, a])
    lam_a = np.exp(base + att[:, a] - dfn[:, h])
    return win_probability(lam_h, lam_a, p_home_extra)


def weekly_predictions(games: pd.DataFrame, season: int, max_weeks=None, verbose=True):
    """games: regulation_goals() output for 2023-24 up to `season`. One fit per 7-day window of `season`,
    each on games strictly before the window. Returns (predictions, fit log)."""
    teams = sorted(set(games["home_id"]) | set(games["away_id"]))
    team_index = {t: i for i, t in enumerate(teams)}
    preds, log = [], []
    for k, (start, w) in enumerate(windows(games, season)):
        if max_weeks is not None and k >= max_weeks:
            break
        train = past_games(games, start)
        assert pd.to_datetime(train["game_date"]).max() < start, "training game on or after the window start"
        extra = train[train["end_type"].isin(["OT", "SO"])]
        p_extra = float(extra["home_win"].mean())
        idata = fit(train, team_index)
        chk = fit_checks(idata)
        p = predict(idata, w, team_index, p_extra)
        preds.append(pd.DataFrame({"game_id": w["game_id"].to_numpy(), "p_home": p}))
        log.append({"week": k, "window_start": start.date(), "train_games": len(train), "games_predicted": len(w),
                    "home_ot_so_rate": round(p_extra, 4), **chk})
        if verbose:
            print(f"week {k:2d} {start.date()}  train {len(train):4d}  predict {len(w):3d}  div {chk['divergences']}  "
                  f"rhat {chk['max_rhat']:.4f}  ess {chk['min_bulk_ess']:.0f}  {'PASS' if chk['pass'] else 'FAIL'}", flush=True)
    return pd.concat(preds, ignore_index=True), pd.DataFrame(log)


def main(max_weeks=None):
    games = load_games_dev()
    games = regulation_goals(games[games["season"].isin([TRAIN_START_SEASON, PREDICT_SEASON])])
    preds, log = weekly_predictions(games, PREDICT_SEASON, max_weeks)
    fails = log[~log["pass"]]
    print(f"\nFit checks (D41): {len(log) - len(fails)} of {len(log)} weekly fits pass. "
          + ("All pass." if fails.empty else "FAILED weeks: " + ", ".join(map(str, fails["week"]))))
    if max_weeks is None:
        preds.to_parquet(OUT, index=False)
        log.to_csv(FITS_OUT, index=False)
        print(f"Wrote {OUT} ({len(preds)} games) and {FITS_OUT}")
        from runs_log import log_run
        log_run("game_poisson.py", {"train_start_season": TRAIN_START_SEASON, "predict_season": PREDICT_SEASON}, {"weekly_fits": len(log), "weekly_fits_passing": len(log) - len(fails)})
    return preds, log


if __name__ == "__main__":
    main(int(sys.argv[sys.argv.index("--weeks") + 1]) if "--weeks" in sys.argv else None)
