"""Shooter skill must use only strictly earlier game dates. Fake frames, known answers."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from shooter_skill import add_shooter_skill  # noqa: E402

RATE = 0.1


def shots(rows):
    """rows: (shooter_id, game_date, is_goal)."""
    return pd.DataFrame(rows, columns=["shooter_id", "game_date", "is_goal"])


def history(goals_total=2, shots_total=10):
    days = [f"2024-01-{d:02d}" for d in range(1, shots_total + 1)]
    return [(1, day, i < goals_total) for i, day in enumerate(days)]


def test_no_past_means_league_rate():
    out = add_shooter_skill(shots([(1, "2024-01-01", True), (2, "2024-01-01", False)]), RATE)
    assert np.allclose(out.shooter_skill, RATE)


def test_known_answer_ten_shots_two_goals():
    out = add_shooter_skill(shots(history() + [(1, "2024-02-01", False)]), RATE)
    assert np.isclose(out.shooter_skill.iloc[-1], (2 + 10) / 110)


def test_same_day_shots_do_not_count():
    out = add_shooter_skill(shots([(1, "2024-01-01", True), (1, "2024-01-01", True)]), RATE)
    assert np.allclose(out.shooter_skill, RATE)


def test_later_games_and_same_day_outcomes_do_not_move_earlier_values():
    base = history() + [(1, "2024-02-01", False), (1, "2024-02-01", False)]
    a = add_shooter_skill(shots(base), RATE)
    flipped = shots(base + [(1, "2024-03-01", True)] * 5)
    flipped.loc[10:11, "is_goal"] = True  # flip the same-day outcomes
    b = add_shooter_skill(flipped, RATE)
    assert np.allclose(a.shooter_skill.to_numpy(), b.shooter_skill.to_numpy()[: len(a)])


def test_row_order_does_not_matter():
    df = shots(history() + [(1, "2024-02-01", False), (2, "2024-01-05", True), (2, "2024-02-02", False)])
    a = add_shooter_skill(df, RATE)
    shuffled = df.sample(frac=1, random_state=0)
    b = add_shooter_skill(shuffled, RATE)
    assert np.allclose(b.shooter_skill.to_numpy(), a.shooter_skill.loc[shuffled.index].to_numpy())


def test_input_is_not_changed_and_shooters_do_not_mix():
    df = shots([(1, "2024-01-01", True), (2, "2024-01-02", False)])
    out = add_shooter_skill(df, RATE)
    assert "shooter_skill" not in df.columns
    assert np.allclose(out.shooter_skill, RATE)  # shooter 2's first shot ignores shooter 1's goal
