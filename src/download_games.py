"""Download regular-season play-by-play for the last 5 seasons.

One JSON file per game in data/raw/{game_id}.json. Resumable: games already on
disk are skipped, and each file is written to a temp name then renamed, so a
crash never leaves a half-written game.

Usage: python src/download_games.py
"""
import json
import os
import time
from pathlib import Path

import requests

SEASON_STARTS = [2021, 2022, 2023, 2024, 2025]  # 2021-22 ... 2025-26
MAX_GAME_NUMBER = 1400  # 32 teams x 82 games / 2 = 1312; extra room, 404s skipped
URL = "https://api-web.nhle.com/v1/gamecenter/{game_id}/play-by-play"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
HEADERS = {"User-Agent": "hockey-goalie-xg/0.1 (student project)"}
PAUSE_SECONDS = 0.05
RETRIES = 3
TIMEOUT = (5, 20)  # (connect, read) seconds; one tuple, so a slow server cannot stall us
MISSING_LOG = RAW_DIR.parent / "missing_games.txt"


def game_ids():
    for year in SEASON_STARTS:
        for n in range(1, MAX_GAME_NUMBER + 1):
            # 02 = regular season
            yield f"{year}02{n:04d}"


def fetch_json(game_id: str):
    """Return parsed JSON, None for a missing game (404), or raise after retries."""
    last_error = None
    for attempt in range(RETRIES):
        try:
            resp = requests.get(URL.format(game_id=game_id), headers=HEADERS, timeout=TIMEOUT)
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as err:
            last_error = err
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Giving up on game {game_id}: {last_error}")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    saved = skipped_existing = 0
    missing = []

    for game_id in game_ids():
        out = RAW_DIR / f"{game_id}.json"
        if out.exists():
            skipped_existing += 1
            continue

        game = fetch_json(game_id)
        time.sleep(PAUSE_SECONDS)
        if game is None:
            missing.append(game_id)
            continue
        if game.get("gameType") != 2:  # keep regular season only
            continue

        tmp = out.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(game))
        os.replace(tmp, out)
        saved += 1
        if saved % 200 == 0:
            print(f"  saved {saved} games (latest {game_id})", flush=True)

    MISSING_LOG.write_text("\n".join(missing) + "\n")  # every 404, by id
    total = len(list(RAW_DIR.glob("*.json")))
    print(f"Done. new={saved} already_on_disk={skipped_existing} "
          f"missing(404)={len(missing)} (ids in {MISSING_LOG}) total_on_disk={total}")


if __name__ == "__main__":
    main()
