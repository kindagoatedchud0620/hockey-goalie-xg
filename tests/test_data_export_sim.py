"""Shot export for the sim: every shot is turned to attack the +x net, spots must match the table."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from export_sim_shots import build, to_plus_net  # noqa: E402


def test_shot_at_the_minus_net_is_rotated_to_the_plus_net():
    x, y = to_plus_net(-70, 5, -1)
    assert (x, y) == (70, -5) and np.isclose(np.hypot(89 - x, y), np.hypot(-89 + 70, 5))
    assert to_plus_net(70, 5, 1) == (70, 5)  # already attacking the +x net: unchanged


def fake(n=12, bad_distance=False):
    rng = np.random.default_rng(0)
    target = rng.choice([-1, 1], n)
    x, y = rng.uniform(40, 85, n) * target, rng.uniform(-20, 20, n)
    dist = np.hypot(target * 89 - x, y) + (0.5 if bad_distance else 0)
    shot_id = [f"2025020001-{i:04d}" for i in range(n)]
    pos = pd.DataFrame({"shot_id": shot_id, "game_id": "2025020001", "game_date": "2025-10-01",
                        "game_seconds": np.arange(n)[::-1] * 10, "distance": dist, "is_goal": [i % 5 == 0 for i in range(n)],
                        "_x": x, "_y": y, "_target": target})
    preds = pd.DataFrame({"shot_id": shot_id, "is_goal": pos.is_goal, "p_boost_cal": 0.1,
                          "defending_team_id": [10 if i < 5 else 7 for i in range(n)]})
    return pos, preds


def test_build_makes_both_groups_in_time_order_with_every_shot_on_the_plus_net():
    pos, preds = fake()
    df = build(pos, preds, n_average=6)
    assert (df.group == "leafs").sum() == 5 and (df.group == "average").sum() == 6
    assert (df.x > 0).all()  # all attack the +x net
    for _, g in df.groupby("group"):
        assert g["order"].tolist() == list(range(1, len(g) + 1))
    avg = build(pos, preds, n_average=6)  # seed 42: the draw repeats
    pd.testing.assert_frame_equal(df, avg)


def test_a_spot_that_disagrees_with_the_tables_distance_stops_the_export():
    pos, preds = fake(bad_distance=True)
    with pytest.raises(AssertionError, match="distance"):
        build(pos, preds, n_average=6)
