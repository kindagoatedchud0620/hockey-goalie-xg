"""Market recording on a saved fake Odds API response. No network, no key."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import market_fetch as mf  # noqa: E402

NOW = datetime(2026, 12, 8, 20, 0, tzinfo=timezone.utc)


def book(key, home, away, h, a):
    return {"key": key, "title": key.title(), "last_update": "2026-12-08T19:55:00Z",
            "markets": [{"key": "h2h", "outcomes": [{"name": home, "price": h}, {"name": away, "price": a}]}]}


def event(home, away, start, books):
    return {"id": "abc", "sport_key": "icehockey_nhl", "commence_time": start, "home_team": home, "away_team": away, "bookmakers": books}


EVENTS = [
    event("Toronto Maple Leafs", "Montréal Canadiens", "2026-12-08T23:30:00Z",
          [book("fanduel", "Toronto Maple Leafs", "Montréal Canadiens", 1.80, 2.10),
           book("draftkings", "Toronto Maple Leafs", "Montréal Canadiens", 1.83, 2.05),
           book("betmgm", "Toronto Maple Leafs", "Montréal Canadiens", 1.77, 2.15),
           {"key": "half", "title": "Half", "markets": [{"key": "h2h", "outcomes": [{"name": "Toronto Maple Leafs", "price": 1.9}]}]}]),
    event("St. Louis Blues", "Utah Mammoth", "2026-12-09T00:00:00Z", [book("fanduel", "St. Louis Blues", "Utah Mammoth", 2.0, 1.9)]),
    event("Seattle Krakens", "Vegas Golden Knights", "2026-12-09T02:00:00Z", [book("fanduel", "Seattle Krakens", "Vegas Golden Knights", 2.0, 1.9)]),
    event("Boston Bruins", "Buffalo Sabres", "2026-12-08T19:00:00Z", [book("fanduel", "Boston Bruins", "Buffalo Sabres", 1.5, 2.6)]),  # started
]
SCHEDULE = pd.DataFrame({"game_id": ["2026020486", "2026020487"], "game_date": "2026-12-08",
                         "start_utc": ["2026-12-08T23:30:00Z", "2026-12-09T00:00:00Z"], "home_id": [10, 19], "away_id": [8, 68]})


def test_no_vig_home_probability_is_the_median_over_books_that_have_both_prices():
    p, n = mf.no_vig_home(EVENTS[0])
    each = [(1 / h) / (1 / h + 1 / a) for h, a in ((1.80, 2.10), (1.83, 2.05), (1.77, 2.15))]
    assert n == 3 and abs(p - sorted(each)[1]) < 1e-12 and abs(each[0] - 0.53846) < 1e-4  # the one-sided book is ignored
    assert mf.no_vig_home(event("A", "B", "x", [])) is None


def test_matching_by_teams_and_time_lists_unknown_and_started_events_instead_of_guessing():
    matched, unmatched = mf.match_events(EVENTS, SCHEDULE, NOW)
    assert [m["game_id"] for m in matched] == ["2026020486", "2026020487"]  # accent and "St." spellings handled
    assert len(unmatched) == 1 and "@ Seattle Krakens" in unmatched[0] and "unknown team name" in unmatched[0]  # started game: silently dropped


def test_rows_have_minutes_before_start_and_the_csv_is_append_only_and_has_no_raw_data(tmp_path):
    matched, _ = mf.match_events(EVENTS, SCHEDULE, NOW)
    rows = mf.snapshot_rows(matched, NOW, "morning")
    assert rows.loc[0, "minutes_before_start"] == 210.0 and rows.loc[0, "snapshot_utc"] == "2026-12-08T20:00:00Z"
    path = tmp_path / "market.csv"
    assert mf.append_market(path, rows) == 2
    first = path.read_bytes()
    assert mf.append_market(path, rows) == 0 and path.read_bytes() == first  # same snapshot again: nothing changes
    later = mf.snapshot_rows(matched, datetime(2026, 12, 8, 21, 0, tzinfo=timezone.utc), "pre")
    assert mf.append_market(path, later) == 2 and path.read_bytes().startswith(first)  # old rows untouched
    text = path.read_text().lower()
    assert list(pd.read_csv(path).columns) == mf.MARKET_COLS
    assert not any(w in text for w in ("fanduel", "draftkings", "betmgm", "1.8", "price"))  # no book names, no raw prices


def test_a_failed_call_never_prints_the_key(monkeypatch, tmp_path, capsys):
    def boom(*a, **k):
        raise requests.ConnectionError("HTTPSConnectionPool: https://api.the-odds-api.com/v4/x?apiKey=SECRETKEY123 reset")
    monkeypatch.setattr(mf.requests, "get", boom)
    monkeypatch.setenv("ODDS_API_KEY", "SECRETKEY123")
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "pre", "--raw-dir", str(tmp_path)])
    assert mf.main() == 1
    out = capsys.readouterr()
    assert "SECRETKEY123" not in out.out + out.err and "ConnectionError" in out.out


def test_no_key_exits_with_code_2(monkeypatch, tmp_path):
    monkeypatch.delenv("ODDS_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "pre", "--raw-dir", str(tmp_path)])
    assert mf.main() == 2


def test_team_table_covers_exactly_the_32_teams_playing_this_season():
    r = pd.read_csv(Path(__file__).resolve().parent.parent / "live" / "results.csv")
    r = r[r.season == r.season.max()]
    assert set(mf.TEAM_IDS.values()) == set(r.home_id) | set(r.away_id) and len(set(mf.TEAM_IDS.values())) == 32


def test_a_good_call_saves_raw_json_outside_live_prints_usage_and_appends_derived_rows(monkeypatch, tmp_path, capsys):
    live, raw = tmp_path / "live", tmp_path / "raw"
    live.mkdir()
    SCHEDULE.to_csv(live / "schedule.csv", index=False)
    monkeypatch.setenv("ODDS_API_KEY", "k")
    monkeypatch.setattr(mf, "utcnow", lambda: NOW)
    monkeypatch.setattr(mf, "fetch", lambda key: (EVENTS, {"x-requests-used": "7", "x-requests-remaining": "493", "x-requests-last": "1"}))
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "morning", "--raw-dir", str(raw), "--live-dir", str(live)])
    assert mf.main() == 0
    out = capsys.readouterr().out
    assert "used 7, remaining 493, cost of this call 1" in out and "UNMATCHED: Vegas Golden Knights @ Seattle Krakens" in out
    assert len(list(raw.glob("odds_*.json"))) == 1 and sorted(p.name for p in live.iterdir()) == ["market.csv", "schedule.csv"]
