"""Parse rules on a tiny made-up game. Each rule here would silently break the model if wrong."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from parse_shots import parse_game  # noqa: E402

HOME, AWAY = 7, 1
GOALIE_HOME, GOALIE_AWAY = 8480001, 8480002


def mmss(seconds):
    """The real feed sends 'MM:SS' strings, so tests do too."""
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def play(kind, t, period=1, situation="1551", details=None, period_type="REG",
         side="right"):
    if isinstance(t, int):
        t = mmss(t)
    return {
        "typeDescKey": kind,
        "periodDescriptor": {"number": period, "periodType": period_type},
        "timeInPeriod": t,
        "situationCode": situation,
        "homeTeamDefendingSide": side,
        "details": details or {},
    }


def sog(t, team=AWAY, x=70, y=0, **extra):
    """Shot on goal by `team`. Goalie is the home goalie when away shoots, and vice versa."""
    d = {"xCoord": x, "yCoord": y, "shotType": "wrist", "shootingPlayerId": 99,
         "eventOwnerTeamId": team,
         "goalieInNetId": GOALIE_HOME if team == AWAY else GOALIE_AWAY}
    d.update(extra)
    return play("shot-on-goal", t, details=d)


def game(plays):
    return {"id": 2024020999, "season": 20242025, "gameDate": "2024-10-05",
            "homeTeam": {"id": HOME}, "awayTeam": {"id": AWAY}, "plays": plays}


def test_empty_net_goal_is_removed():
    empty = play("goal", "05:00", details={"xCoord": 80, "yCoord": 0,
                                           "eventOwnerTeamId": AWAY})  # no goalieInNetId
    rows = parse_game(game([sog(60), empty]))
    assert len(rows) == 1 and not rows[0]["is_goal"]


def test_missed_and_blocked_shots_are_not_shots_on_goal():
    missed = play("missed-shot", "01:00", details={"xCoord": 60, "yCoord": 5,
                                                   "eventOwnerTeamId": AWAY,
                                                   "goalieInNetId": GOALIE_HOME})
    blocked = play("blocked-shot", "02:00", details={"xCoord": 60, "yCoord": 5,
                                                     "eventOwnerTeamId": AWAY})
    assert parse_game(game([missed, blocked])) == []


def test_shootout_shots_are_removed():
    so = play("shot-on-goal", "00:30", period=5, period_type="SO",
              details={"xCoord": 70, "yCoord": 0, "eventOwnerTeamId": AWAY,
                       "goalieInNetId": GOALIE_HOME})
    assert parse_game(game([so])) == []


def test_penalty_shots_are_removed():
    # Penalty shot in the feed: situationCode with 1 skater vs 0.
    ps = play("shot-on-goal", "05:00", situation="0101",
              details={"xCoord": 70, "yCoord": 0, "eventOwnerTeamId": AWAY,
                       "goalieInNetId": GOALIE_HOME})
    assert parse_game(game([ps])) == []


def test_rebound_uses_only_earlier_events():
    first = sog(100)
    second = sog(102)  # 2 seconds after the first: a rebound
    rows = parse_game(game([first, second]))
    assert rows[0]["rebound"] is False  # nothing came before it
    assert rows[1]["rebound"] is True


def test_later_shot_does_not_change_earlier_rebound_flag():
    rows_alone = parse_game(game([sog(100)]))
    rows_with_later = parse_game(game([sog(100), sog(102)]))
    assert rows_alone[0]["rebound"] == rows_with_later[0]["rebound"]


def test_shot_direction_points_at_the_net_the_shooter_attacks():
    # Home defends 'right' (+x net). Away shoots at +x: a shot at x=70 is 19 ft out.
    away_shot = parse_game(game([sog(60, team=AWAY, x=70, y=0)]))[0]
    assert abs(away_shot["distance"] - 19) < 0.5
    # Home shoots at the -x net: the same x=70 spot is about 159 ft from that net.
    home_shot = parse_game(game([sog(60, team=HOME, x=70, y=0)]))[0]
    assert abs(home_shot["distance"] - 159) < 0.5


def test_score_diff_is_before_the_goal():
    goal = play("goal", "10:00", details={"xCoord": 75, "yCoord": 0, "eventOwnerTeamId": AWAY,
                                          "goalieInNetId": GOALIE_HOME,
                                          "homeScore": 0, "awayScore": 1})
    later = sog(600)
    rows = parse_game(game([goal, later]))
    assert rows[0]["score_diff"] == 0  # the goal shot itself: score was still 0-0
    assert rows[1]["score_diff"] == 1  # shooter (away) now up 1-0


def test_other_teams_shot_is_not_a_rebound():
    rows = parse_game(game([sog(100, team=HOME), sog(102, team=AWAY)]))
    assert [r["rebound"] for r in rows] == [False, False]


def test_season_is_the_starting_year():
    assert parse_game(game([sog(100)]))[0]["season"] == 2024


def test_filters_are_counted():
    from collections import Counter
    so = play("shot-on-goal", "00:30", period=5, period_type="SO",
              details={"xCoord": 70, "yCoord": 0, "eventOwnerTeamId": AWAY,
                       "goalieInNetId": GOALIE_HOME})
    empty = play("goal", "05:00", details={"xCoord": 80, "yCoord": 0,
                                           "eventOwnerTeamId": AWAY})
    removed = Counter()
    parse_game(game([so, empty]), removed)
    assert removed == {"shootout": 1, "empty net": 1}


def test_keep_xy_adds_spot_columns_only_when_asked():
    plain = parse_game(game([sog(60)]))[0]
    with_xy = parse_game(game([sog(60, x=70, y=5)]), keep_xy=True)[0]
    assert not {"_x", "_y", "_target"} & set(plain)  # contract 1 columns never change
    assert (with_xy["_x"], with_xy["_y"], with_xy["_target"]) == (70, 5, 1)  # away team shoots at the +x net
