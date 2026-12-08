"""V5 game-level xG history (D58, D59): live/game_xg.csv, one row per team per game, 2023-24 to 2025-26.
xG is the step-forward p_boost_cal from predictions_oos.parquet (D53): no shot model scored a season it saw.
2021-22 and 2022-23 have no honest xG, so they are not here. xg_for = sum of xG on shots BY the team;
xg_against = on shots against it. A game with no shot for a side gets 0.

Usage: python src/build_game_xg.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = ROOT / "live" / "game_xg.csv"
COLS = ["game_id", "game_date", "season", "team_id", "opp_id", "is_home", "xg_for", "xg_against"]


def team_rows(games: pd.DataFrame, shots: pd.DataFrame) -> pd.DataFrame:
    """games: game_id, season, game_date, home_id, away_id. shots: game_id, defending_team_id, p_boost_cal."""
    against = shots.groupby(["game_id", "defending_team_id"])["p_boost_cal"].sum()
    rows = []
    for is_home, team, opp in ((True, "home_id", "away_id"), (False, "away_id", "home_id")):
        r = games[["game_id", "game_date", "season"]].assign(team_id=games[team], opp_id=games[opp], is_home=is_home)
        # shots by `team` are shots against `opp`
        r["xg_for"] = [against.get((g, o), 0.0) for g, o in zip(r["game_id"], r["opp_id"])]
        r["xg_against"] = [against.get((g, t), 0.0) for g, t in zip(r["game_id"], r["team_id"])]
        rows.append(r)
    return pd.concat(rows, ignore_index=True).sort_values(["game_date", "game_id", "is_home"], ascending=[True, True, False])[COLS]


def main() -> None:
    shots = pd.read_parquet(PROC / "predictions_oos.parquet", columns=["game_id", "season", "defending_team_id", "p_boost_cal"])
    games = pd.read_parquet(PROC / "games.parquet")  # 2025-26 is development data now (D58)
    games = games[games["season"].isin(shots["season"].unique())]
    assert set(shots["game_id"]) <= set(games["game_id"]), "shots from a game that is not in the games table"
    out = team_rows(games, shots)
    assert len(out) == 2 * len(games) and out.groupby("game_id").size().eq(2).all()
    assert abs(out["xg_for"].sum() - shots["p_boost_cal"].sum()) < 1e-6, "xG lost or doubled"
    OUT.parent.mkdir(exist_ok=True)
    out.round({"xg_for": 5, "xg_against": 5}).to_csv(OUT, index=False)
    print(f"Wrote {OUT}: {len(out):,} rows ({len(games):,} games x 2), {OUT.stat().st_size / 1e3:.0f} KB")
    for s, g in out.groupby("season"):
        print(f"  {s}-{str(s + 1)[2:]}: {len(g):,} rows, mean xG for {g['xg_for'].mean():.3f}, home {g[g.is_home]['xg_for'].mean():.3f} / away {g[~g.is_home]['xg_for'].mean():.3f}")


if __name__ == "__main__":
    main()
