"""W2-A3: drift inputs per game day, and the normal range of each, for the drift watchdog (W2-B1).

    daily, ranges = drift_inputs()      # reads live/game_shots.csv, live/game_xg.csv, live/drift_ranges.json

daily: one row per game day of the live season: season, game_date, games, shots_per_team_game (shots on goal by a team in a game,
both teams pooled), goal_rate (goals / shots on goal, shootout goals and empty-net shots not counted), rating_spread (standard
deviation over the day's team-games of the V5 rating before the game: rate_for - rate_against, W=40, K=20, the same
add_ratings as the model), enough_games (at least MIN_GAMES games that day), warm_up (rating spread only: one of the first
WARM_UP_DAYS game days of a season, when ratings are still shrunk to the league mean, so the spread is small by construction).
ranges: {metric: {p01, p99, median, min, max, days, source}}, the 1st to 99th percentile of the same daily number over
2021-22 to 2025-26. Counted only on days with enough_games (and, for rating_spread, not warm_up). Days that fall outside by
chance: about 2 in 100 by construction, so one day outside is not an alarm.
Where the ranges come from: shots_per_team_game and goal_rate from data/processed/shots.parquet, seasons 2021-25 (data/ is not on
GitHub, so `python src/drift_inputs.py --write-ranges` stores them once in live/drift_ranges.json). rating_spread needs honest
xG, which exists only for 2023-24 to 2025-26 (D53), so its range is over those three seasons.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_xg_logit as gx  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
RANGES = LIVE / "drift_ranges.json"
MIN_GAMES = 5
WARM_UP_DAYS = 20
LAST_FINISHED_SEASON = 2025  # 2025-26
W, K = 40, 20  # the frozen V5 rating settings (D61)
METRICS = ("shots_per_team_game", "goal_rate", "rating_spread")


def shot_side(game_shots: pd.DataFrame) -> pd.DataFrame:
    """game_shots rows (one per team-game: game_id, game_date, season, shots, goals) -> one row per game day."""
    g = game_shots.groupby(["season", "game_date"]).agg(games=("game_id", "nunique"), shots=("shots", "sum"), goals=("goals", "sum"),
                                                        team_games=("game_id", "size")).reset_index()
    g["shots_per_team_game"] = g["shots"] / g["team_games"]
    g["goal_rate"] = g["goals"] / g["shots"]
    return g[["season", "game_date", "games", "shots_per_team_game", "goal_rate"]]


def rating_side(game_xg: pd.DataFrame) -> pd.DataFrame:
    """game_xg rows -> per game day: rating_spread and the game-day number within the season (1 = opening day)."""
    tg = gx.add_ratings(game_xg.rename(columns={"team_id": "team", "opp_id": "opp"}), W, K)
    tg["net"] = tg["rate_for"] - tg["rate_against"]
    d = tg.groupby(["season", "game_date"])["net"].std(ddof=0).rename("rating_spread").reset_index().sort_values(["season", "game_date"])
    d["day_number"] = d.groupby("season").cumcount() + 1
    return d


def daily_inputs(game_shots: pd.DataFrame, game_xg: pd.DataFrame) -> pd.DataFrame:
    out = shot_side(game_shots).merge(rating_side(game_xg), on=["season", "game_date"], how="left")
    out["enough_games"] = out["games"] >= MIN_GAMES
    out["warm_up"] = out["day_number"] <= WARM_UP_DAYS
    return out.sort_values("game_date").reset_index(drop=True)


def _range(values: pd.Series, source: str) -> dict:
    v = values.dropna()
    return {"p01": float(v.quantile(0.01)), "p99": float(v.quantile(0.99)), "median": float(v.median()), "min": float(v.min()),
            "max": float(v.max()), "days": int(len(v)), "source": source}


def make_ranges(shot_days: pd.DataFrame, rating_days: pd.DataFrame) -> dict:
    """shot_days: shot_side() of the history. rating_days: daily_inputs() of the seasons with honest xG."""
    ok = shot_days[shot_days["games"] >= MIN_GAMES]
    rd = rating_days[rating_days["enough_games"] & ~rating_days["warm_up"]]
    return {"shots_per_team_game": _range(ok["shots_per_team_game"], f"shots table, seasons {ok['season'].min()}-{ok['season'].max()}"),
            "goal_rate": _range(ok["goal_rate"], f"shots table, seasons {ok['season'].min()}-{ok['season'].max()}"),
            "rating_spread": _range(rd["rating_spread"], f"live/game_xg.csv, seasons {rd['season'].min()}-{rd['season'].max()} (honest xG only)")}


def write_ranges(path: Path = RANGES) -> dict:
    shots = pd.read_parquet(ROOT / "data" / "processed" / "shots.parquet", columns=["game_id", "season", "game_date", "is_goal"])
    team_games = shots.groupby(["season", "game_date"])["game_id"].nunique() * 2  # two teams per game
    day = shots.groupby(["season", "game_date"]).agg(goals=("is_goal", "sum"), shots=("is_goal", "size"), games=("game_id", "nunique")).join(
        team_games.rename("team_games")).reset_index()
    day["shots_per_team_game"] = day["shots"] / day["team_games"]
    day["goal_rate"] = day["goals"] / day["shots"]
    xg = pd.read_csv(LIVE / "game_xg.csv", dtype={"game_id": str})
    xg = xg[xg["season"] <= LAST_FINISHED_SEASON]  # finished seasons with honest xG only
    xg_days = rating_side(xg).merge(day[["season", "game_date", "games"]], on=["season", "game_date"], how="left")
    xg_days["enough_games"] = xg_days["games"] >= MIN_GAMES
    xg_days["warm_up"] = xg_days["day_number"] <= WARM_UP_DAYS
    out = make_ranges(day, xg_days)
    out["definitions"] = {"min_games": MIN_GAMES, "warm_up_days": WARM_UP_DAYS, "percentiles": "1st to 99th, over game days"}
    path.write_text(json.dumps(out, indent=1) + "\n")
    return out


def drift_inputs(live_dir: Path = LIVE):
    live_dir = Path(live_dir)
    gs = pd.read_csv(live_dir / "game_shots.csv", dtype={"game_id": str})
    xg = pd.read_csv(live_dir / "game_xg.csv", dtype={"game_id": str})
    ranges = json.loads((live_dir / "drift_ranges.json").read_text())
    return daily_inputs(gs, xg), ranges


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-ranges", action="store_true", help="once: store the 2021-22 to 2025-26 ranges in live/drift_ranges.json")
    a = ap.parse_args()
    if a.write_ranges:
        r = write_ranges()
        for m in METRICS:
            print(f"{m:22s} 1st-99th pct {r[m]['p01']:.4f} to {r[m]['p99']:.4f} (median {r[m]['median']:.4f}, {r[m]['days']} days; {r[m]['source']})")
        return
    daily, ranges = drift_inputs()
    print(daily.tail(5).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
