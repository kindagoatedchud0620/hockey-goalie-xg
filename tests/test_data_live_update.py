"""Nightly live update on a saved schedule response and fake play-by-play. No network, no real model."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from live_update import run  # noqa: E402

SCHEDULE = json.loads((Path(__file__).parent / "fixtures" / "schedule_2026-12-07.json").read_text())
TODAY = date(2026, 12, 8)
P = 0.1  # the stand-in model gives every shot 10%


def pbp(game):
    """Fake play-by-play of a listed game: home 3, away 2 in OT; the away team takes 2 shots, the home team 1."""
    shot = lambda team, t: {"typeDescKey": "shot-on-goal", "periodDescriptor": {"number": 1, "periodType": "REG"},
                            "timeInPeriod": t, "situationCode": "1551", "homeTeamDefendingSide": "right",
                            "details": {"xCoord": 70, "yCoord": 0, "shotType": "wrist", "shootingPlayerId": 9,
                                        "eventOwnerTeamId": team, "goalieInNetId": 5}}
    h, a = game["homeTeam"]["id"], game["awayTeam"]["id"]
    return {"id": game["id"], "season": 20262027, "gameType": 2, "gameState": "OFF", "gameDate": "2026-12-07",
            "gameOutcome": {"lastPeriodType": "OT"}, "homeTeam": {"id": h, "score": 3}, "awayTeam": {"id": a, "score": 2},
            "plays": [shot(a, "01:00"), shot(a, "05:00"), shot(h, "09:00")]}


def setup(tmp_path, schedule=SCHEDULE, missing=()):
    games = {g["id"]: g for w in schedule["gameWeek"] for g in w["games"]}
    fetch_game = lambda gid: None if int(gid) in missing else pbp(games[int(gid)])
    go = lambda: run(TODAY, fetch=lambda day: schedule, fetch_game=fetch_game, predict=lambda df: pd.Series(P, index=df.index).to_numpy(),
                     live_dir=tmp_path, pause=0)
    return go


def test_first_run_adds_finished_games_xg_and_the_upcoming_schedule(tmp_path):
    out = setup(tmp_path)()
    assert out == {"games_added": 2, "xg_rows_added": 4, "upcoming": 2}
    res = pd.read_csv(tmp_path / "results.csv", dtype={"game_id": str})
    assert res.game_id.tolist() == ["2026020482", "2026020483"] and res.home_win.all() and (res.end_type == "OT").all()
    xg = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str})
    home = xg[(xg.game_id == "2026020482") & xg.is_home].iloc[0]  # away took 2 shots, home took 1
    assert abs(home.xg_for - P) < 1e-9 and abs(home.xg_against - 2 * P) < 1e-9
    sched = pd.read_csv(tmp_path / "schedule.csv")
    assert len(sched) == 2 and set(sched.columns) == {"game_id", "game_date", "start_utc", "home_id", "away_id"}
    assert (sched.game_date == "2026-12-08").all()  # only games not yet started, none already final


def test_rerun_changes_nothing(tmp_path):
    go = setup(tmp_path)
    go()
    before = {f: (tmp_path / f).read_bytes() for f in ("results.csv", "game_xg.csv", "schedule.csv")}
    assert go() == {"games_added": 0, "xg_rows_added": 0, "upcoming": 2}
    assert before == {f: (tmp_path / f).read_bytes() for f in before}


def test_rows_already_written_are_never_changed_and_a_half_finished_run_is_repaired(tmp_path):
    (tmp_path / "results.csv").write_text("game_id,game_date,season,home_id,away_id,home_win,end_type\n2026020482,2026-12-07,2026,2,21,False,XX\n")
    out = setup(tmp_path)()  # results has game 482 already, game_xg.csv does not (as if a run crashed in between)
    assert out["games_added"] == 1 and out["xg_rows_added"] == 4
    lines = (tmp_path / "results.csv").read_text().splitlines()
    assert lines[1] == "2026020482,2026-12-07,2026,2,21,False,XX"  # old row kept, not rewritten
    assert len(lines) == 3


def test_playoff_games_and_games_without_play_by_play_are_skipped(tmp_path):
    sched = copy.deepcopy(SCHEDULE)
    sched["gameWeek"][0]["games"][0]["gameType"] = 3
    out = setup(tmp_path, sched, missing={2026020483})()
    assert out["games_added"] == 0 and not (tmp_path / "results.csv").exists()
