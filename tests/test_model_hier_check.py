import sys
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import hier_prediction_check as h


def rows():
    r = []
    for gid, season, shots, shr, mean, y in [
        (1, 2023, 800, -5.0, -4.0, 0.5), (1, 2024, 900, 2.0, -3.0, 0.7), (1, 2025, 1000, 0.0, -1.0, 1.0),   # test goalie
        (2, 2023, 600, 3.0, -3.0, 1.0), (2, 2025, 700, 1.0, 0.0, -1.0),                                     # latest earlier = 2023
        (3, 2024, 800, 1.0, 0.0, 0.0), (3, 2025, 400, 1.0, 0.0, 0.0),                                       # under 500 shots in 2025
        (4, 2025, 900, 1.0, 0.0, 0.0),                                                                       # no earlier row
    ]:
        r.append(dict(goalie_id=gid, season=season, shots_faced=shots, gsax_shrunk=shr, league_mean_gsax=mean, y=y))
    return pd.DataFrame(r)


def test_test_set_selection_and_current_prediction():
    t = h.test_set(rows()).set_index("goalie_id")
    assert set(t.index) == {1, 2}                       # goalie 3 (400 shots) and 4 (no history) are out
    assert t.loc[1, "pred_current"] == (2.0 - -3.0) * 100 / 900   # latest earlier season (2024), not 2023
    assert t.loc[2, "pred_current"] == (3.0 - -3.0) * 100 / 600
    assert t.loc[1, "y"] == 1.0 and t.loc[1, "w"] == 1000


def test_weighted_mse():
    assert h.wmse([0, 0], [1, 3], [1, 1]) == 5.0
    assert h.wmse([0, 0], [1, 3], [3, 1]) == 3 * 1 / 4 + 9 / 4


def test_fit_never_sees_test_season(monkeypatch):
    seen = {}
    def fake_fit(r, target_accept):
        seen["seasons"] = set(r["season"]); raise SystemExit("stop after fit rows captured")
    monkeypatch.setattr(h.gh, "make_rows", lambda p: rows())
    import pytest
    with pytest.raises(SystemExit):
        h.main(preds=pd.DataFrame(), fit=fake_fit)
    assert seen["seasons"] == {2023, 2024}
