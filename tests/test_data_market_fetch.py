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
    nv = mf.no_vig_home(EVENTS[0])
    p, n = nv["p"], nv["n"]
    assert nv["hmed"] == 1.80 and nv["amed"] == 2.10  # median of (1.80, 1.83, 1.77) and (2.10, 2.05, 2.15)
    assert nv["hbest"] == 1.83 and nv["abest"] == 2.15  # the highest price on each side
    margins = sorted(1 / h + 1 / a - 1 for h, a in ((1.80, 2.10), (1.83, 2.05), (1.77, 2.15)))
    assert abs(nv["margin"] - margins[1]) < 1e-12 and 0.03 < nv["margin"] < 0.05  # median overround, about 3.2%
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
    assert not any(w in text for w in ("fanduel", "draftkings", "betmgm"))  # no book names
    assert rows.loc[0, "home_med_price"] == 1.8 and rows.loc[0, "away_med_price"] == 2.1  # only the median price per side, not per book


def test_a_failed_call_never_prints_the_key(monkeypatch, tmp_path, capsys):
    def boom(*a, **k):
        raise requests.ConnectionError("HTTPSConnectionPool: https://api.the-odds-api.com/v4/x?apiKey=SECRETKEY123 reset")
    monkeypatch.setattr(mf.requests, "get", boom)
    monkeypatch.setenv("ODDS_API_KEY", "SECRETKEY123")
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "pre", "--raw-dir", str(tmp_path), "--live-dir", str(tmp_path)])
    assert mf.main() == 1
    out = capsys.readouterr()
    assert "SECRETKEY123" not in out.out + out.err and "ConnectionError" in out.out


def test_no_key_exits_with_code_2(monkeypatch, tmp_path):
    monkeypatch.delenv("ODDS_API_KEY", raising=False)
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "pre", "--raw-dir", str(tmp_path), "--live-dir", str(tmp_path)])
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
    monkeypatch.setattr(mf, "fetch", lambda key, markets="h2h": (EVENTS, {"x-requests-used": "7", "x-requests-remaining": "493", "x-requests-last": "1"}))
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", "morning", "--raw-dir", str(raw), "--live-dir", str(live)])
    assert mf.main() == 0
    out = capsys.readouterr().out
    assert "used 7, remaining 493, cost of this call 1" in out and "UNMATCHED: Vegas Golden Knights @ Seattle Krakens" in out
    assert len(list(raw.glob("odds_*.json"))) == 1 and sorted(p.name for p in live.iterdir()) == ["market.csv", "schedule.csv"]


def run_main(monkeypatch, live, kind, now, remaining, calls):
    """Run main() with a fake API that reports `remaining` credits and counts its calls."""
    monkeypatch.setenv("ODDS_API_KEY", "k")
    monkeypatch.setattr(mf, "utcnow", lambda: now)

    def fake(key, markets="h2h"):
        calls.append(markets)
        return EVENTS, {"x-requests-used": "1", "x-requests-remaining": remaining, "x-requests-last": "1"}
    monkeypatch.setattr(mf, "fetch", fake)
    monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", kind, "--live-dir", str(live)])
    return mf.main()


def test_credit_floor_pre_runs_skip_while_low_until_the_month_changes_morning_still_calls(monkeypatch, tmp_path, capsys):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    calls = []
    assert run_main(monkeypatch, tmp_path, "pre", NOW, "59", calls) == 0 and len(calls) == 1  # this call dips under 60
    q = (tmp_path / "odds_quota.txt").read_text()
    assert "remaining=59" in q and "month=2026-12" in q
    assert run_main(monkeypatch, tmp_path, "pre", NOW, "58", calls) == 0 and len(calls) == 1  # skipped: no call made
    assert "Credit floor" in capsys.readouterr().out
    assert run_main(monkeypatch, tmp_path, "morning", NOW, "58", calls) == 0 and len(calls) == 2  # morning is never skipped
    new_month = datetime(2027, 1, 1, 0, 45, tzinfo=timezone.utc)
    assert run_main(monkeypatch, tmp_path, "pre", new_month, "490", calls) == 0 and len(calls) == 3  # month changed: calls again
    assert not (tmp_path / "odds_quota.txt").exists()  # quota is back, the file is removed


def test_unknown_remaining_means_call_and_write_no_quota_file(monkeypatch, tmp_path):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    calls = []
    assert run_main(monkeypatch, tmp_path, "pre", NOW, None, calls) == 0
    assert run_main(monkeypatch, tmp_path, "pre", NOW, None, calls) == 0 and len(calls) == 2
    assert not (tmp_path / "odds_quota.txt").exists()


def test_no_raw_file_is_written_unless_asked(monkeypatch, tmp_path):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    run_main(monkeypatch, tmp_path, "morning", NOW, "400", [])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["market.csv", "schedule.csv"]


def test_best_prices_and_margin_reach_the_csv_and_no_book_is_named(tmp_path):
    matched, _ = mf.match_events(EVENTS, SCHEDULE, NOW)
    rows = mf.snapshot_rows(matched, NOW, "morning")
    assert list(rows.columns) == mf.MARKET_COLS
    r = rows.iloc[0]
    assert r.home_best_price == 1.83 and r.away_best_price == 2.15 and abs(r.med_margin - 0.03175) < 1e-5
    mf.append_market(tmp_path / "market.csv", rows)
    assert not any(w in (tmp_path / "market.csv").read_text().lower() for w in ("fanduel", "draftkings", "betmgm"))


def test_an_old_9_column_file_is_upgraded_in_place_old_rows_keep_their_text_new_columns_blank(tmp_path):
    path = tmp_path / "market.csv"
    old = ("game_id,snapshot_utc,start_utc,minutes_before_start,home_nv_prob,n_books,home_med_price,away_med_price,kind\n"
           "2026020490,2026-12-08T18:13:30Z,2026-12-09T00:00:00Z,346.5,0.75712,9,1.28,3.95,pre\n")
    path.write_text(old)
    assert mf.migrate_market(path) is True and mf.migrate_market(path) is False  # second time: nothing to do
    lines = path.read_text().splitlines()
    assert lines[0].split(",") == mf.MARKET_COLS
    assert lines[1] == "2026020490,2026-12-08T18:13:30Z,2026-12-09T00:00:00Z,346.5,0.75712,9,1.28,3.95,,,,pre"
    matched, _ = mf.match_events(EVENTS, SCHEDULE, NOW)
    mf.append_market(path, mf.snapshot_rows(matched, NOW, "pre"))  # and it still takes new rows
    assert len(pd.read_csv(path)) == 3


# ---- W3-A2: morning totals ----
def with_totals(ev, lines):
    """lines: {book: (point, over price, under price)}; adds a totals market to a copy of the event."""
    ev = {**ev, "bookmakers": [dict(b, markets=list(b["markets"])) for b in ev["bookmakers"]]}
    for b in ev["bookmakers"]:
        if b["key"] in lines:
            pt, o, u = lines[b["key"]]
            b["markets"].append({"key": "totals", "outcomes": [{"name": "Over", "price": o, "point": pt}, {"name": "Under", "price": u, "point": pt}]})
    return ev


TOT = with_totals(EVENTS[0], {"fanduel": (6.0, 1.91, 1.91), "draftkings": (6.0, 1.87, 1.95), "betmgm": (6.5, 2.20, 1.68)})


def test_totals_take_the_line_most_books_share_and_only_books_at_that_line():
    t = mf.totals_summary(TOT)
    assert t["line"] == 6.0 and t["n"] == 2 and abs(t["omed"] - 1.89) < 1e-9 and abs(t["umed"] - 1.93) < 1e-9
    assert abs(t["p"] - statistics_median([(1 / 1.91) / (1 / 1.91 + 1 / 1.91), (1 / 1.87) / (1 / 1.87 + 1 / 1.95)])) < 1e-12


def statistics_median(xs):
    import statistics
    return statistics.median(xs)


def test_a_tie_between_lines_goes_to_the_lower_line_and_junk_prices_are_ignored():
    ev = with_totals(EVENTS[0], {"fanduel": (6.0, 1.9, 1.9), "draftkings": (6.5, 2.1, 1.75), "betmgm": (6.5, 0.5, 1.75)})  # 0.5 is junk
    t = mf.totals_summary(ev)
    assert t["line"] == 6.0 and t["n"] == 1
    assert mf.totals_summary(EVENTS[0]) is None  # a moneyline-only event has no totals


def test_totals_rows_have_derived_numbers_only_and_match_the_schedule_like_the_moneyline():
    rows = mf.totals_rows([TOT, EVENTS[1], EVENTS[3]], SCHEDULE, NOW)  # EVENTS[1]: no totals; EVENTS[3]: already started
    assert list(rows.columns) == mf.TOTALS_COLS and len(rows) == 1
    r = rows.iloc[0]
    assert r.game_id == "2026020486" and r.line == 6.0 and r.n_books == 2 and r.snapshot_utc == "2026-12-08T20:00:00Z"
    text = rows.to_csv()
    assert "fanduel" not in text.lower() and "draftkings" not in text.lower()


def test_morning_asks_for_totals_pre_does_not_and_the_file_is_append_only(monkeypatch, tmp_path, capsys):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    asked = []
    monkeypatch.setenv("ODDS_API_KEY", "k")
    monkeypatch.setattr(mf, "utcnow", lambda: NOW)

    def fake(key, markets="h2h"):
        asked.append(markets)
        return [TOT], {"x-requests-used": "9", "x-requests-remaining": "480", "x-requests-last": "2"}
    monkeypatch.setattr(mf, "fetch", fake)

    def go(kind):
        monkeypatch.setattr(sys, "argv", ["market_fetch", "--kind", kind, "--live-dir", str(tmp_path)])
        return mf.main()
    assert go("morning") == 0 and go("pre") == 0 and asked == ["h2h,totals", "h2h"]
    first = (tmp_path / "market_totals.csv").read_bytes()
    assert len(pd.read_csv(tmp_path / "market_totals.csv")) == 1  # the pre call wrote none
    assert "cost of this call 2" in capsys.readouterr().out
    assert go("morning") == 0 and (tmp_path / "market_totals.csv").read_bytes() == first  # same snapshot time: not duplicated


def test_a_low_credit_month_drops_totals_from_the_morning_call(monkeypatch, tmp_path):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    (tmp_path / "odds_quota.txt").write_text("remaining=40\nmonth=2026-12\n")
    calls = []
    assert run_main(monkeypatch, tmp_path, "morning", NOW, "39", calls) == 0
    assert calls == ["h2h"] and not (tmp_path / "market_totals.csv").exists()


def test_a_broken_totals_step_never_stops_the_moneyline_run(monkeypatch, tmp_path, capsys):
    SCHEDULE.to_csv(tmp_path / "schedule.csv", index=False)
    monkeypatch.setattr(mf, "append_totals", lambda *a: 1 / 0)
    assert run_main(monkeypatch, tmp_path, "morning", NOW, "400", []) == 0
    assert "WARNING: totals not recorded: ZeroDivisionError" in capsys.readouterr().out
    assert (tmp_path / "market.csv").exists()
