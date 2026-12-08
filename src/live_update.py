"""V5-A2 nightly live update (D58, D61). Finds regular-season games that are final and not yet in live/,
downloads them, scores their shots with the frozen live shot model, and APPENDS to:
  live/results.csv   game_id, game_date, season, home_id, away_id, home_win, end_type
  live/game_xg.csv   game_id, game_date, season, team_id, opp_id, is_home, xg_for, xg_against
Also rewrites live/schedule.csv (games not yet started, today and the next 2 days) for the predictor.
Safe to rerun: a game already in a file is skipped, and written rows are never changed.
Uses the same parsers as the main pipeline (parse_shots.parse_game, build_games.parse_game). Writes nothing to data/.

Usage: python src/live_update.py [--today YYYY-MM-DD]      (default: today in New York)
       python src/live_update.py --seed                    (once: fill results.csv for 2023-24..2025-26 from data/)
"""
import argparse
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_games  # noqa: E402
import download_games  # noqa: E402
import live_shot_model  # noqa: E402
import parse_shots  # noqa: E402
from build_game_xg import COLS as XG_COLS, team_rows  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
RESULT_COLS = ["game_id", "game_date", "season", "home_id", "away_id", "home_win", "end_type"]
SCHEDULE_COLS = ["game_id", "game_date", "start_utc", "home_id", "away_id"]
SCHEDULE_URL = "https://api-web.nhle.com/v1/schedule/{day}"
LOOKBACK_DAYS = 3  # re-check this far back, in case a late game turned final after the last run
AHEAD_DAYS = 2
NOT_STARTED = {"FUT", "PRE"}


def get_schedule(day: str) -> dict:
    r = requests.get(SCHEDULE_URL.format(day=day), headers=download_games.HEADERS, timeout=download_games.TIMEOUT)
    r.raise_for_status()
    return r.json()


def read_csv(path: Path, cols: list[str]) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=cols)
    df = pd.read_csv(path, dtype={"game_id": str})
    assert list(df.columns) == cols, f"{path.name}: unexpected columns {list(df.columns)}"
    return df


def append_rows(path: Path, new: pd.DataFrame, cols: list[str]) -> None:
    """Append only. The header is checked first, so a changed file layout stops the job."""
    if new.empty:
        return
    exists = path.exists()
    if exists:
        read_csv(path, cols)
    new[cols].to_csv(path, mode="a", header=not exists, index=False, lineterminator="\n")


def schedule_window(first_day: date, last_day: date, fetch=get_schedule) -> list[dict]:
    """Every game the schedule API lists for first_day..last_day (it answers one week at a time)."""
    games, day = {}, first_day
    while day <= last_day:
        for wk in fetch(day.isoformat())["gameWeek"]:
            for g in wk["games"]:
                games[g["id"]] = {"game_id": str(g["id"]), "game_date": wk["date"], "type": g["gameType"], "state": g["gameState"],
                                  "start_utc": g["startTimeUTC"], "home_id": g["homeTeam"]["id"], "away_id": g["awayTeam"]["id"]}
        day += timedelta(days=7)
    return list(games.values())


def run(today: date, fetch=get_schedule, fetch_game=download_games.fetch_json, predict=None, live_dir: Path = LIVE, pause: float = 0.05) -> dict:
    results = read_csv(live_dir / "results.csv", RESULT_COLS)
    xg = read_csv(live_dir / "game_xg.csv", XG_COLS)
    season_start = date.fromisoformat(fetch(today.isoformat())["regularSeasonStartDate"])
    start = season_start
    if len(results):
        start = max(season_start, date.fromisoformat(results["game_date"].max()) - timedelta(days=LOOKBACK_DAYS))
    listed = schedule_window(start, today + timedelta(days=AHEAD_DAYS), fetch) if start <= today else []
    listed = [g for g in listed if g["type"] == 2 and g["game_date"] <= (today + timedelta(days=AHEAD_DAYS)).isoformat()]

    todo = sorted(g["game_id"] for g in listed if g["state"] == "OFF" and g["game_date"] <= today.isoformat()
                  and (g["game_id"] not in set(results["game_id"]) or g["game_id"] not in set(xg["game_id"])))
    games, shots = [], []
    for gid in todo:
        raw = fetch_game(gid)
        time.sleep(pause)
        if raw is None:  # listed but no play-by-play yet: try again tomorrow
            print(f"  {gid}: no play-by-play yet, skipped")
            continue
        games.append(build_games.parse_game(raw))  # stops on anything that is not a final regular-season game
        shots += parse_shots.parse_game(raw)
    new_games = pd.DataFrame(games, columns=RESULT_COLS) if games else pd.DataFrame(columns=RESULT_COLS)
    new_shots = pd.DataFrame(shots)
    if len(new_shots):
        new_shots["p_boost_cal"] = (predict or live_shot_model.load())(new_shots)
    else:
        new_shots = pd.DataFrame(columns=["game_id", "defending_team_id", "p_boost_cal"])
    new_xg = team_rows(new_games, new_shots) if len(new_games) else pd.DataFrame(columns=XG_COLS)
    new_xg = new_xg.round({"xg_for": 5, "xg_against": 5})

    n_xg = new_xg[~new_xg["game_id"].isin(set(xg["game_id"]))]
    n_res = new_games[~new_games["game_id"].isin(set(results["game_id"]))]
    append_rows(live_dir / "game_xg.csv", n_xg, XG_COLS)  # xG first: a crash between the two files is repaired by the next run
    append_rows(live_dir / "results.csv", n_res, RESULT_COLS)

    ahead = pd.DataFrame([g for g in listed if g["state"] in NOT_STARTED])
    ahead = ahead[SCHEDULE_COLS].sort_values(["start_utc", "game_id"]) if len(ahead) else pd.DataFrame(columns=SCHEDULE_COLS)
    tmp = live_dir / "schedule.csv.tmp"
    ahead.to_csv(tmp, index=False, lineterminator="\n")
    os.replace(tmp, live_dir / "schedule.csv")
    return {"games_added": len(n_res), "xg_rows_added": len(n_xg), "upcoming": len(ahead)}


def seed_results(live_dir: Path = LIVE) -> None:
    """One time: results for the seasons already in game_xg.csv, from data/processed/games.parquet."""
    xg = read_csv(live_dir / "game_xg.csv", XG_COLS)
    games = pd.read_parquet(ROOT / "data" / "processed" / "games.parquet")
    games = games[games["game_id"].isin(set(xg["game_id"]))].sort_values(["game_date", "game_id"])
    assert len(games) * 2 == len(xg), "results and xG cover different games"
    path = live_dir / "results.csv"
    assert not path.exists(), "results.csv already exists: never overwritten"
    append_rows(path, games, RESULT_COLS)
    print(f"Seeded {path}: {len(games):,} games")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", type=date.fromisoformat, default=datetime.now(ZoneInfo("America/New_York")).date())
    ap.add_argument("--seed", action="store_true")
    a = ap.parse_args()
    if a.seed:
        return seed_results()
    out = run(a.today)
    print(f"{a.today}: added {out['games_added']} games, {out['xg_rows_added']} xG rows; {out['upcoming']} games on the schedule ahead")


if __name__ == "__main__":
    main()
