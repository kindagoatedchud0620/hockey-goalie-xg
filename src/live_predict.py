"""V5-B3 (D58, D61): the frozen live recipe. Predicts the next day's games and appends them, never rewriting a row.

  python src/live_predict.py --fit    once: fit the 2026-27 coefficients on 2025-26 games, write live/model_2026.json
  python src/live_predict.py [--today YYYY-MM-DD]
                                      every morning: predict the games dated TODAY (New York) that have no prediction yet.
                                      Later days wait for their own morning so their ratings include every earlier game (D62).

Recipe (D61): xG logistic, W = 40, K = 20, ratings reset each season, built only from earlier games of that season
(live/game_xg.csv). Two xG coefficients fitted on the single full season before; intercept FIXED at the logit of the
home-win rate of the two full seasons before. Same functions as the walk-forward (v5_fixes), so the frozen recipe is
the tested one. Inputs from Engineer A: live/game_xg.csv, and live/schedule.csv with
game_id, game_date, start_utc, home_id, away_id (upcoming games). No betting prices anywhere.
"""
import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_xg_logit as gx
import v5_fixes as fx

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
W, K = 40, 20  # frozen (D54, D61)
PRED_COLS = ["game_id", "game_date", "start_utc", "home_id", "away_id", "p_home", "made_at_utc", "model_version"]
FEATURES = ["home_exp", "away_exp"]


def season_of(game_id) -> int:
    return int(str(game_id)[:4])


def is_regular(game_id) -> bool:
    return str(game_id)[4:6] == "02"


def model_path(season: int, live=LIVE) -> Path:
    return Path(live) / f"model_{season}.json"


# ---- the recipe: shared by the fit, the nightly prediction and the tests ----
def fit_coefficients(F: pd.DataFrame, fit_games: pd.DataFrame, offset: float) -> np.ndarray:
    return fx.fit_with_offset(F.loc[fit_games["game_id"]], fit_games["home_win"], offset)


def probabilities(F_rows: pd.DataFrame, coef, offset: float) -> np.ndarray:
    return expit(F_rows[FEATURES].to_numpy() @ np.asarray(coef) + offset)


def history_to_tg(hist: pd.DataFrame) -> pd.DataFrame:
    """live/game_xg.csv layout -> the team-game layout of game_xg_logit."""
    return hist.rename(columns={"team_id": "team", "opp_id": "opp"})[
        ["game_id", "season", "game_date", "team", "opp", "is_home", "xg_for", "xg_against"]].copy()


def upcoming_rows(sched: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for side, opp in (("home", "away"), ("away", "home")):
        t = sched[["game_id", "game_date", f"{side}_id", f"{opp}_id"]].rename(columns={f"{side}_id": "team", f"{opp}_id": "opp"})
        t["season"] = [season_of(g) for g in t["game_id"]]
        t["is_home"] = side == "home"
        t["xg_for"] = t["xg_against"] = np.nan  # unknown yet; ratings skip them
        rows.append(t)
    return pd.concat(rows, ignore_index=True)


def features_for(hist: pd.DataFrame, sched: pd.DataFrame) -> pd.DataFrame:
    """Matchup features of the scheduled games from earlier games of the same season only."""
    season = {season_of(g) for g in sched["game_id"]}
    assert len(season) == 1, "one season at a time"
    s = season.pop()
    past = history_to_tg(hist[hist["season"] == s])
    assert not set(past["game_id"]) & set(sched["game_id"]), "a scheduled game is already in the history"
    assert past.empty or str(past["game_date"].max()) < str(sched["game_date"].min()), "history reaches the scheduled day"
    tg = pd.concat([past, upcoming_rows(sched)], ignore_index=True).sort_values(["season", "game_date", "game_id"]).reset_index(drop=True)
    return gx.features(sched, gx.add_ratings(tg, W, K))


def predict_batch(hist: pd.DataFrame, sched: pd.DataFrame, model: dict) -> np.ndarray:
    assert all(season_of(g) == model["season"] for g in sched["game_id"]), "model is for another season"
    F = features_for(hist, sched)
    return probabilities(F.loc[sched["game_id"]], [model["coef"]["home_exp"], model["coef"]["away_exp"]], model["intercept"])


# ---- fit once ----
def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def fit_model(live=LIVE, season=2026, ctx=None):
    path = model_path(season, live)
    if path.exists():
        sys.exit(f"STOP: {path} exists. The model is fitted once (D61).")
    import v5_walkforward as wf
    ctx = ctx or wf.load_context()
    fit = ctx.games[ctx.games["season"] == season - 1]
    offset = fx.home_offset(ctx, season)
    coef = fit_coefficients(ctx.F, fit, offset)
    rate_pair = ctx.all_games[ctx.all_games["season"].isin([season - 2, season - 1])]["home_win"]
    model = {"model_version": f"v5-{season}", "season": season, "W": W, "K": K,
             "fit_season": season - 1, "fit_games": int(len(fit)),
             "coef": {"home_exp": float(coef[0]), "away_exp": float(coef[1])},
             "intercept": float(offset), "intercept_seasons": [season - 2, season - 1],
             "intercept_rate": float(rate_pair.mean()), "intercept_games": int(len(rate_pair)),
             "baseline_rate": float(fit["home_win"].mean()),  # D61: per-game baseline = home-win rate of the fit season
             "git_commit": git_commit(), "fitted_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path.write_text(json.dumps(model, indent=1) + "\n")
    print(json.dumps(model, indent=1))
    return model


# ---- every night ----
def append_predictions(live=LIVE, now=None, hist_path=None, sched_path=None, today=None):
    live = Path(live)
    now = now or datetime.now(timezone.utc)
    today = (today or pd.Timestamp(now).tz_convert(ZoneInfo("America/New_York")).date()).isoformat()
    hist = pd.read_csv(hist_path or live / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(sched_path or live / "schedule.csv", dtype={"game_id": str, "game_date": str})
    pred_path = live / "predictions.csv"
    done = set(pd.read_csv(pred_path, dtype={"game_id": str})["game_id"]) if pred_path.exists() else set()
    hist = hist[hist["game_date"] < today]  # same-day games never count (a same-day rerun may find some finished)
    start = pd.to_datetime(sched["start_utc"], utc=True)
    ok = (sched["game_date"] == today) & (sched["game_id"].map(is_regular) & ~sched["game_id"].isin(done) & ~sched["game_id"].isin(hist["game_id"])
          & (start > pd.Timestamp(now)))  # never after puck drop
    todo = sched[ok].sort_values(["game_date", "game_id"])
    rows = []
    for season, grp in todo.groupby(todo["game_id"].map(season_of)):
        mp = model_path(season, live)
        if not mp.exists():
            print(f"no model for season {season} ({mp.name}): {len(grp)} games skipped")
            continue
        model = json.loads(mp.read_text())
        for day, d in grp.groupby("game_date"):  # one day at a time: ratings use strictly earlier days
            p = predict_batch(hist, d.reset_index(drop=True), model)
            rows.append(pd.DataFrame({"game_id": d["game_id"].to_numpy(), "game_date": d["game_date"].to_numpy(),
                                      "start_utc": d["start_utc"].to_numpy(), "home_id": d["home_id"].to_numpy(),
                                      "away_id": d["away_id"].to_numpy(), "p_home": np.round(p, 6),
                                      "made_at_utc": pd.Timestamp(now).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                      "model_version": model["model_version"]}))
    if not rows:
        print("no new games to predict")
        return 0
    out = pd.concat(rows, ignore_index=True)[PRED_COLS]
    out.to_csv(pred_path, mode="a", header=not pred_path.exists(), index=False)  # append only
    print(f"appended {len(out)} predictions to {pred_path}")
    return len(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--today", type=date.fromisoformat, default=None, help="default: today in New York")
    a = ap.parse_args()
    fit_model() if a.fit else append_predictions(today=a.today)
