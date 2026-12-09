"""W3-B6 (D95): the Poisson engine, frozen and recorded live. RESEARCH ONLY: it never replaces V5.

  python src/engine_predict.py --fit            once: fit on the 2025-26 games, write live/engine/engine_2026.json (refuses to overwrite)
  python src/engine_predict.py [--today DATE]   every morning: today's games (New York date, as live_predict.py), appended to
                                                live/engine_predictions.csv: game_id, made_at_utc, lambda_home, lambda_away, p_home, p_ot

Same recipe as the walk-forward engine (`poisson_engine.fit` / `price`) with the V5 ratings (W = 40, K = 20, earlier days only, D62 cut as live_predict).
The two goal rates fix P(over) for ANY line later (`p_over`), so no line is ever read by this code. One row per game, ever.
Refit in September 2027 with the same recipe (D95).
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_predict as lp
import poisson_engine as pe

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
COLS = ["game_id", "made_at_utc", "lambda_home", "lambda_away", "p_home", "p_ot"]


def model_path(season: int, live=LIVE) -> Path:
    return Path(live) / "engine" / f"engine_{season}.json"


def predict_rates(hist: pd.DataFrame, sched: pd.DataFrame, params: dict) -> pd.DataFrame:
    """lambda_home, lambda_away, p_home, p_ot for the scheduled games, from earlier games of the season only (the V5 rating code)."""
    F = lp.features_for(hist, sched).loc[sched["game_id"]]
    t = pe.price(F["home_exp"].to_numpy(), F["away_exp"].to_numpy(), params)
    t.index = sched["game_id"].to_numpy()
    return t


def p_over(lambda_home, lambda_away, line, params=None, live=LIVE) -> np.ndarray:
    """Engine P(total goals > line) from the recorded rates (a total equal to an integer line is not 'over'). Totals count an overtime goal, not a shootout goal."""
    if params is None:
        params = json.loads(model_path(2026, live).read_text())["params"]
    out = pe.price_rates(np.atleast_1d(lambda_home), np.atleast_1d(lambda_away), params, lines=(line,))
    return out[f"p_over_{line}"].to_numpy()


def fit_model(live=LIVE, season=2026, ctx=None):
    path = model_path(season, live)
    if path.exists():
        sys.exit(f"STOP: {path} exists. The engine is fitted once (D95).")
    import v5_walkforward as wf
    ctx = ctx or wf.load_context()
    fit = pe.regulation_goals(ctx.games[ctx.games["season"] == season - 1])
    params = pe.fit(ctx.F, fit)
    model = {"model_version": f"engine-{season}", "season": season, "W": lp.W, "K": lp.K, "fit_season": season - 1, "params": params,
             "git_commit": lp.git_commit(), "fitted_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(model, indent=1) + "\n")
    print(json.dumps(model, indent=1))
    return model


def append_engine(live=LIVE, now=None, today=None):
    live = Path(live)
    now = now or datetime.now(timezone.utc)
    today = (today or pd.Timestamp(now).tz_convert(ZoneInfo("America/New_York")).date()).isoformat()
    hist = pd.read_csv(live / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(live / "schedule.csv", dtype={"game_id": str, "game_date": str})
    out_path = live / "engine_predictions.csv"
    done = set(pd.read_csv(out_path, dtype={"game_id": str})["game_id"]) if out_path.exists() else set()
    hist = hist[hist["game_date"] < today]  # same-day games never count (D62)
    start = pd.to_datetime(sched["start_utc"], utc=True)
    ok = ((sched["game_date"] == today) & sched["game_id"].map(lp.is_regular) & ~sched["game_id"].isin(done) & ~sched["game_id"].isin(hist["game_id"])
          & (start > pd.Timestamp(now)))  # never after puck drop
    todo = sched[ok].sort_values(["game_date", "game_id"])
    made = pd.Timestamp(now).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for season, grp in todo.groupby(todo["game_id"].map(lp.season_of)):
        mp = model_path(season, live)
        if not mp.exists():
            print(f"no engine for season {season} ({mp.name}): {len(grp)} games skipped")
            continue
        grp = grp.reset_index(drop=True)
        t = predict_rates(hist, grp, json.loads(mp.read_text())["params"])
        rows.append(pd.DataFrame({"game_id": grp["game_id"], "made_at_utc": made, "lambda_home": np.round(t["lam_home"].to_numpy(), 6),
                                  "lambda_away": np.round(t["lam_away"].to_numpy(), 6), "p_home": np.round(t["p_home"].to_numpy(), 6),
                                  "p_ot": np.round(t["p_ot"].to_numpy(), 6)}))
    if not rows:
        print("no new engine predictions")
        return 0
    out = pd.concat(rows, ignore_index=True)[COLS]
    out.to_csv(out_path, mode="a", header=not out_path.exists(), index=False)  # append only
    print(f"appended {len(out)} engine predictions to {out_path}")
    return len(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--today", type=date.fromisoformat, default=None, help="default: today in New York")
    a = ap.parse_args()
    fit_model() if a.fit else append_engine(today=a.today)
