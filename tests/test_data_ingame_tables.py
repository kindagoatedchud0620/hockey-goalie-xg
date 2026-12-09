"""In-game tables on a tiny made-up game, and a tie-out against the real data when data/ is there."""
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import ingame_tables as it  # noqa: E402
import parse_shots  # noqa: E402

H, A = 20, 22


def play(kind, period, t, code, owner=None, hs=0, as_=0):
    p = {"typeDescKey": kind, "periodDescriptor": {"number": period, "periodType": "REG"}, "timeInPeriod": t, "situationCode": code}
    if kind == "goal":
        p["details"] = {"eventOwnerTeamId": owner, "homeScore": hs, "awayScore": as_}
    return p


# Home scores at 10:00 of P1. Away (trailing) pulls its goalie at 18:30 of P3 (away goalie digit 0, 6 away skaters), home scores
# into the empty net at 19:10 (that ends the spell), then the period ends. Final 2-0 home.
PLAYS = [play("faceoff", 1, "00:00", "1551"), play("goal", 1, "10:00", "1551", H, 1, 0),
         play("faceoff", 3, "18:30", "0651"), play("goal", 3, "19:10", "0651", H, 2, 0),
         play("period-end", 3, "20:00", "0651"), play("game-end", 3, "20:00", "0651")]
GAME = {"id": 2025020001, "homeTeam": {"id": H}, "awayTeam": {"id": A}, "plays": PLAYS}


def test_an_empty_net_spell_is_cut_by_the_goal_against_and_the_period_end_does_not_open_another():
    sp = it.spells(GAME)
    assert len(sp) == 1
    s = sp[0]
    assert (s["team_id"], s["period"], s["start_sec"], s["end_sec"], s["pulled_diff"], s["skaters_at_start"]) == (A, 3, 3510, 3550, -1, 6)
    assert (s["goals_for"], s["goals_against"], s["ended_by"]) == (0, 1, "goal")


def test_a_spell_still_open_at_the_period_end_ends_there():
    game = dict(GAME, plays=PLAYS[:3] + PLAYS[4:])  # no second goal
    s = it.spells(game)[0]
    assert (s["end_sec"], s["ended_by"], s["goals_against"]) == (3600, "end_of_period", 0)


def test_score_by_minute_counts_goals_before_the_mark_not_at_it():
    goals = parse_shots.parse_goals(GAME)
    res = {"game_id": "2025020001", "season": 2025, "game_date": "2026-01-01", "home_win": True, "end_type": "REG"}
    rows = {r["minute"]: (r["home_goals"], r["away_goals"]) for r in it.score_rows(GAME, goals, res)}
    assert rows[0] == (0, 0) and rows[10] == (0, 0) and rows[11] == (1, 0) and rows[58] == (1, 0) and rows[60] == (2, 0)
    assert goals[1]["empty_net"] == 1 and goals[1]["strength"] == "5v6"


def test_real_goal_rows_match_every_non_shootout_final_score():
    f = ROOT / "data" / "processed" / "goals.parquet"
    if not f.exists():
        pytest.skip("data/ is not here")
    g = pd.read_parquet(f)
    games = pd.read_parquet(ROOT / "data" / "processed" / "games.parquet").set_index("game_id")
    last = g.sort_values(["game_id", "seconds_elapsed"]).groupby("game_id").last()[["home_score", "away_score"]]
    m = games[games.end_type != "SO"].join(last, how="left").fillna({"home_score": 0, "away_score": 0})
    assert ((m.home_score == m.home_goals) & (m.away_score == m.away_goals)).all()
