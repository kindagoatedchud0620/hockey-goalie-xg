"""Match MoneyPuck shots to our shots on goal (V2, D39). Benchmark only, never training input.

Key = (game number, period, seconds since game start, shooter id). Several shots can share a
key (rebounds in one second), so the n-th shot of a key on our side pairs with the n-th on
theirs: one-to-one, no shot matches twice. Seasons 2022-2024 only; the held-out season is never read.

Writes data/processed/moneypuck_matched.parquet. `p_boost_cal` is filled for 2023 and 2024
only (2022 has no honest prediction; it is there to fit B's conversion).

Usage: python src/moneypuck_match.py
"""
from pathlib import Path

import pandas as pd

import split

ROOT = Path(__file__).resolve().parent.parent
MP_DIR = ROOT / "data" / "external" / "moneypuck"
PROC = ROOT / "data" / "processed"
OUT = PROC / "moneypuck_matched.parquet"
SEASONS = (2022, 2023, 2024)
PRED_SEASONS = (2023, 2024)
MIN_MATCH_RATE = 0.95  # D39: under this in any season, stop and tell the Manager
OUR_COLS = ["shot_id", "game_id", "season", "is_goal", "goalie_id", "defending_team_id"]


def load_moneypuck(season: int) -> pd.DataFrame:
    """MoneyPuck regular-season shots on goal, no empty net, no shootout (period 5)."""
    d = pd.read_csv(MP_DIR / f"shots_{season}.csv", low_memory=False,
                    usecols=["shotID", "game_id", "period", "time", "shooterPlayerId", "goal",
                             "xGoal", "shotWasOnGoal", "shotOnEmptyNet", "isPlayoffGame"])
    keep = (d["isPlayoffGame"] == 0) & (d["shotWasOnGoal"] == 1) & (d["shotOnEmptyNet"] == 0) & (d["period"] <= 4)
    d = d[keep]
    if d["shooterPlayerId"].isna().any():  # cannot be matched on shooter: drop and say so
        print(f"  {season}: dropped {int(d['shooterPlayerId'].isna().sum())} MoneyPuck shots with no shooter id")
        d = d[d["shooterPlayerId"].notna()]
    d = d.sort_values("shotID")
    return pd.DataFrame({"game_no": d["game_id"].astype(int), "period": d["period"].astype(int),
                         "secs": d["time"].astype(int), "shooter_id": d["shooterPlayerId"].astype("int64"),
                         "mp_is_goal": d["goal"].astype(bool), "mp_xgoal": d["xGoal"]}).reset_index(drop=True)


def match_shots(ours: pd.DataFrame, mp: pd.DataFrame) -> pd.DataFrame:
    """One season. ours: shot_id, game_id (text, 10 digits), period, game_seconds, shooter_id (+ others).
    mp: game_no, period, secs, shooter_id, mp_is_goal, mp_xgoal. Returns our matched shots plus mp columns."""
    key = ["game_no", "period", "secs", "shooter_id"]
    a = ours.sort_values("shot_id").assign(game_no=lambda d: d["game_id"].astype(int) % 100000,
                                           secs=lambda d: d["game_seconds"])
    a["nth"] = a.groupby(key).cumcount()
    b = mp.assign(nth=mp.groupby(key).cumcount())
    return a.merge(b, on=key + ["nth"], how="inner", validate="one_to_one").drop(columns=["game_no", "secs", "nth"])


def main() -> None:
    dev = split.load_dev()  # dev seasons only: held-out rows never enter memory
    preds = pd.read_parquet(PROC / "predictions_oos.parquet", columns=["shot_id", "p_boost_cal"],
                            filters=[("season", "in", list(PRED_SEASONS))])
    parts, rates = [], {}
    for season in SEASONS:
        ours = dev[dev["season"] == season]
        m = match_shots(ours, load_moneypuck(season))
        rate = len(m) / len(ours)
        disagree = int((m["is_goal"] != m["mp_is_goal"]).sum())
        rates[season] = rate
        print(f"{season}: our shots {len(ours):,}, matched {len(m):,} ({rate:.2%}); "
              f"goals ours {int(ours['is_goal'].sum()):,}, matched goals ours {int(m['is_goal'].sum()):,} "
              f"vs MoneyPuck {int(m['mp_is_goal'].sum()):,}; is_goal disagrees on {disagree} matched shots")
        parts.append(m)
    out = pd.concat(parts, ignore_index=True)[OUR_COLS + ["mp_is_goal", "mp_xgoal"]]
    out = out.merge(preds, on="shot_id", how="left")
    out.to_parquet(OUT, index=False)
    print(f"Wrote {len(out):,} rows to {OUT}")
    if min(rates.values()) < MIN_MATCH_RATE:
        raise SystemExit(f"STOP: match rate under {MIN_MATCH_RATE:.0%} in {min(rates, key=rates.get)}. Tell the Manager.")


if __name__ == "__main__":
    main()
