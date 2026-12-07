"""Download one game's play-by-play and print its field names.

Run once, by hand, before trusting any field name in the parser.
Usage: python src/inspect_one_game.py [game_id]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import requests

URL = "https://api-web.nhle.com/v1/gamecenter/{game_id}/play-by-play"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
DEFAULT_GAME_ID = 2024020001  # 2024-25 regular season, game 1


def fetch(game_id: int) -> dict:
    resp = requests.get(URL.format(game_id=game_id), timeout=30)
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    game_id = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_GAME_ID
    game = fetch(game_id)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = RAW_DIR / f"{game_id}.json"
    out.write_text(json.dumps(game))
    print(f"Saved raw game to {out}")

    print("\nTop-level keys:", sorted(game.keys()))
    plays = game.get("plays", [])
    print(f"Number of plays: {len(plays)}")

    print("\nEvent type counts (typeDescKey):")
    for kind, n in Counter(p.get("typeDescKey") for p in plays).most_common():
        print(f"  {kind}: {n}")

    print("\nTop-level keys on each play:")
    print(" ", sorted({k for p in plays for k in p.keys()}))

    details_keys = Counter()
    for p in plays:
        details_keys.update(p.get("details", {}).keys())
    print("\nKeys inside 'details' (all event types, with counts):")
    for k, n in details_keys.most_common():
        print(f"  {k}: {n}")

    print("\nSample shot-on-goal play:")
    shot = next((p for p in plays if p.get("typeDescKey") == "shot-on-goal"), None)
    print(json.dumps(shot, indent=2) if shot else "  (none in this game)")

    print("\nChecking the fields named in the plan:")
    for field in ["xCoord", "yCoord", "zoneCode", "shotType", "situationCode",
                  "shootingTeamId", "scoringPlayerId", "goalieInNetId"]:
        present = sum(1 for p in plays if field in p.get("details", {}))
        print(f"  details.{field}: present on {present} plays")
    print("  situationCode (top-level):", sum(1 for p in plays if "situationCode" in p),
          "plays")
    print("  homeTeamDefendingSide (top-level game key):",
          "homeTeamDefendingSide" in game, "| rosterSpots:", "rosterSpots" in game)


if __name__ == "__main__":
    main()
