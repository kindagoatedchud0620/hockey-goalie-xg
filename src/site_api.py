"""W2-I1 (D82 82, 83): the Atom feed and the JSON API written next to the page in site/.

  feed.xml          one entry per game day: that day's model picks (home-win probability per game)
  api/predictions.json, api/shadows.json, api/season_odds.json, api/market.json

Reads live/ only. No prices of any kind: the market file is reduced to the no-vig probability (D69, D82). A test
checks the written files. Every file is written even when its input is missing (an empty list), so the page never links to nothing.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from market_fetch import TEAM_IDS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
REPO = "https://github.com/kindagoatedchud0620/hockey-goalie-xg"
MARKET_KEYS = ["game_id", "snapshot_utc", "kind", "home_nv_prob"]          # the only market fields the API may publish
NAMES = {i: n.title() for n, i in TEAM_IDS.items()}


def _read(live: Path, name: str) -> pd.DataFrame | None:
    p = Path(live) / name
    return pd.read_csv(p, dtype={"game_id": str}) if p.exists() else None


def _records(df: pd.DataFrame | None, cols: list[str]) -> list[dict]:
    if df is None or df.empty:
        return []
    out = df[cols].astype(object).where(df[cols].notna(), None)
    return out.to_dict(orient="records")


def api_payloads(live=LIVE) -> dict:
    """File name -> list of records. Only the fields listed here are ever published."""
    pred = _read(live, "predictions.csv")
    sh = _read(live, "shadow_predictions.csv")
    sea = _read(live, "season_sim.csv")
    mkt = _read(live, "market.csv")
    if mkt is not None and not mkt.empty:
        mkt = mkt[MARKET_KEYS]
    return {
        "predictions.json": _records(pred, ["game_id", "game_date", "start_utc", "home_id", "away_id", "p_home",
                                            "made_at_utc", "model_version"]),
        "shadows.json": _records(sh, ["game_id", "model", "p_home", "made_at_utc"]),
        "season_odds.json": _records(sea, ["date", "team", "playoff", "presidents", "division", "lottery_win_pick1"]),
        "market.json": _records(mkt, MARKET_KEYS),
    }


def write_api(live=LIVE, out=ROOT / "site") -> list[Path]:
    d = Path(out) / "api"
    d.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, rows in api_payloads(live).items():
        p = d / name
        p.write_text(json.dumps(rows, indent=1) + "\n")
        paths.append(p)
    return paths


def _team(i) -> str:
    return NAMES.get(int(i), f"team {int(i)}")


def feed_xml(live=LIVE, base=REPO) -> str:
    """Atom feed: one entry per game day with that day's picks. `updated` is when the picks were written."""
    pred = _read(live, "predictions.csv")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if pred is None or pred.empty:
        updated, entries = now, ""
    else:
        pred = pred.sort_values(["game_date", "start_utc", "game_id"])
        updated = str(pred["made_at_utc"].max())
        parts = []
        for day, g in pred.groupby("game_date", sort=True):
            lines = [f"{_team(r.away_id)} at {_team(r.home_id)}: home win {float(r.p_home):.1%}" for r in g.itertuples()]
            made = str(g["made_at_utc"].max())
            parts.append(
                "  <entry>\n"
                f"    <title>Picks for {escape(str(day))} ({len(g)} games)</title>\n"
                f"    <id>urn:hockey-goalie-xg:picks:{escape(str(day))}</id>\n"
                f"    <updated>{escape(made)}</updated>\n"
                f'    <link href="{escape(base)}"/>\n'
                f'    <content type="text">{escape(chr(10).join(lines))}</content>\n'
                "  </entry>\n")
        entries = "".join(reversed(parts))          # newest day first
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<feed xmlns="http://www.w3.org/2005/Atom">\n'
            "  <title>Hockey game model: daily picks (PROGRESS ONLY)</title>\n"
            f"  <id>urn:hockey-goalie-xg:feed</id>\n"
            f"  <updated>{escape(updated)}</updated>\n"
            f'  <link href="{escape(base)}"/>\n'
            f"{entries}"
            "</feed>\n")


def write_feed(live=LIVE, out=ROOT / "site") -> Path:
    Path(out).mkdir(parents=True, exist_ok=True)
    p = Path(out) / "feed.xml"
    p.write_text(feed_xml(live))
    return p


def write_all(live=LIVE, out=ROOT / "site"):
    return write_feed(live, out), write_api(live, out)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    a = ap.parse_args()
    f, paths = write_all(LIVE, a.out)
    print("wrote", f, *paths)
