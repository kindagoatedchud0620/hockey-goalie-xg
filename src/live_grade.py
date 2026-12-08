"""V5-B3: D51 on every graded live game so far. A PROGRESS NUMBER ONLY until the end of 2027-28 (D58, D61).

  python src/live_grade.py

Graded game = a prediction in live/predictions.csv with a result in live/results.csv. Baseline per game = the home-win rate of
the season its model was fitted on (baseline_rate in live/model_<season>.json). D51 pooled over all graded games:
(1) log loss below the baseline and the 95% bootstrap range of the gap above 0; (2) calibration slope 0.8 to 1.2.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev

LIVE = Path(__file__).resolve().parent.parent / "live"
MIN_GAMES = 30  # below this a slope means nothing


def graded(live=LIVE) -> pd.DataFrame:
    p = pd.read_csv(live / "predictions.csv", dtype={"game_id": str})
    r = pd.read_csv(live / "results.csv", dtype={"game_id": str})[["game_id", "home_win"]]
    g = p.merge(r, on="game_id", how="inner")
    base = {v: json.loads((live / f"model_{v.split('-')[1]}.json").read_text())["baseline_rate"] for v in g["model_version"].unique()}
    g["base"] = g["model_version"].map(base)
    g["y"] = g["home_win"].astype(int)
    return g


def grade(g: pd.DataFrame) -> dict:
    y, p, b = g["y"].to_numpy(), g["p_home"].to_numpy(), g["base"].to_numpy()
    gap, lo, hi = ev.bootstrap_gap(y, p, b)
    slope = ev.calibration_slope(y, p)
    c1, c2 = bool(ev.log_loss(y, p) < ev.log_loss(y, b) and lo > 0), bool(0.8 <= slope <= 1.2)
    return {"games": len(y), "log_loss": ev.log_loss(y, p), "baseline_log_loss": ev.log_loss(y, b), "brier": ev.brier(y, p),
            "slope": slope, "gap": gap, "gap_low": lo, "gap_high": hi, "d51_1": c1, "d51_2": c2, "pass": c1 and c2}


def gaps(live=LIVE) -> dict:
    """Games that should have a prediction and do not. Since the first prediction's date: finished games with no prediction
    (a failed night), and games still on the schedule whose day has come but that are not predicted yet."""
    p = pd.read_csv(live / "predictions.csv", dtype={"game_id": str})
    r = pd.read_csv(live / "results.csv", dtype={"game_id": str})
    first = p["game_date"].min()
    missed = r[(r["game_date"] >= first) & ~r["game_id"].isin(p["game_id"])]
    sched = pd.read_csv(live / "schedule.csv", dtype={"game_id": str}) if (live / "schedule.csv").exists() else pd.DataFrame(columns=["game_id", "game_date"])
    reg = sched[sched["game_id"].str[4:6] == "02"]
    due = reg[(reg["game_date"] <= str(pd.Timestamp.now(tz="America/New_York").date())) & ~reg["game_id"].isin(p["game_id"])]
    return {"first_prediction_date": first, "finished_without_prediction": len(missed), "due_today_not_predicted": len(due)}


def main(live=LIVE):
    g = graded(live)
    print("PROGRESS ONLY. The real grade is at the end of 2027-28 (D58).")
    gp = gaps(live)
    print(f"GAPS since {gp['first_prediction_date']}: {gp['finished_without_prediction']} finished games with no prediction; "
          f"{gp['due_today_not_predicted']} scheduled games dated today or earlier with no prediction yet.")
    if len(g) < MIN_GAMES:
        print(f"{len(g)} graded games so far (need {MIN_GAMES} before a slope means anything).")
        return None
    s = grade(g)
    print(f"{s['games']} graded games | log loss {s['log_loss']:.5f} vs baseline {s['baseline_log_loss']:.5f} | Brier {s['brier']:.5f}")
    print(f"gap {s['gap']:+.5f}, 95% range {s['gap_low']:+.5f} to {s['gap_high']:+.5f} -> D51.1 {'PASS' if s['d51_1'] else 'FAIL'}")
    print(f"calibration slope {s['slope']:.3f} -> D51.2 {'PASS' if s['d51_2'] else 'FAIL'}")
    print(f"D51 so far: {'PASS' if s['pass'] else 'FAIL'}")
    return s


if __name__ == "__main__":
    main()
