"""D89: times a person reads (pages and the Atom feed) show New York time (ET). Stored files and the JSON API stay UTC.

shortcut: reads only the 'YYYY-MM-DDTHH:MM:SSZ' text the live files use; anything else is shown as it was.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")  # daylight saving is handled by the time-zone data


def to_et(utc_text, offset: bool = False) -> str:
    """'2026-12-09T00:00:00Z' -> '2026-12-08 07:00 PM ET'. offset=True gives '2026-12-08T19:00:00-05:00' (for the feed).
    Missing or unreadable values come back as text, so a page never breaks on one bad time."""
    try:
        dt = datetime.strptime(str(utc_text), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(ET)
    except (ValueError, TypeError):
        return "" if utc_text is None else str(utc_text)
    return dt.isoformat(timespec="seconds") if offset else dt.strftime("%Y-%m-%d %I:%M %p ET")


def now_et(offset: bool = False) -> str:
    """Now, in the same two forms as to_et."""
    dt = datetime.now(timezone.utc).astimezone(ET)
    return dt.isoformat(timespec="seconds") if offset else dt.strftime("%Y-%m-%d %I:%M %p ET")
