"""W3-B3: props lab. Hand numbers and the no-look-ahead poison test for the player rates."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import props_lab as pl


def _pg(last_a=7.0, last_b=9.0):
    rows = []
    for d, (a, b) in zip(["2024-10-01", "2024-10-02", "2024-10-03"], [(2.0, 0.0), (4.0, 0.0), (last_a, last_b)]):
        for p, v in (("A", a), ("B", b)):
            rows.append({"game_id": d, "game_date": d, "player": p, "group": "F", "shots": v, "xg": v / 10})
    return pd.DataFrame(rows).reset_index(drop=True)


def test_player_rate_hand_number():
    pg = _pg()
    r = pl.player_rates(pg, "shots", W=40, K=20)
    # before the third game: A has 2 + 4 = 6 shots in 2 games; the forward mean over the two earlier days is (2 + 4 + 0 + 0) / 4 = 1.5
    assert r[(pg["player"] == "A") & (pg["game_date"] == "2024-10-03")].iloc[0] == pytest.approx((6 + 20 * 1.5) / (2 + 20))
    # first game ever: no history and no earlier mean -> 0
    assert r[(pg["player"] == "A") & (pg["game_date"] == "2024-10-01")].iloc[0] == pytest.approx(0.0)


def test_player_rate_window_keeps_only_the_last_games():
    rows = [{"game_id": str(i), "game_date": f"2024-10-{i:02d}", "player": "A", "group": "F", "shots": float(i)} for i in range(1, 8)]
    r = pl.player_rates(pd.DataFrame(rows), "shots", W=3, K=0.0001)
    assert r.iloc[6] == pytest.approx((4 + 5 + 6) / 3, abs=1e-3)  # shots of games 4, 5, 6 only


def test_poison_future_never_changes_a_rate():
    a, b = pl.player_rates(_pg(), "shots"), pl.player_rates(_pg(last_a=1e6, last_b=-1e6), "shots")
    third = (_pg()["game_date"] == "2024-10-03").to_numpy()
    assert a[third].to_numpy() == pytest.approx(b[third].to_numpy(), abs=1e-12)  # third-day rates ignore the third-day numbers


def test_cluster_gap_hand_number_and_seed():
    ids = ["g1", "g1", "g2"]
    gap, lo, hi = pl.cluster_gap(ids, [0.1, 0.1, 0.3])
    assert gap == pytest.approx(0.5 / 3)
    assert pl.cluster_gap(ids, [0.1, 0.1, 0.3]) == (gap, lo, hi)
    assert lo <= gap <= hi


def test_baseline_uses_the_season_before():
    hist = pd.DataFrame({"season": [2023, 2023, 2024], "group": ["F", "D", "F"], "y": [1.0, 0.0, 0.0]})
    t = pd.DataFrame({"season": [2024, 2024], "group": ["F", "D"]})
    assert list(pl.baselines(t, hist, "y", by="group")) == [1.0, 0.0]


def test_read_roster(tmp_path):
    f = tmp_path / "2024020001.json"
    f.write_text(json.dumps({"id": 2024020001, "rosterSpots": [{"playerId": 7, "teamId": 3, "positionCode": "G"}]}))
    assert pl.read_roster(f) == [{"game_id": "2024020001", "player": 7, "team": 3, "pos": "G"}]


@pytest.mark.skipif(not pl.CACHE.exists(), reason="player_games cache not built")
def test_real_table_shapes():
    pg = pd.read_parquet(pl.CACHE)
    st = pg[(pg["group"] == "G") & pg["started"]]
    assert st.groupby("game_id").size().eq(2).all()  # one starter per team
    assert (pg[pg["group"] != "G"]["shots"] >= 0).all()
    assert pg["season"].min() == 2023


def test_module_reads_no_live_or_market_file():
    src = Path(pl.__file__).read_text().lower()
    for word in ("live/", "market", "predictions.csv", "model_2026"):
        assert word not in src.replace("no prop odds", "")
