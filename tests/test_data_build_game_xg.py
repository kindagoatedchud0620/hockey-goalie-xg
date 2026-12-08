import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_game_xg import team_rows  # noqa: E402


def test_each_game_gives_a_home_and_an_away_row_with_swapped_xg_and_a_zero_side():
    games = pd.DataFrame({"game_id": ["g1", "g2"], "season": 2023, "game_date": ["2023-10-01", "2023-10-02"],
                          "home_id": [1, 3], "away_id": [2, 4]})
    shots = pd.DataFrame({"game_id": ["g1", "g1", "g1"], "defending_team_id": [2, 2, 1], "p_boost_cal": [0.1, 0.2, 0.05]})
    r = team_rows(games, shots).set_index(["game_id", "is_home"])
    assert abs(r.loc[("g1", True), "xg_for"] - 0.3) < 1e-12 and abs(r.loc[("g1", True), "xg_against"] - 0.05) < 1e-12
    assert abs(r.loc[("g1", False), "xg_for"] - 0.05) < 1e-12 and abs(r.loc[("g1", False), "xg_against"] - 0.3) < 1e-12
    assert (r.loc["g2"][["xg_for", "xg_against"]] == 0).all().all()  # no shots recorded: 0, not missing
