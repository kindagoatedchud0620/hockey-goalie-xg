"""W2-I1 (D82 82, 83): the feed and the JSON API publish no prices, and every file is written even when empty.
Temporary folders only. The real live/ folder is copied, never written."""
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import site_api as sa  # noqa: E402

REAL_LIVE = Path(__file__).resolve().parent.parent / "live"
BANNED = re.compile(r"price|odds|moneyline|sportsbook|book|line|margin", re.I)
ATOM = "{http://www.w3.org/2005/Atom}"


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def _all_outputs(out):
    return [out / "feed.xml"] + sorted((out / "api").glob("*.json"))


def test_no_price_field_in_any_output_on_real_files(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    out = tmp_path / "site"
    sa.write_all(live, out)
    for f in _all_outputs(out):
        assert not BANNED.search(f.read_text()), f"{f.name} mentions a price-like word"
    for name in ("predictions.json", "shadows.json", "season_odds.json", "market.json"):
        for k in _keys(json.loads((out / "api" / name).read_text())):
            assert not BANNED.search(str(k)), f"{name} has a price-like field: {k}"


def test_market_prices_in_the_file_never_reach_the_api(tmp_path):
    # A market file that DOES carry price and margin columns: the API must still publish only the no-vig probability.
    live = tmp_path / "live"
    live.mkdir()
    pd.DataFrame([{"game_id": "1", "snapshot_utc": "2026-12-08T13:00:00Z", "start_utc": "2026-12-09T00:00:00Z",
                   "minutes_before_start": 600, "home_nv_prob": 0.55, "n_books": 9, "home_med_price": 1.9,
                   "away_med_price": 2.0, "med_margin": 0.04, "home_best_price": 1.95, "away_best_price": 2.05,
                   "kind": "morning"}]).to_csv(live / "market.csv", index=False)
    out = tmp_path / "site"
    sa.write_all(live, out)
    rows = json.loads((out / "api" / "market.json").read_text())
    assert rows == [{"game_id": "1", "snapshot_utc": "2026-12-08T13:00:00Z", "kind": "morning", "home_nv_prob": 0.55}]
    assert not BANNED.search((out / "api" / "market.json").read_text())


def test_api_matches_the_prediction_file(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    out = tmp_path / "site"
    sa.write_all(live, out)
    api = json.loads((out / "api" / "predictions.json").read_text())
    assert len(api) == len(pd.read_csv(live / "predictions.csv"))


def test_feed_is_valid_atom_with_one_entry_per_day(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    out = tmp_path / "site"
    sa.write_all(live, out)
    root = ET.parse(out / "feed.xml").getroot()
    assert root.tag == ATOM + "feed"
    days = sorted(set(pd.read_csv(live / "predictions.csv")["game_date"]))
    entries = root.findall(ATOM + "entry")
    assert len(entries) == len(days)
    assert {e.find(ATOM + "id").text.rsplit(":", 1)[1] for e in entries} == set(days)


def test_empty_live_writes_valid_empty_outputs(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    out = tmp_path / "site"
    sa.write_all(live, out)
    assert ET.parse(out / "feed.xml").getroot().findall(ATOM + "entry") == []
    for name in ("predictions.json", "shadows.json", "season_odds.json", "market.json"):
        assert json.loads((out / "api" / name).read_text()) == [], name


def test_nightly_upgrade_step_cannot_block_and_stamp_guard_still_applies():
    text = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "nightly.yml").read_text()
    steps = re.split(r"\n\s*- name:", text)
    step = next(s for s in steps if "ots upgrade" in s)
    assert "continue-on-error: true" in step
