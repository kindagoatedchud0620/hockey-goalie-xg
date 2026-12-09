import json
import re
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
sys.path.insert(0, "src")
import dashboard as db

LIVE = Path("live")


def fake_live(tmp_path, n_days=40, per_day=5, with_market=True, with_shadow=True, seed=0):
    rng = np.random.default_rng(seed)
    pred, res, mkt, sh = [], [], [], []
    for d in range(n_days):
        day = (pd.Timestamp("2026-12-08") + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
        for i in range(per_day):
            gid = f"2026{d:03d}{i:03d}"
            z = rng.normal(0, .5); pt = expit(.15 + z); y = rng.random() < pt
            p = expit(.15 + .7 * z + rng.normal(0, .25))
            start = f"{day}T23:00:00Z"
            pred.append(dict(game_id=gid, game_date=day, start_utc=start, home_id=int(rng.integers(1, 9)), away_id=9, p_home=round(p, 6), made_at_utc=f"{day}T13:00:00Z", model_version="v5-2026"))
            res.append(dict(game_id=gid, game_date=day, season=2026, home_id=1, away_id=2, home_win=bool(y), end_type="REG"))
            mo = float(np.clip(expit(.15 + z) + rng.normal(0, .02), .2, .8)); cl = float(np.clip(mo + rng.normal(0, .02), .2, .8))
            mkt += [dict(game_id=gid, snapshot_utc=f"{day}T13:00:00Z", start_utc=start, minutes_before_start=600, home_nv_prob=mo, n_books=8, home_med_price=round(1 / mo * .96, 3), away_med_price=round(1 / (1 - mo) * .96, 3), kind="morning"),
                    dict(game_id=gid, snapshot_utc=f"{day}T22:45:00Z", start_utc=start, minutes_before_start=15, home_nv_prob=cl, n_books=8, home_med_price=round(1 / cl * .96, 3), away_med_price=round(1 / (1 - cl) * .96, 3), kind="pre")]
            for m, q in (("recal", .8 * z + .15), ("more", .6 * z + .15), ("elo", .3 * z + .15)):
                sh.append(dict(game_id=gid, model=m, p_home=round(float(expit(q + rng.normal(0, .2))), 6), made_at_utc=f"{day}T13:00:01Z"))
    pd.DataFrame(pred).to_csv(tmp_path / "predictions.csv", index=False)
    pd.DataFrame(res).to_csv(tmp_path / "results.csv", index=False)
    (tmp_path / "model_2026.json").write_text(json.dumps(dict(model_version="v5-2026", season=2026, baseline_rate=0.52)))
    if with_market:
        pd.DataFrame(mkt).to_csv(tmp_path / "market.csv", index=False)
    if with_shadow:
        pd.DataFrame(sh).to_csv(tmp_path / "shadow_predictions.csv", index=False)
    return tmp_path


def page(out):
    return (Path(out) / "index.html").read_text()


def no_outside_world(t):
    # W2-I2 (D82): Plotly is allowed, from the local copy only. Inline scripts must be Plotly's own chart code.
    assert "@import" not in t and "<link" not in t
    for src in re.findall(r"""<script[^>]*\bsrc=['"]([^'"]+)['"]""", t):
        assert src.endswith("plotly.min.js"), f"outside script: {src}"
    inline = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", t, flags=re.S)
    assert all("Plotly" in body for body in inline), "an inline script that is not Plotly's"
    for u in re.findall(r"""(?:src|href)=['"](https?://[^'"]+)['"]""", t):
        assert u.startswith("https://github.com/"), u


def test_builds_on_the_real_live_folder_today(tmp_path):
    t0 = time.time()
    db.build(LIVE, tmp_path)
    t = page(tmp_path)
    assert time.time() - t0 < 60
    assert "PROGRESS ONLY" in t and "Odds data: The Odds API" in t and "Fake money only. No real bets." in t
    assert "could not be built" not in t  # no section crashed on the real files
    no_outside_world(t)


def test_builds_on_an_empty_live_folder(tmp_path):
    (tmp_path / "live").mkdir()
    db.build(tmp_path / "live", tmp_path / "site")
    t = page(tmp_path / "site")
    assert "PROGRESS ONLY" in t and "No predictions yet" in t and "Not enough games yet" in t and "could not be built" not in t
    no_outside_world(t)
    # The committed risk-lab charts are the only PNGs allowed on an empty page (W1-I3: simulated, not live data).
    assert {p.name for p in (tmp_path / "site").glob("*.png")} <= {"risk_ruin.png", "risk_fan.png"}


def test_builds_on_a_one_day_live_folder(tmp_path):
    live = fake_live(tmp_path / "l", n_days=1, per_day=4) if (tmp_path / "l").mkdir() is None else None
    db.build(live, tmp_path / "site")
    t = page(tmp_path / "site")
    assert t.count("Not enough games yet") == 7 and "could not be built" not in t  # 6 (W1-I3) + the monthly chart note (W2-I2) and "4 graded games" in t.replace("<b>", "").replace("</b>", "")


def test_fake_200_game_folder_builds_every_chart_with_ranges_and_no_verdict(tmp_path):
    (tmp_path / "l").mkdir()
    live = fake_live(tmp_path / "l")  # 40 days x 5 = 200 games
    t0 = time.time()
    db.build(live, tmp_path / "site")
    t = page(tmp_path / "site")
    assert time.time() - t0 < 60
    assert "Not enough games yet" not in t and "could not be built" not in t
    for png in ("running_log_loss.png", "calibration.png", "bankroll.png", "clv.png", "shadows.png"):
        assert (tmp_path / "site" / png).stat().st_size > 5000 and png in t
    assert "95% range" in t and "98.33% range" in t and "PROGRESS ONLY" in t
    assert not re.search(r"\b(PASS|FAIL|WOULD WIN)\b", t)  # never a verdict before the end of 2027-28
    no_outside_world(t)


def test_a_chart_with_few_games_shows_the_note_and_the_rest_still_build(tmp_path):
    (tmp_path / "l").mkdir()
    live = fake_live(tmp_path / "l", with_market=False, with_shadow=False)
    db.build(live, tmp_path / "site")
    t = page(tmp_path / "site")
    assert (tmp_path / "site" / "running_log_loss.png").exists() and (tmp_path / "site" / "calibration.png").exists()
    assert not (tmp_path / "site" / "bankroll.png").exists() and t.count("Not enough games yet") == 4  # 4 = + the beat-Elo bar note (W1-I3)


def test_a_broken_section_does_not_blank_the_page(tmp_path, monkeypatch):
    (tmp_path / "l").mkdir()
    live = fake_live(tmp_path / "l")
    monkeypatch.setattr(db.mg, "paper_trade", lambda g: 1 / 0)
    db.build(live, tmp_path / "site")
    t = page(tmp_path / "site")
    assert "could not be built" in t and "ZeroDivisionError" in t and "running_log_loss.png" in t


def test_sim_text_picks_the_nearest_size():
    assert "far below" in db.sim_text(10) and "24%" in db.sim_text(10)
    assert "77%" in db.sim_text(2000) and "85%" in db.sim_text(2500) and "nearest simulated size: 2624" in db.sim_text(2500)


def test_dashboard_reads_only_live_and_model_code_never_reads_the_page():
    src = Path("src/dashboard.py").read_text()
    assert "site" not in Path("src/live_predict.py").read_text() and "dashboard" not in Path("src/live_predict.py").read_text()
    assert "data/processed" not in src and "predictions_oos" not in src
