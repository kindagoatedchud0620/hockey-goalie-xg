"""One row per regular-season game, 2021-22 to 2025-26 (V4, D50): who played, who won, how it ended.

Fields (checked on real files): id, season, gameType (2 = regular), gameState ("OFF" = official final),
gameDate, homeTeam / awayTeam .id .abbrev .score, gameOutcome.lastPeriodType ("REG", "OT", "SO").
In a shootout game the final score already includes one added goal for the winner, so scores never tie.

Writes data/processed/games.parquet. It holds 2025-26 results by design: the game model must only read
them through load_games_dev() until the final test is approved.

Usage: python src/build_games.py
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "games.parquet"
HELD_OUT = 2025  # 2025-26: results stay unseen until the V4 final test (D50)
GAMES_PER_SEASON = 1312
END_TYPES = {"REG", "OT", "SO"}


def parse_game(g: dict) -> dict:
    """One finished regular-season game. Anything else is an error, never silently skipped."""
    assert g["gameType"] == 2, f'{g["id"]}: not a regular-season game'
    assert g["gameState"] == "OFF", f'{g["id"]}: not final (gameState {g["gameState"]})'
    end = g["gameOutcome"]["lastPeriodType"]
    assert end in END_TYPES, f'{g["id"]}: unknown ending {end}'
    h, a = g["homeTeam"]["score"], g["awayTeam"]["score"]
    assert h != a, f'{g["id"]}: tied score'
    return {"game_id": str(g["id"]), "season": int(str(g["season"])[:4]), "game_date": g["gameDate"],
            "home_id": g["homeTeam"]["id"], "away_id": g["awayTeam"]["id"],
            "home_goals": h, "away_goals": a, "end_type": end, "home_win": h > a}


def build_table(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    rows = [parse_game(json.loads(p.read_text())) for p in sorted(raw_dir.glob("*.json"))]
    return pd.DataFrame(rows).sort_values(["game_date", "game_id"]).reset_index(drop=True)


def load_games_dev(path: Path = OUT) -> pd.DataFrame:
    """All seasons before the held-out one. The filter runs inside the parquet read,
    so 2025-26 results never enter memory."""
    return pd.read_parquet(path, filters=[("season", "<", HELD_OUT)])


def main() -> None:
    df = build_table()
    assert df["game_id"].is_unique
    for season, n in df.groupby("season").size().items():
        assert n == GAMES_PER_SEASON, f"{season}: {n} games, expected {GAMES_PER_SEASON}"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"Wrote {len(df):,} games to {OUT}. {GAMES_PER_SEASON} per season, no ties, no repeats.")
    print("season  games  home-win rate  ended in OT  ended in SO")
    for season, h in df.groupby("season"):
        if season == HELD_OUT:  # count only: no outcome summary before the final test
            print(f"{season}    {len(h):5d}  (held out: no outcomes shown)")
            continue
        print(f"{season}    {len(h):5d}  {h['home_win'].mean():12.1%}  {(h['end_type'] == 'OT').mean():10.1%}  {(h['end_type'] == 'SO').mean():10.1%}")


if __name__ == "__main__":
    main()
