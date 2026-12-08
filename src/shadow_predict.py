"""V6-B1 (D73): three shadow models run next to the V5 main model. Frozen once, never swapped before Version 7.

  python src/shadow_predict.py --fit            once: write live/shadow/{recal,more,elo}.json (refuses to overwrite)
  python src/shadow_predict.py [--today DATE]   every morning: today's games (New York date, as live_predict.py), one row per
                                                game per model appended to live/shadow_predictions.csv

recal  the main V5 recipe, then a fixed logistic recalibration: a, b from the main recipe's 2025-26 walk-forward predictions
       (the 'home' fix) vs outcomes. Live p = expit(a + b logit(p_main)); p_main is computed fresh from live/model_2026.json.
more   the main recipe with its two xG coefficients fitted on 2024-25 + 2025-26 games; intercept the same as V5 (logit 0.5423).
elo    V4 frozen Elo (K 16, home 20, reversion 0.4). Saved ratings = every game to the END of 2025-26, with the season-start
       reversion for 2026-27 NOT yet applied (ratings_season = 2025, reversion_applied = false). Each morning the 2026-27 ratings
       are rebuilt from those plus live/results.csv games on strictly earlier days; the reversion is applied once, at the season start.
The V5 files (live/predictions.csv, live/model_2026.json) are only read, never written. No price file is read.
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_elo as ge
import live_predict as lp
import v5_fixes as fx

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
MODELS = ("recal", "more", "elo")
SHADOW_COLS = ["game_id", "model", "p_home", "made_at_utc"]
ELO_SETTINGS = dict(K=16, HOME=20, REVERT=0.4)  # V4 frozen (D50, D73); --fit checks them against game_elo.fit_settings
CLIP = 1e-6


def shadow_path(name: str, live=LIVE) -> Path:
    return Path(live) / "shadow" / f"{name}.json"


# ---- the three recipes (shared by --fit, the nightly run and the replay tests) ----
def recal_apply(p_main, a: float, b: float):
    return expit(a + b * logit(np.clip(p_main, CLIP, 1 - CLIP)))


def more_model(season: int, coef, intercept: float) -> dict:
    return {"season": season, "coef": {"home_exp": float(coef[0]), "away_exp": float(coef[1])}, "intercept": float(intercept)}


def elo_prob(rating: dict, home, away, HOME: float) -> float:
    rh, ra = rating.get(home, ge.START), rating.get(away, ge.START)
    return 1 / (1 + 10 ** (-(rh + HOME - ra) / 400))


def elo_ratings_before(model: dict, results: pd.DataFrame, season: int, today: str) -> dict:
    """Ratings with every season-`season` result dated before `today` applied, and the season-start reversion applied once."""
    K, HOME, REVERT = model["K"], model["HOME"], model["REVERT"]
    rating = {int(t): r for t, r in model["ratings"].items()}
    saved_season = model["ratings_season"]
    r = results[(results["season"] == season) & (results["game_date"] < today)]
    if len(r):
        _, rating = ge.run_elo(r, K, HOME, REVERT, rating0=rating, season0=saved_season)  # reverts at the first 2026-27 game
    elif saved_season != season:
        rating = {t: x + REVERT * (ge.START - x) for t, x in rating.items()}
    return rating


# ---- fit once ----
def fit_all(live=LIVE, ctx=None, games=None):
    live = Path(live)
    paths = {m: shadow_path(m, live) for m in MODELS}
    if any(p.exists() for p in paths.values()):
        sys.exit(f"STOP: {[str(p) for p in paths.values() if p.exists()]} exist. The shadow models are fitted once (D73).")
    import v5_walkforward as wf
    ctx = ctx or wf.load_context()
    games = games if games is not None else pd.read_parquet(wf.GAMES_PATH)
    stamp = {"git_commit": lp.git_commit(), "fitted_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    main = json.loads((live / "model_2026.json").read_text())
    out = {}
    # recal: main recipe's 2025-26 walk-forward predictions (the 'home' fix) vs outcomes
    p = fx.make_predict(("home",))(ctx, 2025)
    y = ctx.games.set_index("game_id").loc[p.index, "home_win"].to_numpy(int)
    a, b = fx.calibration_map(y, p.to_numpy())
    out["recal"] = {"model": "recal", "season": 2026, "a": a, "b": b, "fit_games": int(len(y)), "fit_seasons": [2025],
                    "main_model": main["model_version"], "note": "live p = expit(a + b*logit(p_main)); p_main from live/model_2026.json", **stamp}
    # more: coefficients on 2024-25 + 2025-26, V5 intercept
    fit = ctx.games[ctx.games["season"].isin([2024, 2025])]
    offset = fx.home_offset(ctx, 2026)
    assert abs(offset - main["intercept"]) < 1e-9, "intercept differs from the V5 model"
    coef = lp.fit_coefficients(ctx.F, fit, offset)
    out["more"] = {"model": "more", "season": 2026, "coef": {"home_exp": float(coef[0]), "away_exp": float(coef[1])}, "intercept": float(offset),
                   "fit_games": int(len(fit)), "fit_seasons": [2024, 2025], "W": lp.W, "K": lp.K, **stamp}
    # elo: V4 frozen settings, every game to the end of 2025-26; reversion for 2026-27 NOT applied yet
    best, _ = ge.fit_settings(games[games["season"] < 2023])
    assert {k: float(best[k]) for k in ELO_SETTINGS} == {k: float(v) for k, v in ELO_SETTINGS.items()}, f"Elo settings changed: {best}"
    done = games[games["season"] <= 2025]
    _, rating = ge.run_elo(done, **ELO_SETTINGS)
    out["elo"] = {"model": "elo", **ELO_SETTINGS, "ratings_season": 2025, "reversion_applied": False,
                  "ratings": {str(t): float(r) for t, r in sorted(rating.items())}, "fit_games": int(len(done)),
                  "note": "ratings after the last 2025-26 game; the 2026-27 season-start reversion is applied by the nightly code", **stamp}
    (live / "shadow").mkdir(exist_ok=True)
    for m, d in out.items():
        paths[m].write_text(json.dumps(d, indent=1) + "\n")
    print(json.dumps({k: ({kk: vv for kk, vv in v.items() if kk != "ratings"}) for k, v in out.items()}, indent=1))
    print(f"elo: {len(out['elo']['ratings'])} team ratings, mean {np.mean(list(rating.values())):.2f}")
    return out


# ---- every morning ----
def append_shadow(live=LIVE, now=None, today=None):
    live = Path(live)
    now = now or datetime.now(timezone.utc)
    today = (today or pd.Timestamp(now).tz_convert(ZoneInfo("America/New_York")).date()).isoformat()
    hist = pd.read_csv(live / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(live / "schedule.csv", dtype={"game_id": str, "game_date": str})
    results = pd.read_csv(live / "results.csv", dtype={"game_id": str, "game_date": str})
    out_path = live / "shadow_predictions.csv"
    done = set(map(tuple, pd.read_csv(out_path, dtype={"game_id": str})[["game_id", "model"]].to_numpy())) if out_path.exists() else set()
    hist = hist[hist["game_date"] < today]
    start = pd.to_datetime(sched["start_utc"], utc=True)
    todo = sched[(sched["game_date"] == today) & sched["game_id"].map(lp.is_regular) & ~sched["game_id"].isin(hist["game_id"])
                 & (start > pd.Timestamp(now))].sort_values(["game_date", "game_id"])
    made = pd.Timestamp(now).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for season, grp in todo.groupby(todo["game_id"].map(lp.season_of)):
        grp = grp.reset_index(drop=True)
        for m in MODELS:
            mp = shadow_path(m, live)
            if not mp.exists():
                print(f"no {m}.json: {m} skipped")
                continue
            model = json.loads(mp.read_text())
            if model.get("season", model.get("ratings_season", 0) + 1) != season:
                print(f"{m} is for another season: skipped")
                continue
            new = grp[[(g, m) not in done for g in grp["game_id"]]].reset_index(drop=True)
            if new.empty:
                continue
            if m == "elo":
                r = elo_ratings_before(model, results, season, today)
                p = np.array([elo_prob(r, h, a, model["HOME"]) for h, a in zip(new["home_id"], new["away_id"])])
            else:
                main = json.loads((live / f"model_{season}.json").read_text())  # read only
                if m == "recal":
                    p = recal_apply(lp.predict_batch(hist, new, main), model["a"], model["b"])
                else:
                    p = lp.predict_batch(hist, new, model)
            rows.append(pd.DataFrame({"game_id": new["game_id"], "model": m, "p_home": np.round(p, 6), "made_at_utc": made}))
    if not rows:
        print("no new shadow predictions")
        return 0
    out = pd.concat(rows, ignore_index=True)[SHADOW_COLS]
    out.to_csv(out_path, mode="a", header=not out_path.exists(), index=False)  # append only
    print(f"appended {len(out)} shadow predictions to {out_path}")
    return len(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--today", type=date.fromisoformat, default=None, help="default: today in New York")
    a = ap.parse_args()
    fit_all() if a.fit else append_shadow(today=a.today)
