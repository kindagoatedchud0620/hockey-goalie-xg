"""V5-A2 nightly live update (D58, D61). Finds regular-season games that are final and not yet in live/,
downloads them, scores their shots with the frozen live shot model, and APPENDS to:
  live/results.csv   game_id, game_date, season, home_id, away_id, home_win, end_type
  live/game_xg.csv   game_id, game_date, season, team_id, opp_id, is_home, xg_for, xg_against
  live/game_shots.csv  game_id, game_date, season, team_id, shots, goals   (shots on goal BY the team, and goals; W2-A3 drift inputs)
  live/goalie_games.csv  game_id, game_date, season, team_id, goalie_id, shots_against, goals_against, xg_against   (W2-A4, D84)
      one row per goalie per team-game: team_id is the DEFENDING team; a goalie who faced no shot has no row. For the goalie and
      Leafs pages only. Goalie id is never a model feature: no model or prediction code may read this file (guardrail).
  live/game_goals.csv  game_id, period, seconds_elapsed, team_id, home_score, away_score, empty_net, strength   (W3-A3)
      one row per goal in regulation or overtime, empty-net goals included, shootout goals not; seconds_elapsed is game seconds;
      team_id scored; the scores are AFTER the goal; empty_net=1 if the net the goal went into had no goalie; strength is
      scorer skaters v defender skaters (6 skaters = the scorer's own goalie was pulled). A game with no goal has no rows: it is
      "done" for this file once it has rows OR game_shots.csv shows 0 goals for it (a 0-0 game that went to a shootout).
Also rewrites live/schedule.csv (games not yet started, today and the next 2 days) for the predictor.
Safe to rerun: a game already in a file is skipped, and written rows are never changed.
BACKFILL (W2-A1): every run looks at the WHOLE current season's schedule, so any final game that is missing from results,
game_xg or game_shots (a night the job was down, or a game whose play-by-play was late or failed) is filled by the next run.
Rows are appended, so a backfilled game sits below newer ones in the file; nothing already written is touched. Predictions are
never backfilled (live_predict.py). A game whose download fails after the retries is skipped with a warning and tried again.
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_games  # noqa: E402
import download_games  # noqa: E402
import live_shot_model  # noqa: E402
import nhl_api  # noqa: E402
import parse_shots  # noqa: E402
from build_game_xg import COLS as XG_COLS, team_rows  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
RESULT_COLS = ["game_id", "game_date", "season", "home_id", "away_id", "home_win", "end_type"]
SHOT_COLS = ["game_id", "game_date", "season", "team_id", "shots", "goals"]
GOALIE_COLS = ["game_id", "game_date", "season", "team_id", "goalie_id", "shots_against", "goals_against", "xg_against"]
GOAL_COLS = ["game_id", "period", "seconds_elapsed", "team_id", "home_score", "away_score", "empty_net", "strength"]
SCHEDULE_COLS = ["game_id", "game_date", "start_utc", "home_id", "away_id"]
SCHEDULE_URL = "https://api-web.nhle.com/v1/schedule/{day}"
AHEAD_DAYS = 2
NOT_STARTED = {"FUT", "PRE"}


def get_schedule(day: str) -> dict:
    return nhl_api.get_json(SCHEDULE_URL.format(day=day))


def shot_count_rows(games: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """One row per team per game: shots on goal by the team and the goals among them. 0 when a team had none."""
    made = shots.groupby(["game_id", "shooting_team_id"]).agg(shots=("is_goal", "size"), goals=("is_goal", "sum")) if len(shots) else None
    rows = []
    for team in ("home_id", "away_id"):
        r = games[["game_id", "game_date", "season"]].assign(team_id=games[team])
        for c in ("shots", "goals"):
            r[c] = [int(made[c].get((g, t), 0)) if made is not None else 0 for g, t in zip(r["game_id"], r["team_id"])]
        rows.append(r)
    return pd.concat(rows, ignore_index=True).sort_values(["game_date", "game_id", "team_id"])[SHOT_COLS]


def goalie_rows(games: pd.DataFrame, shots: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """One row per goalie per defending team per game: shots faced, goals allowed, xG faced. shots needs p_boost_cal.
    Returns (rows, shots dropped because the feed named no goalie; 0 on every game seen so far)."""
    known = shots[shots["goalie_id"].notna()]
    g = known.groupby(["game_id", "defending_team_id", "goalie_id"]).agg(
        shots_against=("is_goal", "size"), goals_against=("is_goal", "sum"), xg_against=("p_boost_cal", "sum")).reset_index()
    g = g.rename(columns={"defending_team_id": "team_id"}).merge(games[["game_id", "game_date", "season"]], on="game_id")
    g["goalie_id"], g["goals_against"] = g["goalie_id"].astype(int), g["goals_against"].astype(int)
    g["xg_against"] = g["xg_against"].round(5)
    return g.sort_values(["game_date", "game_id", "team_id", "goalie_id"])[GOALIE_COLS], len(shots) - len(known)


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
    sc = read_csv(live_dir / "game_shots.csv", SHOT_COLS)
    gl = read_csv(live_dir / "goalie_games.csv", GOALIE_COLS)
    gg = read_csv(live_dir / "game_goals.csv", GOAL_COLS)
    no_goals = set(sc.groupby("game_id")["goals"].sum().loc[lambda x: x == 0].index)  # nothing to write for these, so never retry them
    start = date.fromisoformat(fetch(today.isoformat())["regularSeasonStartDate"])  # the whole season, every run: that is the backfill
    listed = schedule_window(start, today + timedelta(days=AHEAD_DAYS), fetch) if start <= today else []
    listed = [g for g in listed if g["type"] == 2 and g["game_date"] <= (today + timedelta(days=AHEAD_DAYS)).isoformat()]

    todo = sorted(g["game_id"] for g in listed if g["state"] == "OFF" and g["game_date"] <= today.isoformat()
                  and not {g["game_id"]} <= set(results["game_id"]) & set(xg["game_id"]) & set(sc["game_id"]) & set(gl["game_id"]) & (set(gg["game_id"]) | no_goals))
    games, shots, goals, failed = [], [], [], 0
    for gid in todo:
        try:
            raw = fetch_game(gid)
        except nhl_api.NhlApiError as err:  # one game that will not download must not stop the others; the next run retries it
            print(f"  {gid}: WARNING download failed, will retry next run: {err}")
            failed += 1
            continue
        time.sleep(pause)
        if raw is None:  # listed but no play-by-play yet: try again tomorrow
            print(f"  {gid}: no play-by-play yet, skipped")
            continue
        games.append(build_games.parse_game(raw))  # stops on anything that is not a final regular-season game
        shots += parse_shots.parse_game(raw)
        goals += parse_shots.parse_goals(raw)
    new_games = pd.DataFrame(games, columns=RESULT_COLS) if games else pd.DataFrame(columns=RESULT_COLS)
    new_shots = pd.DataFrame(shots)
    if len(new_shots):
        new_shots["p_boost_cal"] = (predict or live_shot_model.load())(new_shots)
    else:
        new_shots = pd.DataFrame(columns=["game_id", "defending_team_id", "p_boost_cal"])
    new_xg = team_rows(new_games, new_shots) if len(new_games) else pd.DataFrame(columns=XG_COLS)
    new_xg = new_xg.round({"xg_for": 5, "xg_against": 5})
    new_sc = shot_count_rows(new_games, new_shots) if len(new_games) else pd.DataFrame(columns=SHOT_COLS)
    new_gl, no_goalie = goalie_rows(new_games, new_shots) if len(new_shots) else (pd.DataFrame(columns=GOALIE_COLS), 0)
    if no_goalie:
        print(f"  WARNING: {no_goalie} shots had no goalie in the feed and are left out of goalie_games.csv")

    new_gg = pd.DataFrame(goals, columns=GOAL_COLS)
    n_gg = new_gg[~new_gg["game_id"].isin(set(gg["game_id"]))]
    n_xg = new_xg[~new_xg["game_id"].isin(set(xg["game_id"]))]
    n_sc = new_sc[~new_sc["game_id"].isin(set(sc["game_id"]))]
    n_gl = new_gl[~new_gl["game_id"].isin(set(gl["game_id"]))]
    n_res = new_games[~new_games["game_id"].isin(set(results["game_id"]))]
    append_rows(live_dir / "game_xg.csv", n_xg, XG_COLS)  # results last: a crash between the files is repaired by the next run
    append_rows(live_dir / "game_shots.csv", n_sc, SHOT_COLS)
    append_rows(live_dir / "goalie_games.csv", n_gl, GOALIE_COLS)
    append_rows(live_dir / "game_goals.csv", n_gg, GOAL_COLS)
    append_rows(live_dir / "results.csv", n_res, RESULT_COLS)

    ahead = pd.DataFrame([g for g in listed if g["state"] in NOT_STARTED])
    ahead = ahead[SCHEDULE_COLS].sort_values(["start_utc", "game_id"]) if len(ahead) else pd.DataFrame(columns=SCHEDULE_COLS)
    tmp = live_dir / "schedule.csv.tmp"
    ahead.to_csv(tmp, index=False, lineterminator="\n")
    os.replace(tmp, live_dir / "schedule.csv")
    return {"games_added": len(n_res), "xg_rows_added": len(n_xg), "shot_rows_added": len(n_sc), "goalie_rows_added": len(n_gl), "goal_rows_added": len(n_gg), "upcoming": len(ahead), "download_failed": failed}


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
    print(f"{a.today}: added {out['games_added']} games, {out['xg_rows_added']} xG rows, {out['shot_rows_added']} shot-count rows, {out['goalie_rows_added']} goalie rows, {out['goal_rows_added']} goal rows; "
          f"{out['upcoming']} games on the schedule ahead" + (f"; {out['download_failed']} DOWNLOADS FAILED (will retry)" if out["download_failed"] else ""))


if __name__ == "__main__":
    main()
