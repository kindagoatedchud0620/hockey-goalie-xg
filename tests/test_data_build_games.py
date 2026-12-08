"""Game table rules on tiny fake games: one per end type, plus the things that must stop the build."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_games import load_games_dev, parse_game  # noqa: E402


def game(end="REG", home=3, away=2, state="OFF", gtype=2, season=20242025, gid=2024020001):
    return {"id": gid, "season": season, "gameType": gtype, "gameState": state, "gameDate": "2024-10-04",
            "gameOutcome": {"lastPeriodType": end},
            "homeTeam": {"id": 7, "abbrev": "BUF", "score": home}, "awayTeam": {"id": 1, "abbrev": "NJD", "score": away}}


def test_regulation_home_win():
    r = parse_game(game("REG", 3, 2))
    assert r == {"game_id": "2024020001", "season": 2024, "game_date": "2024-10-04", "home_id": 7, "away_id": 1,
                 "home_goals": 3, "away_goals": 2, "end_type": "REG", "home_win": True}


def test_overtime_away_win_counts_as_a_home_loss():
    r = parse_game(game("OT", 2, 3))
    assert r["end_type"] == "OT" and r["home_win"] is False


def test_shootout_home_win_counts_as_a_home_win():
    r = parse_game(game("SO", 3, 2))
    assert r["end_type"] == "SO" and r["home_win"] is True


@pytest.mark.parametrize("bad", [game(home=2, away=2), game(state="LIVE"), game(gtype=3), game(end="XX")])
def test_ties_unfinished_playoff_and_unknown_endings_stop_the_build(bad):
    with pytest.raises(AssertionError):
        parse_game(bad)


def test_dev_loader_never_returns_the_held_out_season(tmp_path):
    path = tmp_path / "games.parquet"
    pd.DataFrame({"game_id": ["a", "b", "c"], "season": [2023, 2024, 2025], "home_win": [True, False, True]}).to_parquet(path)
    assert sorted(load_games_dev(path)["season"]) == [2023, 2024]
