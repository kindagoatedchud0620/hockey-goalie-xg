"""Nightly live update on a saved schedule response and fake play-by-play. No network, no real model."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import nhl_api  # noqa: E402
from live_update import run  # noqa: E402

SCHEDULE = json.loads((Path(__file__).parent / "fixtures" / "schedule_2026-12-07.json").read_text())
TODAY = date(2026, 12, 8)
P = 0.1  # the stand-in model gives every shot 10%


def empty_net_goal(team, t):
    """The away team scores into the home team's empty net late in the third: no goalie in the feed, so the shot table drops it."""
    return {"typeDescKey": "goal", "periodDescriptor": {"number": 3, "periodType": "REG"}, "timeInPeriod": t, "situationCode": "1560",
            "homeTeamDefendingSide": "right", "details": {"eventOwnerTeamId": team, "homeScore": 1, "awayScore": 2}}


def shootout_goal(team):
    return {"typeDescKey": "goal", "periodDescriptor": {"number": 5, "periodType": "SO"}, "timeInPeriod": "00:00", "situationCode": "1010",
            "homeTeamDefendingSide": "right", "details": {"xCoord": 80, "yCoord": 0, "eventOwnerTeamId": team, "goalieInNetId": 7, "homeScore": 3, "awayScore": 2}}


def pbp(game):
    """Fake play-by-play of a listed game: home 3, away 2 in OT; the away team takes 2 shots, the home team 1."""
    h, a = game["homeTeam"]["id"], game["awayTeam"]["id"]
    shot = lambda team, t: {"typeDescKey": "shot-on-goal", "periodDescriptor": {"number": 1, "periodType": "REG"},
                            "timeInPeriod": t, "situationCode": "1551", "homeTeamDefendingSide": "right",
                            "details": {"xCoord": 70, "yCoord": 0, "shotType": "wrist", "shootingPlayerId": 9,
                                        "eventOwnerTeamId": team, "goalieInNetId": 100 + (h if team == a else a)}}
    return {"id": game["id"], "season": 20262027, "gameType": 2, "gameState": "OFF", "gameDate": "2026-12-07",
            "gameOutcome": {"lastPeriodType": "OT"}, "homeTeam": {"id": h, "score": 3}, "awayTeam": {"id": a, "score": 2},
            "plays": [shot(a, "01:00"), shot(a, "05:00"), shot(h, "09:00"), empty_net_goal(a, "19:30"), shootout_goal(h)]}


def setup(tmp_path, schedule=SCHEDULE, missing=()):
    games = {g["id"]: g for w in schedule["gameWeek"] for g in w["games"]}
    fetch_game = lambda gid: None if int(gid) in missing else pbp(games[int(gid)])
    go = lambda: run(TODAY, fetch=lambda day: schedule, fetch_game=fetch_game, predict=lambda df: pd.Series(P, index=df.index).to_numpy(),
                     live_dir=tmp_path, pause=0)
    return go


def test_first_run_adds_finished_games_xg_and_the_upcoming_schedule(tmp_path):
    out = setup(tmp_path)()
    assert out == {"games_added": 2, "xg_rows_added": 4, "shot_rows_added": 4, "goalie_rows_added": 4, "goal_rows_added": 2, "upcoming": 2, "download_failed": 0}
    res = pd.read_csv(tmp_path / "results.csv", dtype={"game_id": str})
    assert res.game_id.tolist() == ["2026020482", "2026020483"] and res.home_win.all() and (res.end_type == "OT").all()
    xg = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str})
    home = xg[(xg.game_id == "2026020482") & xg.is_home].iloc[0]  # away took 2 shots, home took 1
    assert abs(home.xg_for - P) < 1e-9 and abs(home.xg_against - 2 * P) < 1e-9
    sh = pd.read_csv(tmp_path / "game_shots.csv", dtype={"game_id": str})
    home = sh[(sh.game_id == "2026020482") & (sh.team_id == 2)].iloc[0]  # home team 2 took 1 shot, the away team (21) took 2
    gl = pd.read_csv(tmp_path / "goalie_games.csv", dtype={"game_id": str})
    h = gl[(gl.game_id == "2026020482") & (gl.team_id == 2)].iloc[0]  # home team 2 was shot at twice; its goalie is 100 + its own id
    assert (h.goalie_id, h.shots_against, h.goals_against) == (102, 2, 0) and abs(h.xg_against - 2 * P) < 1e-9
    assert gl.shots_against.sum() == sh.shots.sum() and len(gl) == 4  # every shot has a goalie row
    assert (home.shots, home.goals) == (1, 0) and sh[(sh.game_id == "2026020482") & (sh.team_id == 21)].iloc[0].shots == 2
    gg = pd.read_csv(tmp_path / "game_goals.csv", dtype={"game_id": str})
    assert len(gg) == 2 and set(gg.game_id) == {"2026020482", "2026020483"}  # one empty-net goal per game; the shootout goal is not a goal
    r = gg.iloc[0]
    assert (r.period, r.seconds_elapsed, r.empty_net, r.strength, r.home_score, r.away_score) == (3, 3570, 1, "5v6", 1, 2)
    sched = pd.read_csv(tmp_path / "schedule.csv")
    assert len(sched) == 2 and set(sched.columns) == {"game_id", "game_date", "start_utc", "home_id", "away_id"}
    assert (sched.game_date == "2026-12-08").all()  # only games not yet started, none already final


def test_rerun_changes_nothing(tmp_path):
    go = setup(tmp_path)
    go()
    before = {f: (tmp_path / f).read_bytes() for f in ("results.csv", "game_xg.csv", "game_shots.csv", "goalie_games.csv", "game_goals.csv", "schedule.csv")}
    assert go() == {"games_added": 0, "xg_rows_added": 0, "shot_rows_added": 0, "goalie_rows_added": 0, "goal_rows_added": 0, "upcoming": 2, "download_failed": 0}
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


def season_with(dates_by_id, today_state="OFF"):
    """A saved-style schedule: one week listing per game date, so the whole season can be served by one fake."""
    weeks = {}
    for gid, day in dates_by_id.items():
        weeks.setdefault(day, []).append({"id": gid, "season": 20262027, "gameType": 2, "gameState": today_state, "startTimeUTC": day + "T23:00:00Z",
                                          "homeTeam": {"id": 2, "abbrev": "NYI"}, "awayTeam": {"id": 21, "abbrev": "COL"}})
    return {"regularSeasonStartDate": "2026-09-29", "regularSeasonEndDate": "2027-04-10",
            "gameWeek": [{"date": d, "games": g} for d, g in sorted(weeks.items())]}


def test_a_game_whose_download_failed_is_filled_by_a_later_run_even_after_newer_games_were_recorded(tmp_path):
    sched = season_with({2026020010: "2026-10-05", 2026020200: "2026-12-10"})  # one early game, one much later
    games = {g["id"]: g for w in sched["gameWeek"] for g in w["games"]}
    down = {2026020010}

    def fetch_game(gid):
        if int(gid) in down:
            raise nhl_api.NhlApiError("gave up after 5 tries")
        return pbp(games[int(gid)])
    go = lambda day: run(day, fetch=lambda d: sched, fetch_game=fetch_game, predict=lambda df: pd.Series(P, index=df.index).to_numpy(),
                         live_dir=tmp_path, pause=0)
    first = go(date(2026, 12, 11))
    assert first["games_added"] == 1 and first["download_failed"] == 1  # the late game was recorded, the early one was not
    old = (tmp_path / "results.csv").read_bytes()
    down.clear()  # the server is back
    second = go(date(2026, 12, 12))
    assert second["games_added"] == 1 and second["xg_rows_added"] == 2 and second["shot_rows_added"] == 2 and second["download_failed"] == 0
    assert (tmp_path / "results.csv").read_bytes().startswith(old)  # nothing written before was touched; the early game is appended
    assert pd.read_csv(tmp_path / "results.csv", dtype={"game_id": str}).game_id.tolist() == ["2026020200", "2026020010"]
    assert go(date(2026, 12, 13))["games_added"] == 0


def test_a_game_missing_only_from_the_shot_file_is_filled_without_duplicating_the_others(tmp_path):
    go = setup(tmp_path)
    go()
    (tmp_path / "game_shots.csv").unlink()  # as if this file did not exist when the other two were written
    out = go()
    assert out["games_added"] == 0 and out["xg_rows_added"] == 0 and out["shot_rows_added"] == 4
    assert len(pd.read_csv(tmp_path / "results.csv")) == 2


def shots_frame(rows):
    """rows: (game_id, defending_team_id, goalie_id, is_goal, xg)"""
    return pd.DataFrame(rows, columns=["game_id", "defending_team_id", "goalie_id", "is_goal", "p_boost_cal"])


def test_a_team_that_used_two_goalies_gets_two_rows_and_the_numbers_add_up():
    import live_update as lu
    games = pd.DataFrame({"game_id": ["g1"], "game_date": ["2026-10-01"], "season": [2026]})
    shots = shots_frame([("g1", 7, 70, False, 0.05), ("g1", 7, 70, True, 0.20), ("g1", 7, 71, False, 0.10), ("g1", 9, 90, False, 0.08)])
    rows, dropped = lu.goalie_rows(games, shots)
    assert dropped == 0 and list(rows.columns) == lu.GOALIE_COLS
    first = rows[rows.goalie_id == 70].iloc[0]
    assert (first.team_id, first.shots_against, first.goals_against, round(first.xg_against, 5)) == (7, 2, 1, 0.25)
    assert rows[rows.team_id == 7].shots_against.sum() == 3 and len(rows) == 3 and rows.xg_against.sum() == 0.43


def test_shots_with_no_goalie_in_the_feed_are_left_out_and_counted():
    import live_update as lu
    games = pd.DataFrame({"game_id": ["g1"], "game_date": ["2026-10-01"], "season": [2026]})
    shots = shots_frame([("g1", 7, 70, False, 0.05), ("g1", 7, float("nan"), True, 0.20)])
    rows, dropped = lu.goalie_rows(games, shots)
    assert dropped == 1 and rows.shots_against.sum() == 1 and rows.goalie_id.dtype.kind == "i"


def test_a_game_missing_only_from_the_goalie_file_is_filled(tmp_path):
    go = setup(tmp_path)
    go()
    (tmp_path / "goalie_games.csv").unlink()
    out = go()
    assert out["games_added"] == 0 and out["xg_rows_added"] == 0 and out["shot_rows_added"] == 0 and out["goalie_rows_added"] == 4


def test_a_game_missing_only_from_the_goal_file_is_filled(tmp_path):
    games = {g["id"]: g for w in SCHEDULE["gameWeek"] for g in w["games"]}

    def fetch_game(gid):  # a real goal too (with a goalie and a spot), so the shot file shows goals for the game
        g = pbp(games[int(gid)])
        goal = dict(g["plays"][2], typeDescKey="goal", details=dict(g["plays"][2]["details"], homeScore=1, awayScore=0))
        g["plays"].append(goal)
        return g
    go = lambda: run(TODAY, fetch=lambda day: SCHEDULE, fetch_game=fetch_game, predict=lambda df: pd.Series(P, index=df.index).to_numpy(), live_dir=tmp_path, pause=0)
    assert go()["goal_rows_added"] == 4  # per game: the empty-net goal and the real one
    (tmp_path / "game_goals.csv").unlink()
    out = go()
    assert out["games_added"] == 0 and out["shot_rows_added"] == 0 and out["goal_rows_added"] == 4


def test_a_game_with_no_goals_is_not_downloaded_again_every_night(tmp_path):
    games = {g["id"]: g for w in SCHEDULE["gameWeek"] for g in w["games"]}
    seen = []

    def fetch_game(gid):
        seen.append(gid)
        g = pbp(games[int(gid)])
        g["plays"] = [p for p in g["plays"] if p["typeDescKey"] != "goal"]  # a 0-0 game decided in a shootout, shootout goal aside
        return g
    go = lambda: run(TODAY, fetch=lambda day: SCHEDULE, fetch_game=fetch_game, predict=lambda df: pd.Series(P, index=df.index).to_numpy(), live_dir=tmp_path, pause=0)
    go()
    assert not (tmp_path / "game_goals.csv").exists() or len(pd.read_csv(tmp_path / "game_goals.csv")) == 0
    n = len(seen)
    pd.read_csv(tmp_path / "game_shots.csv")  # shots exist but 0 goals were scored, so the game is done
    go()
    assert len(seen) == n


def test_parse_goals_scores_strength_empty_net_and_skips_the_shootout():
    import parse_shots
    plays = [{"typeDescKey": "goal", "periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "03:12", "situationCode": "1451",
              "details": {"eventOwnerTeamId": 20, "homeScore": 1, "awayScore": 0}},  # home power play goal: 5 v 4
             {"typeDescKey": "goal", "periodDescriptor": {"number": 4, "periodType": "OT"}, "timeInPeriod": "01:30", "situationCode": "1331",
              "details": {"eventOwnerTeamId": 22, "homeScore": 1, "awayScore": 1}},  # away goal in 3v3 overtime
             {"typeDescKey": "goal", "periodDescriptor": {"number": 5, "periodType": "SO"}, "timeInPeriod": "00:00", "situationCode": "1010",
              "details": {"eventOwnerTeamId": 20, "homeScore": 2, "awayScore": 1}},
             {"typeDescKey": "shot-on-goal", "periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "04:00", "situationCode": "1551", "details": {}}]
    rows = parse_shots.parse_goals({"id": 2026020001, "homeTeam": {"id": 20}, "awayTeam": {"id": 22}, "plays": plays})
    assert [(r["period"], r["seconds_elapsed"], r["team_id"], r["empty_net"], r["strength"]) for r in rows] == [(1, 192, 20, 0, "5v4"), (4, 3690, 22, 0, "3v3")]
