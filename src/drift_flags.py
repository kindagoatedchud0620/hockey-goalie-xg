"""W2-B1 part 3 (D82 K69): drift watchdog. Flags game days whose shots per team-game, goal rate or rating spread fall outside their
1st to 99th percentile range over 2021-22 to 2025-26. INFORMATION ONLY: it never touches a prediction, a model or a file in live/.

  python src/drift_flags.py

Inputs come from A's W2-A3 (`drift_inputs.drift_inputs()`): one row per game day of the live season and the stored ranges.
A day counts only when it has enough games (5) and, for the rating spread, is not one of the first 20 game days of a season (the spread is
small by construction then). Light days and warm-up days are never flagged. About 2 in 100 normal days fall outside a 1st to 99th range, so
ONE flagged day means nothing. `watch` is set for a metric when at least WATCH_MIN of its last WATCH_DAYS counted days are outside on the
SAME side (rule fixed before any live data). A watch says "look at the data feed or the league's play", never "retrain".
Season-level shifts are real (shots per team-game fell from 31.4 in 2021-22 to 27.6 in 2025-26), so a season sitting near an edge of the
five-season range is normal; the watch rule catches a run of days, not a level.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_inputs as di

LIVE = di.LIVE
WATCH_DAYS, WATCH_MIN = 7, 3
LABELS = {"shots_per_team_game": "shots per team per game", "goal_rate": "goal rate per shot", "rating_spread": "spread of team ratings"}


def flag_days(daily: pd.DataFrame, ranges: dict) -> pd.DataFrame:
    """Adds, for each metric, `<m>_counted` (the day may be judged) and `<m>_flag` ('low', 'high' or '')."""
    out = daily.copy()
    for m in di.METRICS:
        counted = out["enough_games"].astype(bool) & out[m].notna()
        if m == "rating_spread":
            counted &= ~out["warm_up"].astype(bool)
        out[f"{m}_counted"] = counted
        out[f"{m}_flag"] = np.where(counted & (out[m] < ranges[m]["p01"]), "low", np.where(counted & (out[m] > ranges[m]["p99"]), "high", ""))
    return out


def summarize(flags: pd.DataFrame, ranges: dict) -> dict:
    res = {}
    for m in di.METRICS:
        c = flags[flags[f"{m}_counted"]]
        last = c.tail(WATCH_DAYS)[f"{m}_flag"]
        side = max(("low", "high"), key=lambda s: int((last == s).sum()))
        res[m] = {"label": LABELS[m], "range": (ranges[m]["p01"], ranges[m]["p99"]), "counted_days": int(len(c)),
                  "days_outside": int((c[f"{m}_flag"] != "").sum()), "latest_value": float(c[m].iloc[-1]) if len(c) else None,
                  "latest_date": c["game_date"].iloc[-1] if len(c) else None,
                  "last_days_outside_same_side": int((last == side).sum()), "last_days_counted": int(len(last)),
                  "watch": bool((last == side).sum() >= WATCH_MIN)}
    return res


def drift_flags(live=LIVE) -> dict:
    """{'status': 'no data yet' | 'ok' | 'watch', 'metrics': {...}, 'days': per-day frame, 'note': str}. Never raises for missing data."""
    live = Path(live)
    if not (live / "game_shots.csv").exists():
        return {"status": "no data yet", "metrics": {}, "days": pd.DataFrame(),
                "note": "live/game_shots.csv does not exist yet; the nightly run writes it. Nothing to watch."}
    daily, ranges = di.drift_inputs(live)
    flags = flag_days(daily, ranges)
    metrics = summarize(flags, ranges)
    if all(v["counted_days"] == 0 for v in metrics.values()):
        return {"status": "no data yet", "metrics": metrics, "days": flags,
                "note": "No game day with enough games (5, and past the 20-day warm-up for the rating spread) yet."}
    watch = [v["label"] for v in metrics.values() if v["watch"]]
    return {"status": "watch" if watch else "ok", "metrics": metrics, "days": flags,
            "note": (f"Watch: {', '.join(watch)}: at least {WATCH_MIN} of the last {WATCH_DAYS} counted days outside the 1st to 99th range on one side. "
                     "Information only." if watch else f"No metric has {WATCH_MIN} of its last {WATCH_DAYS} counted days outside its range. "
                     "A single day outside is expected about 2 times in 100.")}


def main(live=LIVE):
    r = drift_flags(live)
    print(f"Drift watchdog (information only): {r['status']}. {r['note']}")
    for v in r["metrics"].values():
        if v["counted_days"]:
            print(f"  {v['label']}: latest {v['latest_value']:.4f} on {v['latest_date']}, range {v['range'][0]:.4f} to {v['range'][1]:.4f}; "
                  f"{v['days_outside']} of {v['counted_days']} counted days outside; last {v['last_days_counted']} days: {v['last_days_outside_same_side']} on one side")
    return r


if __name__ == "__main__":
    main()
