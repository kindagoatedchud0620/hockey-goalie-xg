"""Sanity check on data/processed/shots.parquet. Exits with an error if a check fails.

Checks (from the plan):
- about 9% goal rate in each season
- closer shots score more often
- rebounds score more often
- few missing values
Plus one data check: goals must come from closer than other shots (a wrong net
direction would break this).

Usage: python src/check_shots.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "data" / "processed" / "shots.parquet"

GOAL_RATE_RANGE = (0.07, 0.11)  # "about 9%"
MAX_MISSING_FRACTION = 0.01  # "few missing values"
LEAK_MIN_ROWS = 20  # fewer missing rows than this is too few to judge
LEAK_MAX_GOAL_RATE = 0.50  # missing rows that score more than this give the answer away
KNOWN_LEAKS = {"shot_type": "D14: feed omits shotType on some goals; features.py fills it"}
HELD_OUT_SEASON = 2025  # never print its goal rate (DECISIONS D7)


def main() -> int:
    df = pd.read_parquet(SHOTS)
    failures = []

    print(f"Rows: {len(df):,}  games: {df.game_id.nunique():,}")

    print("\nRows and goal rate by season:")
    by_season = df.groupby("season")["is_goal"].agg(["size", "mean"])
    for season, (n, rate) in by_season.iterrows():
        ok = GOAL_RATE_RANGE[0] <= rate <= GOAL_RATE_RANGE[1]
        shown = "hidden (held-out)" if season == HELD_OUT_SEASON else f"{rate:.2%}"
        print(f"  {season}: {int(n):,} rows, goal rate {shown}  {'ok' if ok else 'OUT OF RANGE'}")
        if not ok:
            failures.append(f"goal rate {rate:.2%} in {season}")

    # Everything below is pooled over seasons 2021-2024 so the held-out rate stays hidden.
    df = df[df["season"] != HELD_OUT_SEASON]
    print("\nGoal rate by distance band (closer should score more), seasons 2021-2024:")
    bands = pd.cut(df["distance"], [0, 15, 30, 50, np.inf], right=False)
    dist_rates = df.groupby(bands, observed=True)["is_goal"].mean()
    print(dist_rates.map(lambda r: f"{r:.2%}").to_string())
    if not dist_rates.is_monotonic_decreasing:
        failures.append("goal rate does not fall with distance")

    print("\nGoal rate, rebound vs not:")
    reb = df.groupby("rebound")["is_goal"].mean()
    print(f"  no rebound: {reb.get(False, np.nan):.2%}   rebound: {reb.get(True, np.nan):.2%}")
    if not reb.get(True, 0) > reb.get(False, 1):
        failures.append("rebounds do not score more")

    print("\nMissing values (share of rows):")
    missing = df.isna().mean()
    for col, frac in missing[missing > 0].items():
        flag = "" if frac <= MAX_MISSING_FRACTION else "  TOO MANY"
        print(f"  {col}: {frac:.2%}{flag}")
    worst = missing.max()
    if worst > MAX_MISSING_FRACTION:
        failures.append(f"a column is {worst:.2%} missing")

    print("\nLeak check (a missing value must not give away the goal), seasons 2021-2024:")
    base_rate = df["is_goal"].mean()
    for col in df.columns[df.isna().any()]:
        gone = df[col].isna()
        n, rate = int(gone.sum()), df.loc[gone, "is_goal"].mean()
        leaks = n >= LEAK_MIN_ROWS and rate > LEAK_MAX_GOAL_RATE
        tag = "  ok" if not leaks else f"  KNOWN, handled ({KNOWN_LEAKS[col]})" if col in KNOWN_LEAKS else "  LEAK"
        print(f"  {col}: {n} missing, goal rate when missing {rate:.0%} vs {base_rate:.0%} overall{tag}")
        if leaks and col not in KNOWN_LEAKS:
            failures.append(f"{col}: missing value predicts goals ({n} rows, {rate:.0%} goals)")

    print("\nNet direction (a wrong net would push goal distances far out):")
    med_goal = df.loc[df["is_goal"], "distance"].median()
    med_all = df["distance"].median()
    print(f"  median distance: goals {med_goal:.1f} ft, all shots {med_all:.1f} ft")
    if not med_goal < med_all:
        failures.append("goals are not closer than other shots: net direction may be wrong")

    print()
    if failures:
        print("FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("All sanity checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
