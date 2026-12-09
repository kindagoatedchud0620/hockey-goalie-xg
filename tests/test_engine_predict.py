"""W3-B6: the frozen engine recorder. Same numbers as the walk-forward engine, append-only, no market file."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, "src")
sys.path.insert(0, "tests")
import engine_predict as ep
import poisson_engine as pe
from test_model_live_predict import setup, NOW, TODAY

PARAMS = {"a_away": 0.1, "home_gap": 0.07, "b": 0.9, "fallback_home": 2.8, "fallback_away": 2.8, "tie_scale": 1.25,
          "ot_alpha": 0.05, "ot_gamma": 0.8, "ot_home_rate": 0.54, "ended_ot_share": 0.7}


def engine_setup(tmp_path):
    setup(tmp_path)
    (tmp_path / "engine").mkdir()
    (tmp_path / "engine" / "engine_2026.json").write_text(json.dumps({"model_version": "engine-2026", "season": 2026, "params": PARAMS}))
    return tmp_path


def test_writes_todays_regular_games_once_append_only(tmp_path):
    engine_setup(tmp_path)
    assert ep.append_engine(tmp_path, NOW, today=TODAY) == 4  # the preseason game is skipped
    d = pd.read_csv(tmp_path / "engine_predictions.csv", dtype={"game_id": str})
    assert list(d.columns) == ep.COLS and d["p_home"].between(0, 1).all() and (d["lambda_home"] > 0).all() and d["p_ot"].between(0, 1).all()
    before = (tmp_path / "engine_predictions.csv").read_bytes()
    assert ep.append_engine(tmp_path, NOW, today=TODAY) == 0 and (tmp_path / "engine_predictions.csv").read_bytes() == before


def test_not_after_puck_drop_and_not_other_days(tmp_path):
    engine_setup(tmp_path)
    late = pd.Timestamp("2026-10-12T00:30:00Z").to_pydatetime()
    assert ep.append_engine(tmp_path, late, today=TODAY) == 0  # all four started
    assert ep.append_engine(tmp_path, NOW, today=pd.Timestamp("2026-10-12").date()) == 0  # no games that day


def test_no_engine_file_means_nothing_written(tmp_path):
    setup(tmp_path)
    assert ep.append_engine(tmp_path, NOW, today=TODAY) == 0
    assert not (tmp_path / "engine_predictions.csv").exists()


def test_never_touches_v5_or_market_files(tmp_path):
    engine_setup(tmp_path)
    (tmp_path / "market.csv").write_text("secret")
    before = {f.name: f.read_bytes() for f in tmp_path.iterdir() if f.is_file()}
    ep.append_engine(tmp_path, NOW, today=TODAY)
    after = {f.name: f.read_bytes() for f in tmp_path.iterdir() if f.is_file()}
    assert {k for k in after if after[k] != before.get(k)} == {"engine_predictions.csv"}
    src = Path(ep.__file__).read_text().lower()
    for word in ("market", "odds", "model_2026", "live_predictions"):
        assert word not in src.replace("engine_predictions.csv", "")


def test_p_over_matches_the_engine_and_is_monotone():
    lh, la = np.array([3.1, 2.4]), np.array([2.9, 2.6])
    t = pe.price_rates(lh, la, PARAMS, lines=(5.5, 6.5))
    assert ep.p_over(lh, la, 5.5, PARAMS) == pytest.approx(t["p_over_5.5"].to_numpy())
    assert (ep.p_over(lh, la, 5.5, PARAMS) > ep.p_over(lh, la, 6.5, PARAMS)).all()
    # recorded rates give the same price as the full engine from ratings
    full = pe.price([2.9, 2.7], [2.8, 2.6], PARAMS, lines=(6.5,))
    assert ep.p_over(full["lam_home"], full["lam_away"], 6.5, PARAMS) == pytest.approx(full["p_over_6.5"].to_numpy())


@pytest.mark.skipif(not (Path("data/processed/predictions_oos.parquet")).exists(), reason="needs data/")
def test_same_numbers_as_the_walk_forward_engine_on_a_past_date():
    import v5_walkforward as wf
    ctx = wf.load_context()
    games = pe.regulation_goals(ctx.games)
    params = pe.fit(ctx.F, games[games["season"] == 2024])  # the walk-forward fit for 2025-26
    wfw = pe.price(ctx.F.loc[games[games["season"] == 2025]["game_id"], "home_exp"], ctx.F.loc[games[games["season"] == 2025]["game_id"], "away_exp"], params)
    wfw.index = games[games["season"] == 2025]["game_id"].to_numpy()
    day = games[games["season"] == 2025]["game_date"].iloc[400]
    hist = ctx.tg.rename(columns={"team": "team_id", "opp": "opp_id"})[["game_id", "game_date", "season", "team_id", "opp_id", "is_home", "xg_for", "xg_against"]]
    hist = hist[hist["game_date"] < day]
    sched = games[games["game_date"] == day][["game_id", "game_date", "home_id", "away_id"]].reset_index(drop=True)
    assert len(sched) >= 3
    live = ep.predict_rates(hist, sched, params)
    for c in ("lam_home", "lam_away", "p_home", "p_ot", "p_over_5.5", "p_over_6.5"):
        assert live[c].to_numpy() == pytest.approx(wfw.loc[sched["game_id"], c].to_numpy(), abs=1e-9), c
