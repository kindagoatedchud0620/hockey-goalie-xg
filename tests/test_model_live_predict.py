import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, "src")
import live_predict as lp
import live_grade as lg

NOW = datetime(2026, 10, 11, 12, 0, tzinfo=timezone.utc)  # 08:00 in New York on game day
TODAY = pd.Timestamp("2026-10-11").date()
MODEL = dict(model_version="v5-2026", season=2026, coef=dict(home_exp=1.2, away_exp=-1.2), intercept=0.17, baseline_rate=0.52)


def setup(tmp_path, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(10):  # 10 days of finished games, 4 per day, 8 teams
        date = (pd.Timestamp("2026-10-01") + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
        t = rng.permutation(8)
        for i in range(0, 8, 2):
            gid = f"20260200{d}{i}"
            h, a = rng.gamma(9, .3), rng.gamma(9, .3)
            rows += [dict(game_id=gid, game_date=date, season=2026, team_id=int(t[i]), opp_id=int(t[i+1]), is_home=True, xg_for=h, xg_against=a),
                     dict(game_id=gid, game_date=date, season=2026, team_id=int(t[i+1]), opp_id=int(t[i]), is_home=False, xg_for=a, xg_against=h)]
    pd.DataFrame(rows).to_csv(tmp_path / "game_xg.csv", index=False)
    t = rng.permutation(8)
    sched = pd.DataFrame([dict(game_id=f"20260201{i}", game_date="2026-10-11", start_utc="2026-10-11T23:00:00Z", home_id=int(t[i]), away_id=int(t[i+1])) for i in range(0, 8, 2)])
    sched = pd.concat([sched, pd.DataFrame([dict(game_id="2026010001", game_date="2026-10-11", start_utc="2026-10-11T23:00:00Z", home_id=0, away_id=1)])])  # preseason
    sched.to_csv(tmp_path / "schedule.csv", index=False)
    (tmp_path / "model_2026.json").write_text(json.dumps(MODEL))
    return tmp_path


def test_same_inputs_same_probabilities_and_regular_season_only(tmp_path):
    a = setup(tmp_path)
    lp.append_predictions(a, NOW, today=TODAY)
    p1 = pd.read_csv(a / "predictions.csv")
    assert len(p1) == 4 and p1["p_home"].between(0, 1).all() and (p1["model_version"] == "v5-2026").all()
    assert not p1["game_id"].astype(str).str.startswith("202601").any()
    (a / "predictions.csv").unlink()
    lp.append_predictions(a, NOW, today=TODAY)
    pd.testing.assert_frame_equal(p1, pd.read_csv(a / "predictions.csv"))


def test_append_only_skips_done_games_and_never_rewrites(tmp_path):
    setup(tmp_path)
    lp.append_predictions(tmp_path, NOW, today=TODAY)
    before = (tmp_path / "predictions.csv").read_bytes()
    assert lp.append_predictions(tmp_path, NOW, today=TODAY) == 0
    assert (tmp_path / "predictions.csv").read_bytes() == before
    s = pd.read_csv(tmp_path / "schedule.csv"); extra = s.iloc[[0]].copy(); extra["game_id"] = "2026029999"
    pd.concat([s, extra]).to_csv(tmp_path / "schedule.csv", index=False)
    lp.append_predictions(tmp_path, datetime(2026, 10, 11, 13, tzinfo=timezone.utc), today=TODAY)
    after = (tmp_path / "predictions.csv").read_bytes()
    assert after.startswith(before) and after.count(b"\n") == before.count(b"\n") + 1


def test_never_predicts_after_puck_drop(tmp_path):
    setup(tmp_path)
    assert lp.append_predictions(tmp_path, datetime(2026, 10, 11, 23, 30, tzinfo=timezone.utc), today=TODAY) == 0


def test_made_before_start_and_history_not_reaching_the_day(tmp_path):
    setup(tmp_path)
    lp.append_predictions(tmp_path, NOW, today=TODAY)
    p = pd.read_csv(tmp_path / "predictions.csv")
    assert (pd.to_datetime(p["made_at_utc"]) < pd.to_datetime(p["start_utc"])).all()
    hist = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(tmp_path / "schedule.csv", dtype={"game_id": str, "game_date": str}).iloc[:4].assign(game_date="2026-10-05")
    with pytest.raises(AssertionError):
        lp.features_for(hist, sched)


def test_future_xg_cannot_change_a_prediction(tmp_path):
    setup(tmp_path)
    hist = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(tmp_path / "schedule.csv", dtype={"game_id": str, "game_date": str}).iloc[:4]
    p = lp.predict_batch(hist, sched, MODEL)
    late = pd.concat([hist, hist.iloc[:4].assign(game_id="2026020999", game_date="2026-10-20", xg_for=9.0, xg_against=9.0)])
    with pytest.raises(AssertionError):  # history reaching the scheduled day is refused
        lp.predict_batch(late, sched, MODEL)
    assert np.isfinite(p).all()


def test_grade_progress(tmp_path):
    rng = np.random.default_rng(3)
    n = 400
    p = rng.uniform(.35, .65, n); y = rng.random(n) < p
    pd.DataFrame(dict(game_id=[f"2026{i:06d}" for i in range(n)], game_date="2026-11-01", start_utc="x", home_id=1, away_id=2,
                      p_home=p, made_at_utc="x", model_version="v5-2026")).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(dict(game_id=[f"2026{i:06d}" for i in range(n)], game_date="2026-11-01", home_win=y)).to_csv(tmp_path / "results.csv", index=False)
    (tmp_path / "model_2026.json").write_text(json.dumps(MODEL))
    s = lg.main(tmp_path)
    assert s["games"] == n and 0.7 < s["slope"] < 1.4
    pd.DataFrame(dict(game_id=["2026000000"], game_date="2026-11-01", home_win=[True])).to_csv(tmp_path / "results.csv", index=False)
    assert lg.main(tmp_path) is None  # too few games: no grade


DATA = Path("data/processed/games.parquet")
@pytest.mark.skipif(not DATA.exists() or not Path("data/processed/predictions_oos.parquet").exists(), reason="needs the local data")
def test_live_code_is_the_frozen_recipe_on_real_data():
    """Replay 2025-26 as if live: fit on 2024-25 with the 2023-24 + 2024-25 intercept, predict a few days from earlier games only.
    Must equal the 'home' fix's 2025-26 walk-forward predictions exactly."""
    import v5_fixes as fx, v5_walkforward as wf
    ctx = wf.load_context()
    wfp = fx.make_predict(("home",))(ctx, 2025)
    fit = ctx.games[ctx.games["season"] == 2024]
    coef = lp.fit_coefficients(ctx.F, fit, fx.home_offset(ctx, 2025))
    model = dict(season=2025, coef=dict(home_exp=coef[0], away_exp=coef[1]), intercept=fx.home_offset(ctx, 2025))
    tg = ctx.tg.rename(columns={"team": "team_id", "opp": "opp_id"})
    s = ctx.games[ctx.games["season"] == 2025]
    for day in np.array(sorted(s["game_date"].unique()))[[0, 1, 30, 90, 150]]:
        today = s[s["game_date"] == day]
        hist = tg[(tg["season"] == 2025) & (tg["game_date"] < day)]
        sched = today[["game_id", "game_date", "home_id", "away_id"]].reset_index(drop=True)
        sched["start_utc"] = "x"
        assert all(lp.season_of(g) == 2025 for g in sched["game_id"])
        p = lp.predict_batch(hist, sched, {**model})
        np.testing.assert_allclose(p, wfp.loc[sched["game_id"]].to_numpy(), atol=1e-9, rtol=0)


def test_only_todays_games_are_predicted_and_a_same_day_rerun_adds_nothing(tmp_path):
    setup(tmp_path)
    s = pd.read_csv(tmp_path / "schedule.csv")
    reg = s[s["game_id"].astype(str).str[4:6] == "02"]
    later = []
    for k, day in ((1, "2026-10-12"), (2, "2026-10-13")):  # 3-day schedule: today, +1, +2
        d = reg.copy(); d["game_id"] = d["game_id"].astype(int) + 100 * k; d["game_date"] = day; d["start_utc"] = f"{day}T23:00:00Z"
        later.append(d)
    pd.concat([s] + later).to_csv(tmp_path / "schedule.csv", index=False)
    assert lp.append_predictions(tmp_path, NOW, today=TODAY) == 4
    p = pd.read_csv(tmp_path / "predictions.csv")
    assert set(p["game_date"]) == {"2026-10-11"}
    before = (tmp_path / "predictions.csv").read_bytes()
    assert lp.append_predictions(tmp_path, NOW, today=TODAY) == 0
    assert (tmp_path / "predictions.csv").read_bytes() == before
    # tomorrow morning: today's games finished and are in the history; only the next day is added
    hist = pd.read_csv(tmp_path / "game_xg.csv")
    new = hist.iloc[:2].copy(); new["game_id"] = "2026020999"; new["game_date"] = "2026-10-11"
    pd.concat([hist, new]).to_csv(tmp_path / "game_xg.csv", index=False)
    assert lp.append_predictions(tmp_path, datetime(2026, 10, 12, 12, tzinfo=timezone.utc), today=pd.Timestamp("2026-10-12").date()) == 4
    assert set(pd.read_csv(tmp_path / "predictions.csv")["game_date"]) == {"2026-10-11", "2026-10-12"}


def test_same_day_rerun_after_games_finished_does_not_crash_or_use_them(tmp_path):
    setup(tmp_path)
    hist = pd.read_csv(tmp_path / "game_xg.csv")
    new = hist.iloc[:2].copy(); new["game_id"] = "2026020998"; new["game_date"] = "2026-10-11"
    pd.concat([hist, new]).to_csv(tmp_path / "game_xg.csv", index=False)  # a today game already finished and in history
    assert lp.append_predictions(tmp_path, NOW, today=TODAY) == 4


def test_grade_reports_gaps(tmp_path):
    pd.DataFrame(dict(game_id=["2026020001"], game_date="2026-10-10", start_utc="x", home_id=1, away_id=2, p_home=.5, made_at_utc="x", model_version="v5-2026")).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(dict(game_id=["2026020001", "2026020002", "2026020003"], game_date=["2026-10-10", "2026-10-10", "2026-10-09"], home_win=True)).to_csv(tmp_path / "results.csv", index=False)
    g = lg.gaps(tmp_path)
    assert g["finished_without_prediction"] == 1  # 002; 003 is before the first prediction, so not a gap
