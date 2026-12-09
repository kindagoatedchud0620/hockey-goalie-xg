"""live/arenas.csv: 32 teams, plausible places, real time zones."""
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def test_arena_table_is_complete_and_sane():
    a = pd.read_csv(ROOT / "live" / "arenas.csv")
    assert list(a.columns) == ["team_id", "arena", "lat", "lon", "tz", "elevation_m", "source"]
    assert len(a) == 32 and a.team_id.is_unique and a.arena.is_unique
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    import market_fetch
    assert set(a.team_id) == set(market_fetch.TEAM_IDS.values())
    assert a.lat.between(25, 54).all() and a.lon.between(-125, -70).all() and a.source.notna().all()
    for z in a.tz:
        ZoneInfo(z)  # raises if the zone name is not real
    hi = a.set_index("team_id").elevation_m
    assert hi[21] > 1400 and hi[68] > 1200 and hi[20] > 1000 and hi[13] < 20  # Denver, Salt Lake City, Calgary, Sunrise
    assert a.set_index("team_id").tz[10] == "America/Toronto" and a.set_index("team_id").tz[26] == "America/Los_Angeles"
