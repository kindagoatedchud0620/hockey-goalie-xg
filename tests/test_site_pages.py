"""W2-I2 (D82 L76-79, K67-68): team, game and Leafs pages, Plotly charts, monthly banner. Temporary folders only; the real
live/ folder is copied, never written."""
import re
import shutil
import sys
import time
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import dashboard  # noqa: E402
import site_pages as sp  # noqa: E402
from market_fetch import TEAM_IDS  # noqa: E402
from test_dashboard_build import fake_live  # noqa: E402

REAL_LIVE = Path(__file__).resolve().parent.parent / "live"
PASS_FAIL = re.compile(r"\b(PASS|FAIL|WOULD WIN)\b")
PRICE = re.compile(r"price", re.I)


def _pages(out):
    return [out / "index.html", out / "leafs.html", *sorted((out / "teams").glob("*.html")), *sorted((out / "games").glob("*.html"))]


def _text(p):
    return p.read_text()


def test_pages_for_real_data(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    assert len(list((out / "teams").glob("*.html"))) == 32
    pred = pd.read_csv(live / "predictions.csv")
    assert len(list((out / "games").glob("*.html"))) == len(pred)
    assert (out / "leafs.html").exists() and (out / "plotly.min.js").exists()
    for p in _pages(out):
        assert "could not be built" not in _text(p), f"{p.name} has a failed section"


def test_plotly_js_is_the_local_copy_and_no_cdn(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    assert (out / "plotly.min.js").read_text() == get_plotlyjs()
    for p in _pages(out):
        assert "cdn.plot.ly" not in _text(p) and "cdn.jsdelivr" not in _text(p), p.name


def test_no_pass_or_fail_word_and_no_price_on_team_game_or_leafs_pages(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    for p in _pages(out):
        t = _text(p)
        assert not PASS_FAIL.search(t), f"{p.name} shows a verdict word"
        if p.name != "index.html":          # the index has the paper-trading section, which is fake money and says so
            assert not PRICE.search(t), f"{p.name} mentions a price"


def test_empty_live_gives_honest_empty_states(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    out = tmp_path / "site"
    dashboard.build(live=live, out=out)
    assert len(list((out / "teams").glob("*.html"))) == 32
    assert list((out / "games").glob("*.html")) == []
    leafs = _text(out / "leafs.html")
    assert "Not enough games yet" in leafs or "not enough games yet" in leafs
    assert "Goalie form" in leafs and "W2-A2" in leafs


def test_monthly_chart_and_full_season_build_under_a_minute(tmp_path):
    # 84 game days x 16 games = 1,344 games, the 2026-27 season length (A's W1-A1 check).
    (tmp_path / "live").mkdir()
    live = fake_live(tmp_path / "live", n_days=84, per_day=16)
    out = tmp_path / "site"
    t0 = time.time()
    dashboard.build(live=live, out=out)
    took = time.time() - t0
    assert took < 60, f"build took {took:.1f} s"
    assert len(list((out / "games").glob("*.html"))) == 84 * 16
    idx = _text(out / "index.html")
    assert "plotly-graph-div" in idx, "monthly calibration chart missing"
    assert "Calibration by month" in idx and "Drift watch" in idx


def test_full_season_real_why_pick_on_every_game(tmp_path):
    # Real history (game_xg.csv), real teams and dates; game ids repeated to make 1,344 games. Every game page needs its split.
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    pred = pd.read_csv(live / "predictions.csv", dtype={"game_id": str})
    rows = []
    for k in range(135):
        part = pred.copy()
        part["game_id"] = [f"2026{9000 + k:04d}{i:02d}" for i in range(len(pred))]   # outside the real 2026-27 ids
        rows.append(part)
    pd.concat(rows).head(1344).to_csv(live / "predictions.csv", index=False)
    out = tmp_path / "site"
    t0 = time.time()
    sp.write_all(live, out, css="", footer="")
    took = time.time() - t0
    assert took < 60, f"full-season pages took {took:.1f} s"
    bad = [p.name for p in (out / "games").glob("*.html") if "Not available for this game" in _text(p)]
    assert not bad, f"game pages without a why-pick split: {bad[:5]}"


def test_team_map_covers_all_32_teams_once():
    ids = sorted(set(int(v) for v in TEAM_IDS.values()))
    assert sorted(sp.ABBR) == ids
    assert len(set(sp.ABBR.values())) == 32


def test_abbreviation_map_matches_the_season_simulator_when_it_exists():
    path = Path(__file__).resolve().parent.parent / "live" / "season_sim.csv"
    if not path.exists():
        import pytest
        pytest.skip("live/season_sim.csv not there yet")
    assert set(pd.read_csv(path)["team"]) == set(sp.ABBR.values())


def test_model_code_never_reads_the_site_or_the_pages():
    # D82: the pages and the feed are read-only views. Model code never imports them, so no page can change a prediction.
    src = Path(__file__).resolve().parent.parent / "src"
    model = ["live_predict.py", "live_update.py", "live_shot_model.py", "shadow_predict.py", "why_pick.py"]
    for name in model:
        text = (src / name).read_text()
        for banned in ("site_pages", "site_api", "dashboard", "plotly"):
            assert banned not in text, f"{name} mentions {banned}"
