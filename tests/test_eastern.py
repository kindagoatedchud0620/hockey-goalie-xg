"""T-I1 (D89): times a person reads show New York time; stored files and the JSON API stay UTC."""
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import eastern as et  # noqa: E402
import site_api as sa  # noqa: E402

REAL_LIVE = ROOT / "live"
ATOM = {"a": "http://www.w3.org/2005/Atom"}
ET_OFFSET = r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[-+]0[45]:00"


def test_winter_is_utc_minus_five_and_summer_is_utc_minus_four():
    assert et.to_et("2026-12-09T00:00:00Z") == "2026-12-08 07:00 PM ET"
    assert et.to_et("2026-07-01T16:30:00Z") == "2026-07-01 12:30 PM ET"          # daylight saving


def test_feed_form_carries_the_offset_so_it_is_unambiguous():
    assert et.to_et("2026-12-09T00:00:00Z", offset=True) == "2026-12-08T19:00:00-05:00"
    assert et.to_et("2026-07-01T16:30:00Z", offset=True) == "2026-07-01T12:30:00-04:00"


def test_bad_or_missing_values_come_back_as_text_and_never_raise():
    assert et.to_et(None) == ""
    assert et.to_et("not a time") == "not a time"
    assert et.to_et(float("nan")) == "nan"


def test_now_is_in_eastern_time():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} [AP]M ET", et.now_et())
    assert re.fullmatch(ET_OFFSET, et.now_et(offset=True))


def test_empty_feed_is_valid_xml_with_an_eastern_updated_time(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    pd.DataFrame(columns=["game_id", "game_date", "start_utc", "home_id", "away_id", "p_home", "made_at_utc", "model_version"]).to_csv(
        live / "predictions.csv", index=False)
    root = ET.fromstring(sa.feed_xml(live, base="https://example.invalid/"))
    updated = [e.text for e in root.iterfind(".//a:updated", ATOM)]
    assert updated and all(re.fullmatch(ET_OFFSET, u) for u in updated), updated


def test_feed_shows_eastern_times_and_the_json_api_stays_utc(tmp_path):
    live = tmp_path / "live"
    shutil.copytree(REAL_LIVE, live)
    root = ET.fromstring(sa.feed_xml(live, base="https://example.invalid/"))
    updated = [e.text for e in root.iterfind(".//a:updated", ATOM)]
    assert updated and all(re.fullmatch(ET_OFFSET, u) for u in updated), updated
    api = sa.api_payloads(live)
    assert api["predictions.json"][0]["made_at_utc"].endswith("Z")      # JSON API keeps UTC
    assert api["predictions.json"][0]["start_utc"].endswith("Z")
