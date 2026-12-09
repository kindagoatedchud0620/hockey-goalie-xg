"""W2-B1 (D82 L78): "why this pick". Splits one stored V5 prediction into its parts.

  python src/why_pick.py GAME_ID

The V5 recipe is logit(p_home) = intercept + c_home x home_exp + c_away x away_exp (live/model_2026.json), where home_exp is the home side's
expected xG (its own attack + the opponent's leakiness - the league mean) from ratings built on EARLIER days only, and away_exp likewise.
The three terms add up to the logit of the model's probability. The ratings are rebuilt with the same code and the same cut as the nightly
run (games dated before the game's day), so nothing here is a guess. The stored p_home is rounded to 6 decimals, so the parts match
it to about 2e-6 in logit (`rounding_gap`) and match the unrounded probability to 1e-12.
Reads live/predictions.csv, game_xg.csv and the frozen model file only. Writes nothing.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_predict as lp

LIVE = lp.LIVE


def why_pick(game_id, live=LIVE, pred=None, hist=None) -> dict:
    """The split for one predicted game. `pred` and `hist` can be passed in to avoid re-reading the files for many games."""
    live = Path(live)
    pred = pred if pred is not None else pd.read_csv(live / "predictions.csv", dtype={"game_id": str})
    row = pred[pred["game_id"] == str(game_id)]
    if row.empty:
        raise KeyError(f"game {game_id} has no stored prediction")
    row = row.iloc[0]
    mp = lp.model_path(lp.season_of(game_id), live)
    model = json.loads(mp.read_text())
    hist = hist if hist is not None else pd.read_csv(live / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.DataFrame([{"game_id": row["game_id"], "game_date": row["game_date"], "start_utc": row["start_utc"],
                           "home_id": row["home_id"], "away_id": row["away_id"]}])
    F = lp.features_for(hist[hist["game_date"] < row["game_date"]], sched).loc[row["game_id"]]   # the nightly run's cut
    c = model["coef"]
    parts = {"intercept": float(model["intercept"]), "home_rating": float(c["home_exp"] * F["home_exp"]),
             "away_rating": float(c["away_exp"] * F["away_exp"])}
    total = sum(parts.values())
    p_parts = float(expit(total))
    stored = float(row["p_home"])
    return {"game_id": str(game_id), "game_date": row["game_date"], "home_id": int(row["home_id"]), "away_id": int(row["away_id"]),
            "model_version": row["model_version"], "home_exp": float(F["home_exp"]), "away_exp": float(F["away_exp"]),
            "coef_home": float(c["home_exp"]), "coef_away": float(c["away_exp"]), **parts, "logit": float(total),
            "p_from_parts": p_parts, "stored_p_home": stored, "rounding_gap": float(total - logit(stored)),
            "text": (f"Home chance {stored:.1%}. Starts from the home-ice intercept {parts['intercept']:+.3f}, then the home team's rating "
                     f"{parts['home_rating']:+.3f} and the away team's rating {parts['away_rating']:+.3f} (logit scale; they add to {total:+.3f}).")}


if __name__ == "__main__":
    print(json.dumps(why_pick(sys.argv[1]), indent=1))
