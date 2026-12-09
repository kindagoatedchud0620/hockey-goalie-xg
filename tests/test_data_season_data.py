"""Season data on saved small responses and the official lottery table. No network."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import season_data as sd  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
STANDINGS = json.loads((FIX / "standings_small.json").read_text())
SCHEDULE = {**json.loads((FIX / "schedule_2026-12-07.json").read_text()), "regularSeasonEndDate": "2026-12-14"}


def test_standings_get_team_ids_from_names_and_keep_the_fields_the_sim_needs():
    df = sd.load_standings(fetch=lambda: STANDINGS, teams=3)
    car = df[df.abbrev == "CAR"].iloc[0]
    assert car.team_id == 12 and car.conference == "E" and car.division == "M" and car.points == 49 and car.games_played == 30
    assert {"reg_wins", "row", "goal_diff", "wins"} <= set(df.columns) and car.goal_diff == 59


def test_remaining_games_are_the_regular_season_games_not_yet_final_from_today_on():
    sched = copy.deepcopy(SCHEDULE)
    sched["gameWeek"][1]["games"][1]["gameType"] = 3  # a playoff game in the list is ignored
    rem = sd.load_remaining(date(2026, 12, 8), fetch=lambda day: sched)
    assert rem.game_id.tolist() == ["2026020486"]  # the two final games of 12-07 are out, the playoff game is out
    assert list(rem.columns) == ["game_id", "game_date", "start_utc", "home_id", "away_id"]
    assert len(sd.load_remaining(date(2026, 12, 8), fetch=lambda day: SCHEDULE)) == 2


def test_games_total_check_names_the_teams_that_do_not_add_up():
    st = pd.DataFrame({"team_id": [1, 2], "games_played": [80, 80]})
    rem = pd.DataFrame({"home_id": [1, 1, 2], "away_id": [2, 2, 1]})  # team 1 has 3 left, team 2 has 3 left
    assert sd.check_games_total(st, rem, per_team=83) == []
    assert sd.check_games_total(st, rem, per_team=82) == [1, 2]


def test_overtime_share_counts_overtime_and_shootouts_as_past_regulation():
    games = pd.DataFrame({"season": [2021] * 5 + [2022] * 5, "end_type": ["REG"] * 7 + ["OT", "OT", "SO"]})
    out = sd.overtime_share(games)
    assert out["overtime_share"] == 0.3 and out["ot"] == 2 and out["so"] == 1 and out["by_season"] == {2021: 0.0, 2022: 0.6}


def test_stored_constants_match_our_data_counts():
    c = json.loads((Path(__file__).resolve().parent.parent / "live" / "season_constants.json").read_text())
    assert c["games"] == 6560 and c["ot"] + c["so"] == round(c["overtime_share"] * 6560)


def test_lottery_odds_sum_to_100_and_the_pick1_table_equals_the_official_one():
    assert sum(sd.LOTTERY_ODDS) == 100 and len(sd.LOTTERY_ODDS) == 16
    assert np.allclose(sd.lottery_pick1_odds(), sd.PICK1_ODDS_OFFICIAL) and abs(sum(sd.PICK1_ODDS_OFFICIAL) - 100) < 1e-9


def test_lottery_order_is_a_full_order_nobody_moves_up_more_than_10_and_frequencies_follow_the_odds():
    rng = np.random.default_rng(42)
    n = 40000
    orders = np.array([sd.lottery_order(rng) for _ in range(n)])
    assert all(sorted(o) == list(range(1, 17)) for o in orders[:500])
    pos = np.argsort(orders, axis=1) + 1  # pick received by seed s is pos[:, s-1]
    assert (np.arange(1, 17) - pos).max() <= 10  # nobody moves up more than 10 spots
    pick1 = (orders[:, 0][:, None] == np.arange(1, 17)).mean(axis=0) * 100
    assert abs(pick1[0] - 25.5) < 1.0 and abs(pick1[5] - 7.5) < 0.8 and (pick1[11:] == 0).all()
    assert (orders[:, 1] <= 12).all()  # seeds 13 to 16 cannot reach pick 2
    assert (orders[:, 2:] == np.sort(orders[:, 2:], axis=1)).all()  # picks 3 to 16 go in seed order
