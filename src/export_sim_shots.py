"""Export shot spots for the Blender "shot flood" (V3, D47). Reads positions only; runs no model.

Leafs group: every 2025-26 shot against Toronto. Average group: N shots drawn at random (seed 42,
no repeats) from all 2025-26 shots, where N = the mean shots allowed per team that season, rounded.
Spots come from the raw game files through parse_shots.parse_game(keep_xy=True), so each shot_id is
the very same one in shots.parquet. Every shot is turned to attack the net at x = +89.

Usage: python src/export_sim_shots.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import parse_shots

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = PROC / "sim_shots.csv"
SEASON, TORONTO_ID, SEED = 2025, 10, 42
NET_X = parse_shots.NET_X  # 89 ft


def to_plus_net(x, y, target):
    """Turn a shot to attack the +x net. Rotating 180 degrees (not mirroring) keeps left and right
    as the shooter sees them. target = +1 / -1, the net the shooter attacked."""
    return target * np.asarray(x, float), target * np.asarray(y, float)


def read_positions(season: int = SEASON) -> pd.DataFrame:
    rows = []
    for path in sorted((ROOT / "data" / "raw").glob(f"{season}02*.json")):
        rows += parse_shots.parse_game(json.loads(path.read_text()), keep_xy=True)
    return pd.DataFrame(rows)


def build(pos: pd.DataFrame, preds: pd.DataFrame, n_average: int, seed: int = SEED) -> pd.DataFrame:
    """pos: parse rows with _x, _y, _target. preds: shot_id, is_goal, defending_team_id, p_boost_cal."""
    p = preds.sort_values("shot_id").reset_index(drop=True)
    leafs = p[p["defending_team_id"] == TORONTO_ID]
    avg = p.sample(n=n_average, replace=False, random_state=seed)
    parts = []
    for name, g in (("leafs", leafs), ("average", avg)):
        m = g.merge(pos, on="shot_id", how="left", validate="one_to_one", suffixes=("", "_pos"))
        assert m["_x"].notna().all(), f"{name}: some shots have no spot in the raw files"
        assert (m["is_goal"] == m["is_goal_pos"]).all(), f"{name}: is_goal differs from the raw parse"
        m = m.sort_values(["game_date", "game_id", "game_seconds", "shot_id"]).reset_index(drop=True)
        x, y = to_plus_net(m["_x"], m["_y"], m["_target"])
        assert np.abs(np.hypot(NET_X - x, y) - m["distance"]).max() < 0.01, f"{name}: spot does not match the table's distance"
        out = pd.DataFrame({"group": name, "x": x, "y": y, "xg": m["p_boost_cal"], "is_goal": m["is_goal"].astype(int),
                            "game_date": m["game_date"], "order": np.arange(1, len(m) + 1)})  # by date, then game, then game time
        parts.append(out)
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    preds = pd.read_parquet(PROC / "predictions_oos.parquet", columns=["shot_id", "is_goal", "defending_team_id", "p_boost_cal"],
                            filters=[("season", "=", SEASON)])
    split = pd.read_parquet(PROC / "team_split.parquet")
    n_average = int(round(split.loc[split["season"] == SEASON, "N"].mean()))
    pos = read_positions()
    df = build(pos, preds.merge(pos[["shot_id"]], on="shot_id"), n_average)
    assert (df["group"] == "leafs").sum() == int((preds["defending_team_id"] == TORONTO_ID).sum())
    df.to_csv(OUT, index=False)
    print(f"{len(preds):,} shots on goal in {SEASON}-{str(SEASON + 1)[2:]}; average team = {n_average:,} shots; every spot matched the table's distance to 0.01 ft")
    for name, g in df.groupby("group"):
        print(f"  {name:8s} shots {len(g):,}  goals {int(g['is_goal'].sum()):,}  sum of xG {g['xg'].sum():.1f}")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
