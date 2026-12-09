"""Tests for src/drift_flags.py (W2-B1 part 3)."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import drift_flags as df_
import drift_inputs as di

LIVE = ROOT / "live"
RANGES = {"shots_per_team_game": {"p01": 25.0, "p99": 34.0}, "goal_rate": {"p01": 0.07, "p99": 0.13}, "rating_spread": {"p01": 0.12, "p99": 0.36}}


def daily(n, **over):
    d = pd.DataFrame({"season": 2026, "game_date": [f"2027-01-{i + 1:02d}" for i in range(n)], "games": 8, "shots_per_team_game": 30.0,
                      "goal_rate": 0.10, "rating_spread": 0.25, "day_number": np.arange(n) + 30, "enough_games": True, "warm_up": False})
    for k, v in over.items():
        d[k] = v
    return d


def test_flags_hand_cases():
    d = daily(5)
    d.loc[0, "shots_per_team_game"] = 24.9       # just under the 1st percentile: low
    d.loc[1, "shots_per_team_game"] = 34.1       # just over the 99th: high
    d.loc[2, "shots_per_team_game"] = 25.0       # exactly on the edge: inside
    d.loc[3, "goal_rate"], d.loc[3, "enough_games"] = 0.0, False      # a light day is never judged, however odd
    d.loc[4, "rating_spread"], d.loc[4, "warm_up"] = 0.0, True        # warm-up day: the spread is small by construction
    f = df_.flag_days(d, RANGES)
    assert list(f["shots_per_team_game_flag"]) == ["low", "high", "", "", ""]
    assert list(f["goal_rate_flag"]) == [""] * 5 and list(f["rating_spread_flag"]) == [""] * 5
    assert list(f["goal_rate_counted"]) == [True, True, True, False, True]
    assert list(f["rating_spread_counted"]) == [True, True, True, False, False]       # a light day is skipped for every metric


def test_a_single_day_outside_is_not_a_watch_but_three_of_seven_on_one_side_is():
    d = daily(10)
    d.loc[9, "goal_rate"] = 0.2
    one = df_.summarize(df_.flag_days(d, RANGES), RANGES)["goal_rate"]
    assert one["days_outside"] == 1 and not one["watch"]
    d.loc[[5, 7, 9], "goal_rate"] = 0.2
    three = df_.summarize(df_.flag_days(d, RANGES), RANGES)["goal_rate"]
    assert three["watch"] and three["last_days_outside_same_side"] == 3 and three["last_days_counted"] == 7
    d.loc[[5, 7], "goal_rate"] = 0.01                     # same count but on opposite sides: no watch
    mixed = df_.summarize(df_.flag_days(d, RANGES), RANGES)["goal_rate"]
    assert mixed["last_days_outside_same_side"] == 2 and not mixed["watch"]
    d.loc[[0, 1, 2], "goal_rate"] = 0.2                   # old days (outside the last 7) do not count
    assert not df_.summarize(df_.flag_days(d.assign(goal_rate=0.10).assign(), RANGES), RANGES)["goal_rate"]["watch"]


def test_nothing_counted_says_no_data_yet(tmp_path):
    assert df_.drift_flags(tmp_path)["status"] == "no data yet"          # no game_shots.csv at all
    r = df_.summarize(df_.flag_days(daily(3, enough_games=False), RANGES), RANGES)
    assert all(v["counted_days"] == 0 and not v["watch"] for v in r.values())


def fake_live(tmp_path, bad_days=0):
    for f in ("game_xg.csv", "drift_ranges.json"):
        shutil.copy(LIVE / f, tmp_path / f)
    xg = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str})
    xg = xg[xg["season"] == 2026]
    gs = xg[["game_id", "game_date", "season", "team_id"]].assign(shots=30, goals=3.0)
    n = gs.groupby("game_date")["game_id"].nunique()
    days = sorted(n[n >= di.MIN_GAMES].index)                                # days that can be judged
    if bad_days:
        gs.loc[gs["game_date"].isin(days[-bad_days:]), ["shots", "goals"]] = [45, 4.5]   # far above the range on the last judged days; goal rate stays 0.10
    gs.to_csv(tmp_path / "game_shots.csv", index=False)
    xg.to_csv(tmp_path / "game_xg.csv", index=False)
    return days


def test_end_to_end_on_made_up_shot_counts_with_real_ratings(tmp_path):
    if not (LIVE / "game_xg.csv").exists():
        pytest.skip("no live files")
    fake_live(tmp_path)
    ok = df_.drift_flags(tmp_path)
    assert ok["status"] == "ok" and not any(v["watch"] for v in ok["metrics"].values())
    assert (ok["days"]["shots_per_team_game_flag"] == "").all()
    bad_dir = tmp_path / "bad"
    bad_dir.mkdir()
    fake_live(bad_dir, bad_days=4)
    bad = df_.drift_flags(bad_dir)
    assert bad["status"] == "watch" and bad["metrics"]["shots_per_team_game"]["watch"] and "Information only" in bad["note"]
    assert not bad["metrics"]["goal_rate"]["watch"]                          # only the shot counts were changed


def test_the_watchdog_writes_nothing_and_model_code_does_not_import_it(tmp_path):
    if not (LIVE / "game_xg.csv").exists():
        pytest.skip("no live files")
    fake_live(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    df_.drift_flags(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    for f in ("live_predict", "shadow_predict", "season_sim", "game_xg_logit", "v5_fixes", "market_study"):
        assert "drift_flags" not in (ROOT / "src" / f"{f}.py").read_text(), f
