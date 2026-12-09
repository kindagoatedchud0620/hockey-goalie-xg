"""V6-A2 market recording (D68). One call to The Odds API (NHL, regions us, market h2h, decimal odds); matches each
upcoming event to our game_id; appends DERIVED rows to live/market.csv:
  game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob, n_books, home_med_price, away_med_price,
  med_margin, home_best_price, away_best_price, kind
home_nv_prob = median over bookmakers of the no-vig home probability (1/home) / (1/home + 1/away).
home_med_price, away_med_price = median decimal price per side over the same books (D70, derived numbers).
med_margin = median bookmaker overround (1/home + 1/away - 1); home_best_price, away_best_price = the highest price on
each side over the same books (W1, D79; the book that offered it is not recorded).
A file in the earlier 9-column layout is upgraded in place on the next run (the 3 new columns blank for old rows).
No per-book prices and no bookmaker names go in the public file. Raw responses are kept NOWHERE (D69): --raw-dir is an
optional local debugging switch and the workflows never use it. The market is a benchmark only: no model code may read
live/market.csv (D68).

Credit floor (D70): when a call reports fewer than QUOTA_FLOOR credits remaining, live/odds_quota.txt is written and
`pre` runs make no call (a gap, not an error) until the UTC month changes. `morning` runs always call.

The key comes from the environment variable ODDS_API_KEY only. The API takes it as a URL parameter, so errors are
reported by class and status code only, never with the URL.

Usage: ODDS_API_KEY=... python src/market_fetch.py --kind morning|pre [--raw-dir odds_raw]
Exit code 0 = recorded, 1 = the odds call failed, 2 = no key. A failure must not block predictions (workflow's job).
"""
import argparse
import json
import os
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
URL = "https://api.the-odds-api.com/v4/sports/icehockey_nhl/odds"
LEGACY_COLS = ["game_id", "snapshot_utc", "start_utc", "minutes_before_start", "home_nv_prob", "n_books",
               "home_med_price", "away_med_price", "kind"]  # the layout before W1-A2
NEW_COLS = ["med_margin", "home_best_price", "away_best_price"]
MARKET_COLS = LEGACY_COLS[:-1] + NEW_COLS + ["kind"]
TOTALS_FILE = "market_totals.csv"  # W3-A2 (D90): morning call only; derived numbers only, no book names, no raw odds
TOTALS_COLS = ["game_id", "snapshot_utc", "start_utc", "line", "over_nv_prob", "n_books", "over_med_price", "under_med_price"]
QUOTA_FLOOR = 60
QUOTA_FILE = "odds_quota.txt"
MAX_START_GAP_HOURS = 12  # an event matches a scheduled game only if the start times are this close
TEAM_IDS = {  # NHL team id by name as the Odds API spells it (normalised by norm()); the small team-name table of D68
    "anaheim ducks": 24, "boston bruins": 6, "buffalo sabres": 7, "calgary flames": 20, "carolina hurricanes": 12,
    "chicago blackhawks": 16, "colorado avalanche": 21, "columbus blue jackets": 29, "dallas stars": 25,
    "detroit red wings": 17, "edmonton oilers": 22, "florida panthers": 13, "los angeles kings": 26,
    "minnesota wild": 30, "montreal canadiens": 8, "nashville predators": 18, "new jersey devils": 1,
    "new york islanders": 2, "new york rangers": 3, "ottawa senators": 9, "philadelphia flyers": 4,
    "pittsburgh penguins": 5, "san jose sharks": 28, "seattle kraken": 55, "st louis blues": 19,
    "tampa bay lightning": 14, "toronto maple leafs": 10, "utah mammoth": 68, "utah hockey club": 68,
    "vancouver canucks": 23, "vegas golden knights": 54, "washington capitals": 15, "winnipeg jets": 52}


def norm(name: str) -> str:
    """Lower case, no accents, no dots: 'Montréal Canadiens' -> 'montreal canadiens', 'St. Louis' -> 'st louis'."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace(".", "")
    return " ".join(s.split())


def no_vig_home(event: dict) -> dict | None:
    """Over the books that have both prices (decimal, above 1): median home no-vig probability, books counted, median and best
    price per side, median overround. None if no book qualifies."""
    probs, hp, ap = [], [], []
    for b in event.get("bookmakers", []):
        for m in b.get("markets", []):
            if m.get("key") != "h2h":
                continue
            price = {o["name"]: o["price"] for o in m.get("outcomes", [])}
            h, a = price.get(event["home_team"]), price.get(event["away_team"])
            if h and a and h > 1 and a > 1:  # decimal odds are above 1; anything else is junk
                probs.append((1 / h) / (1 / h + 1 / a))
                hp.append(h)
                ap.append(a)
    if not probs:
        return None
    margin = statistics.median(1 / h + 1 / a - 1 for h, a in zip(hp, ap))
    return {"p": statistics.median(probs), "n": len(probs), "hmed": statistics.median(hp), "amed": statistics.median(ap),
            "margin": margin, "hbest": max(hp), "abest": max(ap)}


def parse_utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def scheduled_games(ev: dict, schedule: pd.DataFrame) -> pd.DataFrame:
    """The scheduled games with this event's home and away team and a start time within MAX_START_GAP_HOURS (0, 1 or more rows)."""
    h, a = TEAM_IDS.get(norm(ev["home_team"])), TEAM_IDS.get(norm(ev["away_team"]))
    sch = schedule[(schedule["home_id"] == h) & (schedule["away_id"] == a)] if h and a else schedule.iloc[0:0]
    return sch[[abs((parse_utc(s) - parse_utc(ev["commence_time"])).total_seconds()) <= MAX_START_GAP_HOURS * 3600 for s in sch["start_utc"]]]


def totals_summary(event: dict) -> dict | None:
    """The totals market over the books: the line most books share (a tie goes to the lower line), then over the books at that
    line with both prices (decimal, above 1): median no-vig over probability, books counted, median over and under price.
    A book that lists several lines for the market is counted at the line where its two prices are closest. None if no book qualifies."""
    by_line = {}
    for b in event.get("bookmakers", []):
        for m in b.get("markets", []):
            if m.get("key") != "totals":
                continue
            pair = {}
            for o in m.get("outcomes", []):
                if o.get("name") in ("Over", "Under") and o.get("point") is not None and o.get("price", 0) > 1:
                    pair.setdefault(o["point"], {})[o["name"]] = o["price"]
            full = [(abs(v["Over"] - v["Under"]), pt, v["Over"], v["Under"]) for pt, v in pair.items() if len(v) == 2]
            if full:
                _, pt, over, under = min(full)
                by_line.setdefault(pt, []).append((over, under))
    if not by_line:
        return None
    line = min(by_line, key=lambda pt: (-len(by_line[pt]), pt))
    books = by_line[line]
    return {"line": float(line), "p": statistics.median((1 / o) / (1 / o + 1 / u) for o, u in books), "n": len(books),
            "omed": statistics.median(o for o, _ in books), "umed": statistics.median(u for _, u in books)}


def totals_rows(events: list[dict], schedule: pd.DataFrame, now: datetime) -> pd.DataFrame:
    """One row per not-yet-started event that matches exactly one scheduled game and has a usable totals market."""
    snap = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for ev in events:
        if parse_utc(ev["commence_time"]) <= now:
            continue
        sch, t = scheduled_games(ev, schedule), totals_summary(ev)
        if len(sch) == 1 and t:
            rows.append({"game_id": str(sch.iloc[0]["game_id"]), "snapshot_utc": snap, "start_utc": sch.iloc[0]["start_utc"], "line": t["line"],
                         "over_nv_prob": round(t["p"], 5), "n_books": t["n"], "over_med_price": round(t["omed"], 4), "under_med_price": round(t["umed"], 4)})
    return pd.DataFrame(rows, columns=TOTALS_COLS)


def append_totals(path: Path, new: pd.DataFrame) -> int:
    """Append only; a (game_id, snapshot_utc) pair already in the file is skipped; the header is checked first."""
    if new.empty:
        return 0
    if path.exists():
        old = pd.read_csv(path, dtype={"game_id": str})
        assert list(old.columns) == TOTALS_COLS, "market_totals.csv: unexpected columns"
        have = set(zip(old["game_id"], old["snapshot_utc"]))
        new = new[[(g, s) not in have for g, s in zip(new["game_id"], new["snapshot_utc"])]]
    new.to_csv(path, mode="a", header=not path.exists(), index=False, lineterminator="\n")
    return len(new)


def match_events(events: list[dict], schedule: pd.DataFrame, now: datetime) -> tuple[list[dict], list[str]]:
    """Pair each not-yet-started event with a scheduled game (same home and away team, start times close).
    Returns (matched rows without kind, unmatched descriptions). Nothing is guessed."""
    matched, unmatched = [], []
    for ev in events:
        label = f"{ev['away_team']} @ {ev['home_team']} {ev['commence_time']}"
        if parse_utc(ev["commence_time"]) <= now:
            continue  # started: in-play prices are not a pre-game price
        h, a = TEAM_IDS.get(norm(ev["home_team"])), TEAM_IDS.get(norm(ev["away_team"]))
        sch = scheduled_games(ev, schedule)
        nv = no_vig_home(ev)
        if len(sch) != 1 or nv is None:
            unmatched.append(label + (" (unknown team name)" if not (h and a) else " (no schedule match)" if len(sch) != 1 else " (no usable prices)"))
            continue
        start = sch.iloc[0]["start_utc"]
        matched.append({"game_id": str(sch.iloc[0]["game_id"]), "start_utc": start, "home_nv_prob": round(nv["p"], 5), "n_books": nv["n"],
                        "home_med_price": round(nv["hmed"], 4), "away_med_price": round(nv["amed"], 4), "med_margin": round(nv["margin"], 5),
                        "home_best_price": round(nv["hbest"], 4), "away_best_price": round(nv["abest"], 4)})
    return matched, unmatched


def snapshot_rows(matched: list[dict], now: datetime, kind: str) -> pd.DataFrame:
    snap = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [{"game_id": m["game_id"], "snapshot_utc": snap, "start_utc": m["start_utc"],
             "minutes_before_start": round((parse_utc(m["start_utc"]) - now).total_seconds() / 60, 1),
             "home_nv_prob": m["home_nv_prob"], "n_books": m["n_books"],
             "home_med_price": m["home_med_price"], "away_med_price": m["away_med_price"], "med_margin": m["med_margin"],
             "home_best_price": m["home_best_price"], "away_best_price": m["away_best_price"], "kind": kind} for m in matched]
    return pd.DataFrame(rows, columns=MARKET_COLS)


def migrate_market(path: Path) -> bool:
    """Upgrade a file in the 9-column layout to MARKET_COLS: old rows keep their text, the new columns are blank.
    Written to a temp file and swapped in, so a crash never leaves half a file. Returns True if it changed anything."""
    if not path.exists():
        return False
    old = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(old.columns) != LEGACY_COLS:
        return False
    for c in NEW_COLS:
        old[c] = ""
    tmp = path.with_suffix(".csv.tmp")
    old[MARKET_COLS].to_csv(tmp, index=False, lineterminator="\n")
    os.replace(tmp, path)
    return True


def append_market(path: Path, new: pd.DataFrame) -> int:
    """Append only; a (game_id, snapshot_utc) pair already in the file is skipped; the header is checked first."""
    migrate_market(path)
    if new.empty:
        return 0
    if path.exists():
        old = pd.read_csv(path, dtype={"game_id": str})
        assert list(old.columns) == MARKET_COLS, "market.csv: unexpected columns"
        have = set(zip(old["game_id"], old["snapshot_utc"]))
        new = new[[(g, s) not in have for g, s in zip(new["game_id"], new["snapshot_utc"])]]
    new.to_csv(path, mode="a", header=not path.exists(), index=False, lineterminator="\n")
    return len(new)


def quota_low_this_month(live_dir: Path, now: datetime) -> str | None:
    """A note like 'remaining 57 in 2026-12' if odds_quota.txt says the quota ran low this UTC month, else None."""
    f = live_dir / QUOTA_FILE
    if not f.exists():
        return None
    info = dict(line.split("=", 1) for line in f.read_text().splitlines() if "=" in line)
    return f"remaining {info.get('remaining')} in {info['month']}" if info.get("month") == now.strftime("%Y-%m") else None


def record_quota(live_dir: Path, remaining, now: datetime) -> None:
    """Under the floor: write the small file. At or above it: remove an old one (the quota came back). Unknown: leave alone."""
    f = live_dir / QUOTA_FILE
    try:
        left = int(float(remaining))
    except (TypeError, ValueError):
        return
    if left < QUOTA_FLOOR:
        f.write_text(f"remaining={left}\nmonth={now.strftime('%Y-%m')}\nnote=quota low; pre calls are skipped until the UTC month changes\n")
    elif f.exists():
        f.unlink()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def fetch(key: str, markets: str = "h2h"):
    """One call. Returns (events, response headers). Errors carry the class or status only: the URL holds the key."""
    try:
        r = requests.get(URL, params={"apiKey": key, "regions": "us", "markets": markets, "oddsFormat": "decimal"}, timeout=(5, 30))
    except requests.RequestException as err:
        raise RuntimeError(f"odds call failed: {type(err).__name__}") from None
    if r.status_code != 200:
        raise RuntimeError(f"odds call failed: HTTP {r.status_code}")
    return r.json(), r.headers


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["morning", "pre"], required=True)
    ap.add_argument("--raw-dir", type=Path, default=None, help="local debugging only; the workflows leave it out")
    ap.add_argument("--live-dir", type=Path, default=LIVE)
    a = ap.parse_args()
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        print("ODDS_API_KEY is not set")
        return 2
    migrate_market(a.live_dir / "market.csv")  # first, before any key check or call: later steps expect the new layout
    now = utcnow()
    low = quota_low_this_month(a.live_dir, now) if a.kind == "pre" else None
    if low:
        print(f"Credit floor: {low} (under {QUOTA_FLOOR}). No call made; this snapshot is a gap.")
        return 0
    # W3-A2: totals ride on the MORNING call only (+1 credit), and not when the credit floor is hit; the hourly calls stay moneyline only
    with_totals = a.kind == "morning" and not quota_low_this_month(a.live_dir, now)
    try:
        events, headers = fetch(key, "h2h,totals" if with_totals else "h2h")
    except RuntimeError as err:
        print(err)
        return 1
    usage = {k: headers.get(f"x-requests-{k}") for k in ("used", "remaining", "last")}
    print(f"API usage (credits): used {usage['used']}, remaining {usage['remaining']}, cost of this call {usage['last']}")
    record_quota(a.live_dir, usage["remaining"], now)
    if a.raw_dir:
        a.raw_dir.mkdir(parents=True, exist_ok=True)
        stamp = now.strftime("%Y%m%dT%H%M%SZ")
        (a.raw_dir / f"odds_{stamp}.json").write_text(json.dumps({"snapshot_utc": stamp, "usage": usage, "events": events}))
    schedule = pd.read_csv(a.live_dir / "schedule.csv", dtype={"game_id": str})
    matched, unmatched = match_events(events, schedule, now)
    n = append_market(a.live_dir / "market.csv", snapshot_rows(matched, now, a.kind))
    print(f"{len(events)} events from the API, {len(matched)} matched to our games, {n} rows appended ({a.kind})")
    for u in unmatched:
        print("  UNMATCHED:", u)
    if with_totals:
        try:  # never lets the totals file stop the run: the moneyline rows are already written
            t = append_totals(a.live_dir / TOTALS_FILE, totals_rows(events, schedule, now))
            print(f"{t} totals rows appended ({TOTALS_FILE})")
        except Exception as err:  # noqa: BLE001
            print(f"WARNING: totals not recorded: {type(err).__name__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
