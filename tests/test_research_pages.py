"""W3-I2 (D94): Wave 3 pages. Information only; the pages read reports/ and live/ and never write a live file."""
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import research_pages as rp  # noqa: E402

REAL_LIVE = ROOT / "live"


def _text(p):
    return p.read_text()


def test_feature_block_lists_all_eight_and_says_none_kept():
    h = rp.feature_block()
    assert h.count("not kept") == 8 and "None kept." in h
    for name in ("rest", "load", "travel", "special teams", "score-adjusted", "arena home", "opponent-adjusted", "goalie form"):
        assert name in h, name


def test_totals_without_a_file_or_rows_is_an_empty_state(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    assert "No data yet" in rp.totals_block(live)
    pd.DataFrame(columns=sorted(rp.TOTALS_OK)).to_csv(live / "market_totals.csv", index=False)
    assert "has no rows yet" in rp.totals_block(live)


def test_totals_shows_the_line_and_no_vig_and_never_a_price(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    pd.DataFrame([dict(game_id="2026020001", snapshot_utc="2026-12-09T14:00:00Z", start_utc="2026-12-09T23:00:00Z", line=5.5,
                       over_nv_prob=0.5312, n_books=9, over_med_price=1.91, under_med_price=1.95)]).to_csv(live / "market_totals.csv", index=False)
    out = rp.totals_block(live, teams_by_game={"2026020001": "Test Team at Other Team"})
    assert "5.5" in out and "53.1%" in out and "Test Team at Other Team" in out
    assert "1.91" not in out and "1.95" not in out and "price" not in out.lower()


def test_totals_with_the_wrong_columns_shows_nothing_from_the_file(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    pd.DataFrame([dict(game_id="1", line=5.5, over_med_price=1.9)]).to_csv(live / "market_totals.csv", index=False)
    out = rp.totals_block(live)
    assert "agreed columns" in out and "1.9" not in out


def test_post_game_chart_needs_the_goal_file(tmp_path):
    assert "not there yet" in rp.post_game_html("2026020001", None, None, 10)


def _finished_game(home_win: bool):
    res = pd.DataFrame([dict(game_id="2026020001", home_win=home_win, end_type="REG")])
    goals = pd.DataFrame([
        dict(game_id="2026020001", period=1, seconds_elapsed=300, team_id=10 if home_win else 22, home_score=1 if home_win else 0,
             away_score=0 if home_win else 1, empty_net=0, strength="5v5"),
        dict(game_id="2026020001", period=2, seconds_elapsed=1500, team_id=10 if home_win else 22, home_score=2 if home_win else 0,
             away_score=0 if home_win else 2, empty_net=0, strength="5v5"),
    ])
    return goals, res


def test_post_game_chart_for_a_made_up_finished_game_shows_the_swing_and_ends_on_the_result():
    goals, res = _finished_game(home_win=True)
    out = rp.post_game_html("2026020001", goals, res, home_id=10)
    assert "plotly-graph-div" in out and "Biggest swing" in out and "home goal" in out
    assert "shootout" not in out


def test_post_game_chart_says_why_a_game_has_no_chart():
    goals, res = _finished_game(home_win=True)
    res["home_win"] = res["home_win"].astype(object)
    res.loc[0, "end_type"] = "SO"
    assert "shootout" in rp.post_game_html("2026020001", goals, res, home_id=10)
    res.loc[0, "home_win"] = None
    assert "no result yet" in rp.post_game_html("2026020001", goals, res, home_id=10)


def test_research_page_builds_on_the_real_reports_and_names_no_price(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    title, body = rp.research_page(live)
    assert "Research" in title and "None kept." in body and "Goalie pull" in body
    assert "Tried." in body
    for word in ("odds", "price"):
        assert word not in body.lower(), word


def test_research_page_writes_one_file_and_copies_only_report_pictures(tmp_path):
    out = tmp_path / "site"
    out.mkdir()
    rp.write_research(tmp_path / "live", out, css="", footer="")
    assert (out / "research.html").exists()
    for png in rp.PNGS:
        if (rp.REPORTS / png).exists():
            assert (out / "research" / png).exists()


def test_the_research_module_writes_no_csv_or_live_file():
    text = (ROOT / "src" / "research_pages.py").read_text()
    assert "to_csv(" not in text and ".unlink(" not in text
