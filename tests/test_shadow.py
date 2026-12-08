import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from scipy.special import expit, logit
sys.path.insert(0, "src")
import game_eval as ev
import live_predict as lp
import shadow_grade as sg
import shadow_predict as sp
from test_model_live_predict import setup, NOW, TODAY, MODEL


def shadow_setup(tmp_path):
    setup(tmp_path)
    hist = pd.read_csv(tmp_path / "game_xg.csv")
    h = hist[hist["is_home"]]
    pd.DataFrame(dict(game_id=h["game_id"], game_date=h["game_date"], season=2026, home_id=h["team_id"], away_id=h["opp_id"],
                      home_win=h["xg_for"] > h["xg_against"], end_type="REG")).to_csv(tmp_path / "results.csv", index=False)
    (tmp_path / "shadow").mkdir()
    (tmp_path / "shadow" / "recal.json").write_text(json.dumps(dict(model="recal", season=2026, a=0.1, b=0.8)))
    (tmp_path / "shadow" / "more.json").write_text(json.dumps(dict(model="more", season=2026, coef=dict(home_exp=0.9, away_exp=-0.9), intercept=0.17)))
    ratings = {str(t): 1500.0 + 40 * t for t in range(8)}
    (tmp_path / "shadow" / "elo.json").write_text(json.dumps(dict(model="elo", K=16, HOME=20, REVERT=0.4, ratings_season=2025, ratings=ratings)))
    return tmp_path


def test_nightly_writes_todays_games_for_each_model_once_and_touches_no_v5_file(tmp_path):
    shadow_setup(tmp_path)
    v5_before = (tmp_path / "model_2026.json").read_bytes()
    assert sp.append_shadow(tmp_path, NOW, today=TODAY) == 12  # 4 regular games x 3 models; the preseason game is skipped
    d = pd.read_csv(tmp_path / "shadow_predictions.csv", dtype={"game_id": str})
    assert list(d.columns) == sp.SHADOW_COLS and set(d["model"]) == set(sp.MODELS) and d["p_home"].between(0, 1).all()
    assert not d["game_id"].str.startswith("202601").any()
    before = (tmp_path / "shadow_predictions.csv").read_bytes()
    assert sp.append_shadow(tmp_path, NOW, today=TODAY) == 0 and (tmp_path / "shadow_predictions.csv").read_bytes() == before
    assert (tmp_path / "model_2026.json").read_bytes() == v5_before and not (tmp_path / "predictions.csv").exists()


def test_a_pair_already_written_is_skipped_and_never_after_puck_drop(tmp_path):
    shadow_setup(tmp_path)
    sp.append_shadow(tmp_path, NOW, today=TODAY)
    p = tmp_path / "shadow_predictions.csv"
    d = pd.read_csv(p, dtype={"game_id": str})
    d[d["model"] != "elo"].to_csv(p, index=False)  # pretend elo was never written
    assert sp.append_shadow(tmp_path, NOW, today=TODAY) == 4
    assert sp.append_shadow(tmp_path, datetime(2026, 10, 11, 23, 30, tzinfo=timezone.utc), today=TODAY) == 0
    (tmp_path / "shadow_predictions.csv").unlink()
    assert sp.append_shadow(tmp_path, datetime(2026, 10, 11, 23, 30, tzinfo=timezone.utc), today=TODAY) == 0


def test_recal_and_more_follow_their_recipes(tmp_path):
    shadow_setup(tmp_path)
    sp.append_shadow(tmp_path, NOW, today=TODAY)
    d = pd.read_csv(tmp_path / "shadow_predictions.csv", dtype={"game_id": str})
    hist = pd.read_csv(tmp_path / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    sched = pd.read_csv(tmp_path / "schedule.csv", dtype={"game_id": str, "game_date": str})
    sched = sched[sched["game_id"].map(lp.is_regular)].reset_index(drop=True)
    pm = lp.predict_batch(hist, sched, MODEL)
    rc = d[d["model"] == "recal"].set_index("game_id")["p_home"].loc[sched["game_id"]].to_numpy()
    np.testing.assert_allclose(rc, np.round(expit(0.1 + 0.8 * logit(pm)), 6), atol=1e-9)
    mo = d[d["model"] == "more"].set_index("game_id")["p_home"].loc[sched["game_id"]].to_numpy()
    np.testing.assert_allclose(mo, np.round(lp.predict_batch(hist, sched, dict(season=2026, coef=dict(home_exp=0.9, away_exp=-0.9), intercept=0.17)), 6), atol=1e-9)


def test_elo_by_hand():
    m = dict(K=16, HOME=20, REVERT=0.4, ratings_season=2025, ratings={"0": 1600.0, "1": 1500.0})
    empty = pd.DataFrame(columns=["game_id", "game_date", "season", "home_id", "away_id", "home_win"])
    r = sp.elo_ratings_before(m, empty, 2026, "2026-10-05")
    assert r[0] == pytest.approx(1560.0) and r[1] == pytest.approx(1500.0)  # reversion 0.4 toward 1500, applied once
    p = sp.elo_prob(r, 0, 1, 20)
    assert p == pytest.approx(1 / (1 + 10 ** (-(1560 + 20 - 1500) / 400)))
    day1 = pd.DataFrame([dict(game_id="2026020001", game_date="2026-10-05", season=2026, home_id=0, away_id=1, home_win=True)])
    r2 = sp.elo_ratings_before(m, day1, 2026, "2026-10-06")
    delta = 16 * (1 - p)
    assert r2[0] == pytest.approx(1560 + delta) and r2[1] == pytest.approx(1500 - delta)  # reversion once, then one update
    assert sp.elo_ratings_before(m, day1, 2026, "2026-10-05")[0] == pytest.approx(1560.0)  # same-day game is not used


def test_promotion_rule_pieces():
    rng = np.random.default_rng(5)
    n = 4000
    z = rng.normal(0, 0.8, n); pt = expit(z); y = (rng.random(n) < pt).astype(int)
    main = expit(0.55 * z + rng.normal(0, 0.5, n))          # a weaker forecaster
    good = pt                                               # truth: lower log loss, slope about 1
    over = expit(2.0 * z)                                   # lower tail risk ignored: overconfident, slope about 0.5
    g = sg.decide(y, main, good)
    assert g["c1"] and g["c2"] and g["wins"] and g["low"] > 0
    o = sg.decide(y, main, over)
    assert not o["c2"] and not o["wins"]
    assert not sg.decide(y, good, main)["c1"]               # a worse challenger never passes (1)
    assert not sg.decide(y, main, main)["wins"]             # identical forecasts: gap 0


def test_paired_range_is_the_same_bootstrap_as_game_eval_and_98_33_is_wider_than_95():
    rng = np.random.default_rng(6)
    y = rng.integers(0, 2, 300); a = rng.uniform(.3, .7, 300); b = rng.uniform(.3, .7, 300)
    gap, lo, hi = sg.paired_range(y, a, b, conf=0.95)
    g2, l2, h2 = ev.bootstrap_gap(y, b, a)  # baseline = a, model = b: baseline minus model = a minus b
    assert (gap, lo, hi) == pytest.approx((g2, l2, h2), abs=1e-12)
    _, lo2, hi2 = sg.paired_range(y, a, b)
    assert lo2 < lo and hi2 > hi and sg.CONF == pytest.approx(1 - 0.05 / 3)


def test_grade_main_prints_progress_only_and_decides(tmp_path, capsys):
    rng = np.random.default_rng(7)
    n = 150
    ids = [f"2026{i:06d}" for i in range(n)]
    z = rng.normal(0, .6, n); y = rng.random(n) < expit(z)
    pd.DataFrame(dict(game_id=ids, p_home=expit(.5 * z))).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(dict(game_id=ids * 3, model=np.repeat(sg.CHALLENGERS, n), p_home=np.r_[expit(z), expit(.5 * z), expit(3 * z)], made_at_utc="x")).to_csv(tmp_path / "shadow_predictions.csv", index=False)
    pd.DataFrame(dict(game_id=ids, home_win=y)).to_csv(tmp_path / "results.csv", index=False)
    out = sg.main(tmp_path)
    assert "PROGRESS ONLY" in capsys.readouterr().out and set(out) == set(sg.CHALLENGERS)


def test_source_guards():
    for f in Path("src").glob("shadow_*.py"):
        txt = f.read_text()
        assert "market" not in txt.lower() and "odds" not in txt.lower(), f
        for line in txt.splitlines():
            if "predictions.csv" in line.replace("shadow_predictions.csv", "") or "model_2026" in line:
                assert "to_csv" not in line and "write" not in line and "open(" not in line, f"{f}: {line}"


# ---- real-data replays (skipped if data/ is missing) ----
DATA = Path("data/processed")
needs_data = pytest.mark.skipif(not (DATA / "games.parquet").exists() or not (DATA / "predictions_oos.parquet").exists(), reason="needs the local data")


def replay_days(ctx):
    s = ctx.games[ctx.games["season"] == 2025]
    return np.array(sorted(s["game_date"].unique()))[[0, 1, 30, 90, 150]], s


def replay(ctx, model, days, s):
    tg = ctx.tg.rename(columns={"team": "team_id", "opp": "opp_id"})
    out = {}
    for day in days:
        sched = s[s["game_date"] == day][["game_id", "game_date", "home_id", "away_id"]].reset_index(drop=True)
        hist = tg[(tg["season"] == 2025) & (tg["game_date"] < day)]
        out[day] = (sched, lp.predict_batch(hist, sched, model), hist)
    return out


@needs_data
def test_recal_replays_its_walk_forward_with_the_2024_era_fit():
    import v5_fixes as fx, v5_walkforward as wf
    ctx = wf.load_context()
    wfp = fx.make_predict(("home", "recal"))(ctx, 2025)
    y, p = fx.calibration_data(ctx, 2025, frozenset({"home"}))  # the main recipe's 2024-25 walk-forward predictions vs outcomes
    a, b = fx.calibration_map(y, p)
    off = fx.home_offset(ctx, 2025)
    coef = lp.fit_coefficients(ctx.F, ctx.games[ctx.games["season"] == 2024], off)
    main = dict(season=2025, coef=dict(home_exp=coef[0], away_exp=coef[1]), intercept=off)
    days, s = replay_days(ctx)
    for day, (sched, pm, _) in replay(ctx, main, days, s).items():
        np.testing.assert_allclose(sp.recal_apply(pm, a, b), wfp.loc[sched["game_id"]].to_numpy(), atol=1e-9, rtol=0)


@needs_data
def test_more_replays_its_walk_forward_with_the_2024_era_fit():
    import v5_fixes as fx, v5_walkforward as wf
    ctx = wf.load_context()
    wfp = fx.make_predict(("home", "more"))(ctx, 2025)
    off = fx.home_offset(ctx, 2025)
    coef = lp.fit_coefficients(ctx.F, ctx.games[ctx.games["season"].isin([2023, 2024])], off)  # the 2024-era version of 2024-25 + 2025-26
    days, s = replay_days(ctx)
    for day, (sched, p, _) in replay(ctx, sp.more_model(2025, coef, off), days, s).items():
        np.testing.assert_allclose(p, wfp.loc[sched["game_id"]].to_numpy(), atol=1e-9, rtol=0)


@needs_data
def test_elo_replays_pred_elo_for_2024_25():
    import game_elo as ge
    games = pd.read_parquet(DATA / "games.parquet")
    saved_at = 2023  # the 2024-era version of "ratings at the end of the last finished season"
    _, rating = ge.run_elo(games[games["season"] <= saved_at], **sp.ELO_SETTINGS)
    model = dict(sp.ELO_SETTINGS, ratings_season=saved_at, ratings={str(t): r for t, r in rating.items()})
    ref = pd.read_parquet(DATA / "pred_elo.parquet").set_index("game_id")["p_home"]
    cur = games[games["season"] == 2024]
    for day in sorted(cur["game_date"].unique()):
        r = sp.elo_ratings_before(model, games, 2024, day)
        today = cur[cur["game_date"] == day]
        p = [sp.elo_prob(r, h, a, model["HOME"]) for h, a in zip(today["home_id"], today["away_id"])]
        np.testing.assert_allclose(p, ref.loc[today["game_id"]].to_numpy(), atol=1e-12, rtol=0)
