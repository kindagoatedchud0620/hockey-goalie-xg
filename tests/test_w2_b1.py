"""Tests for W2-B1: why_pick, the monthly calibration table and the run log."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.special import expit, logit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import live_grade as lg
import live_predict as lp
import runs_log
import why_pick as wp

LIVE = ROOT / "live"


# ---- why_pick on the real predictions ----
@pytest.fixture(scope="module")
def files():
    pred = pd.read_csv(LIVE / "predictions.csv", dtype={"game_id": str})
    hist = pd.read_csv(LIVE / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    if pred.empty:
        pytest.skip("no predictions yet")
    return pred, hist


def test_the_parts_add_to_the_logit_of_every_stored_prediction(files):
    pred, hist = files
    model = json.loads((LIVE / "model_2026.json").read_text())
    for day, d in pred.groupby("game_date"):
        sched = d[["game_id", "game_date", "start_utc", "home_id", "away_id"]].reset_index(drop=True)
        exact = lp.predict_batch(hist[hist["game_date"] < day], sched, model)       # the nightly code, unrounded
        for gid, pe in zip(sched["game_id"], exact):
            w = wp.why_pick(gid, pred=pred, hist=hist)
            assert w["logit"] == pytest.approx(logit(pe), abs=1e-9)                  # parts add to the logit of the exact probability
            assert w["intercept"] + w["home_rating"] + w["away_rating"] == pytest.approx(w["logit"], abs=1e-12)
            assert abs(w["p_from_parts"] - w["stored_p_home"]) <= 5e-7 + 1e-12       # the stored number is rounded to 6 decimals
            assert abs(w["rounding_gap"]) <= 5e-7 / (w["stored_p_home"] * (1 - w["stored_p_home"])) + 1e-9


def test_why_pick_terms_are_coefficient_times_rating(files):
    pred, hist = files
    w = wp.why_pick(pred["game_id"].iloc[0], pred=pred, hist=hist)
    m = json.loads((LIVE / "model_2026.json").read_text())
    assert w["intercept"] == m["intercept"] and w["home_rating"] == pytest.approx(m["coef"]["home_exp"] * w["home_exp"])
    assert w["away_rating"] == pytest.approx(m["coef"]["away_exp"] * w["away_exp"]) and "Home chance" in w["text"]


def test_why_pick_unknown_game_says_so(files):
    pred, hist = files
    with pytest.raises(KeyError, match="no stored prediction"):
        wp.why_pick("2026029999", pred=pred, hist=hist)


# ---- monthly calibration ----
def fake_graded():
    rng = np.random.default_rng(0)
    rows = []
    for month, n, slope in (("2026-12", 400, 1.0), ("2027-01", 400, 0.4), ("2027-02", 12, 1.0)):
        p = rng.uniform(0.3, 0.7, n)
        y = (rng.random(n) < expit(slope * logit(p))).astype(int)
        rows.append(pd.DataFrame({"game_date": f"{month}-15", "p_home": p, "y": y, "base": 0.54}))
    return pd.concat(rows, ignore_index=True)


def test_monthly_table_flags_the_bad_month_and_skips_the_small_one():
    t = lg.monthly_calibration(fake_graded(), n=300).set_index("month")
    assert list(t["games"]) == [400, 400, 12]
    assert t.loc["2026-12", "enough"] and 0.8 <= t.loc["2026-12", "slope"] <= 1.3 and not t.loc["2026-12", "range_outside_band"]
    assert t.loc["2027-01", "slope"] < 0.7 and t.loc["2027-01", "outside_band"] and t.loc["2027-01", "range_outside_band"]
    assert t.loc["2027-01", "slope_low"] < t.loc["2027-01", "slope"] < t.loc["2027-01", "slope_high"]
    assert not t.loc["2027-02", "enough"] and np.isnan(t.loc["2027-02", "slope"]) and not t.loc["2027-02", "outside_band"]


def test_monthly_table_on_the_real_live_folder_runs():
    g = lg.graded(LIVE)
    t = lg.monthly_calibration(g, n=100)
    assert t["games"].sum() == len(g)
    assert (t["month"] == sorted(t["month"])).all()


# ---- run log ----
def test_run_log_appends_only_and_never_raises(tmp_path):
    f = tmp_path / "runs.csv"
    r1 = runs_log.log_run("a.py", {"W": np.int64(40), "x": [1, 2]}, {"ll": np.float64(0.6774251), "bad": float("nan")}, path=f)
    r2 = runs_log.log_run("b.py", {}, {"ll": 0.7}, path=f)
    t = pd.read_csv(f)
    assert list(t.columns) == runs_log.COLS and list(t["script"]) == ["a.py", "b.py"]
    assert json.loads(t["settings"][0]) == {"W": 40, "x": [1, 2]} and json.loads(t["score"][0]) == {"ll": 0.677425, "bad": None}
    assert len(t["git_commit"][0]) == 40 and r1["script"] == "a.py" and r2["score"] == '{"ll": 0.7}'
    first = f.read_text()
    runs_log.log_run("c.py", {}, {}, path=f)
    assert f.read_text().startswith(first)                           # old rows untouched
    f.write_text("other,header\n1,2\n")
    assert runs_log.log_run("d.py", {}, {}, path=f) is None and f.read_text() == "other,header\n1,2\n"
    assert runs_log.log_run("e.py", {}, {}, path=tmp_path / "runs.csv" / "nope.csv") is None    # a bad path is a warning, not a crash


def test_run_log_does_not_write_the_real_file_under_pytest():
    before = runs_log.DEFAULT.read_text() if runs_log.DEFAULT.exists() else None
    assert runs_log.log_run("x.py", {}, {}) is None
    assert (runs_log.DEFAULT.read_text() if runs_log.DEFAULT.exists() else None) == before


def test_training_scripts_log_at_the_end_only():
    for f in ("train_models", "game_xg_logit", "game_elo", "game_poisson", "v5_walkforward", "v5_fixes"):
        src = (ROOT / "src" / f"{f}.py").read_text()
        assert src.count("log_run(") == 1, f
        assert src.index("log_run(") > src.index("def main") if "def main" in src else True
