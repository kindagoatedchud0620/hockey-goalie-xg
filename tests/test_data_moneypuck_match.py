"""MoneyPuck matching on fake frames: exact match, an unmatched shot, no double matches."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from moneypuck_match import match_shots  # noqa: E402


def ours(rows):  # (shot_id, game_seconds, shooter_id, is_goal)
    return pd.DataFrame([(sid, "2023020001", 1, secs, sh, g) for sid, secs, sh, g in rows],
                        columns=["shot_id", "game_id", "period", "game_seconds", "shooter_id", "is_goal"])


def theirs(rows):  # (secs, shooter_id, mp_is_goal, mp_xgoal)
    return pd.DataFrame([(20001, 1, secs, sh, g, x) for secs, sh, g, x in rows],
                        columns=["game_no", "period", "secs", "shooter_id", "mp_is_goal", "mp_xgoal"])


def test_exact_match_carries_moneypuck_columns():
    m = match_shots(ours([("a", 100, 7, False)]), theirs([(100, 7, False, 0.05)]))
    assert m.shot_id.tolist() == ["a"] and m.mp_xgoal.tolist() == [0.05]


def test_unmatched_shot_is_left_out():
    m = match_shots(ours([("a", 100, 7, False), ("b", 200, 7, True)]), theirs([(100, 7, False, 0.05)]))
    assert m.shot_id.tolist() == ["a"]


def test_wrong_shooter_or_time_does_not_match():
    m = match_shots(ours([("a", 100, 7, False)]), theirs([(101, 7, False, 0.1), (100, 8, False, 0.1)]))
    assert m.empty


def test_two_shots_in_one_second_pair_one_to_one_not_double():
    # same key twice on our side, only once on theirs: exactly one of ours matches, once
    m = match_shots(ours([("a", 100, 7, False), ("b", 100, 7, False)]), theirs([(100, 7, False, 0.2)]))
    assert len(m) == 1 and m.shot_id.tolist() == ["a"]
    # twice on both sides: each pairs with its own partner, in order
    m = match_shots(ours([("a", 100, 7, False), ("b", 100, 7, True)]),
                    theirs([(100, 7, False, 0.2), (100, 7, True, 0.3)]))
    assert m.shot_id.tolist() == ["a", "b"] and m.mp_xgoal.tolist() == [0.2, 0.3]
