"""W3-A1: live/arenas.csv, one row per team: team_id, arena, lat, lon, tz, elevation_m, source. Run once (needs the network).

Arena per team: Wikipedia "List of National Hockey League arenas", Current arenas table. Coordinates: the coordinates of each
arena's own Wikipedia article. Elevation: Open-Meteo elevation API (a 90 m terrain model, so good to a few metres at best; it is
only used to tell Denver, Salt Lake City and Calgary from the coast). Time zone: IANA zone of the arena's city, typed below.
No secrets are sent; only public arena names and coordinates.
"""
import re
import sys
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market_fetch  # noqa: E402  (team name -> NHL team id)

OUT = Path(__file__).resolve().parent.parent / "live" / "arenas.csv"
H = {"User-Agent": "hockey-goalie-xg/0.1 (student project)"}
WIKI = "https://en.wikipedia.org/w/api.php"
TZ = {  # by team id; the arena's city
    13: "America/New_York", 14: "America/New_York", 8: "America/Toronto", 9: "America/Toronto", 15: "America/New_York",
    7: "America/New_York", 12: "America/New_York", 17: "America/Detroit", 3: "America/New_York", 29: "America/New_York",
    5: "America/New_York", 1: "America/New_York", 10: "America/Toronto", 6: "America/New_York", 2: "America/New_York",
    4: "America/New_York", 25: "America/Chicago", 18: "America/Chicago", 52: "America/Winnipeg", 19: "America/Chicago",
    30: "America/Chicago", 16: "America/Chicago", 21: "America/Denver", 68: "America/Denver", 20: "America/Edmonton",
    22: "America/Edmonton", 55: "America/Los_Angeles", 26: "America/Los_Angeles", 24: "America/Los_Angeles",
    23: "America/Vancouver", 28: "America/Los_Angeles", 54: "America/Los_Angeles"}


def wiki(**p):
    r = requests.get(WIKI, params={"format": "json", **p}, headers=H, timeout=30)
    r.raise_for_status()
    return r.json()


def build() -> pd.DataFrame:
    text = wiki(action="parse", page="List_of_National_Hockey_League_arenas", prop="wikitext")["parse"]["wikitext"]["*"]
    table = text.split("==Current arenas==")[1].split("\n==")[0]
    rows = [(a.split("|")[0], t.split("|")[0]) for a, t in re.findall(r"! scope=\"row\"\|\s*\[\[([^\]]+)\]\]\s*\n\|[^\n]*\n\|\s*\[\[([^\]]+)\]\]", table)]
    out = []
    for i in range(0, len(rows), 20):
        chunk = rows[i:i + 20]
        q = wiki(action="query", titles="|".join(a for a, _ in chunk), prop="coordinates", colimit="max", redirects=1)["query"]
        redir = {x["from"]: x["to"] for x in q.get("redirects", [])}
        pages = {p["title"]: p for p in q["pages"].values()}
        for arena, team in chunk:
            c = pages[redir.get(arena, arena)]["coordinates"][0]
            out.append({"team_id": market_fetch.TEAM_IDS[market_fetch.norm(team)], "arena": arena, "lat": round(c["lat"], 5), "lon": round(c["lon"], 5)})
    df = pd.DataFrame(out).sort_values("team_id").reset_index(drop=True)
    el = requests.get("https://api.open-meteo.com/v1/elevation", timeout=30,
                      params={"latitude": ",".join(map(str, df["lat"])), "longitude": ",".join(map(str, df["lon"]))}).json()["elevation"]
    df["tz"] = df["team_id"].map(TZ)
    df["elevation_m"] = [round(e) for e in el]
    df["source"] = "arena: Wikipedia NHL arena list; lat/lon: the arena's Wikipedia article; elevation: Open-Meteo; tz: IANA zone of the city (read 2026-12-09)"
    return df[["team_id", "arena", "lat", "lon", "tz", "elevation_m", "source"]]


if __name__ == "__main__":
    d = build()
    d.to_csv(OUT, index=False)
    print(f"Wrote {OUT}: {len(d)} arenas")
