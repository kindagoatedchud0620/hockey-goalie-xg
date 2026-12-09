"""W3-A3: in-game tables from the raw play-by-play in data/raw (2021-22 to 2025-26, regular season), for the in-game work.

  python src/ingame_tables.py     writes three files to data/processed/ (data/ is not in git)

  goals.parquet          one row per goal, the SAME columns and rules as live/game_goals.csv (parse_shots.parse_goals) plus
                         game_date and season. Regulation and overtime goals, empty-net goals included.
  score_by_minute.parquet  one row per game per minute mark m = 0..60: home_goals and away_goals scored BEFORE game second 60*m
                         (a goal at exactly 60*m is not yet counted), plus the final result: home_win (shootout winners count) and
                         end_type (REG, OT, SO). m = 60 is the score at the end of regulation. Overtime is not on the grid.
  empty_net_spells.parquet  one row per spell when a team's net was empty (a goalie digit 0 in the play's situationCode): the team
                         that pulled (team_id), period, start_sec and end_sec (game seconds), pulled_diff (pulling team's goals
                         minus the other's, before the spell), skaters_at_start (pulling team), goals_for / goals_against during
                         the spell (against = empty-net goals), and ended_by ("goal", "end_of_period", "goalie_back").
Limit: the spell starts at the first play that SHOWS the empty net, which can be a few seconds after the pull (the feed has no
"goalie pulled" event), and a spell ended by a goal against is cut at that goal.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_shots  # noqa: E402
from build_games import parse_game as game_result  # noqa: E402

import json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
MINUTES = range(0, 61)


def score_rows(game: dict, goals: list[dict], res: dict) -> list[dict]:
    season, gdate = res["season"], res["game_date"]
    reg = [g for g in goals if g["period"] <= 3]
    rows = []
    for m in MINUTES:
        before = [g for g in reg if g["seconds_elapsed"] < 60 * m]
        h = sum(1 for g in before if g["team_id"] == game["homeTeam"]["id"])
        rows.append({"game_id": res["game_id"], "season": season, "game_date": gdate, "minute": m, "home_goals": h, "away_goals": len(before) - h,
                     "home_win": bool(res["home_win"]), "end_type": res["end_type"]})
    return rows


def spells(game: dict) -> list[dict]:
    """Walk the plays in order, tracking each team's goalie digit and the running score (goals counted AFTER they happen)."""
    home, away = game["homeTeam"]["id"], game["awayTeam"]["id"]
    score = {home: 0, away: 0}
    open_ = {}  # team -> spell being built
    out = []

    def close(team, t, why):
        sp = open_.pop(team)
        sp.update(end_sec=t, ended_by=why)
        out.append(sp)

    last_t = 0
    for play in game["plays"]:
        pd_ = play.get("periodDescriptor", {})
        if not pd_.get("number") or pd_.get("periodType") == "SO" or "situationCode" not in play:
            continue
        t = parse_shots.elapsed_seconds(pd_["number"], play["timeInPeriod"])
        last_t = t
        away_g, away_sk, home_sk, home_g = parse_shots.skaters_from_situation(play["situationCode"])
        ends = play["typeDescKey"] in ("period-end", "game-end")  # these only close spells, they never open one
        for team, other, goalie, sk in ((home, away, home_g, home_sk), (away, home, away_g, away_sk)):
            if goalie == 0 and team not in open_ and not ends:
                open_[team] = {"game_id": str(game["id"]), "team_id": team, "period": pd_["number"], "start_sec": t, "pulled_diff": score[team] - score[other],
                               "skaters_at_start": sk, "goals_for": 0, "goals_against": 0}
            elif goalie != 0 and team in open_:
                close(team, t, "goalie_back")
        if play["typeDescKey"] == "goal":
            scorer = play["details"]["eventOwnerTeamId"]
            score[scorer] += 1
            for team, sp in list(open_.items()):
                sp["goals_for" if scorer == team else "goals_against"] += 1
                if scorer != team:  # the empty net was scored on: that ends the spell
                    close(team, t, "goal")
        if ends:
            for team in list(open_):
                close(team, t, "end_of_period")
    for team in list(open_):
        close(team, last_t, "end_of_period")
    return out


def build(raw_dir: Path = RAW):
    goal_rows, score, spell_rows = [], [], []
    for f in sorted(raw_dir.glob("*.json")):
        game = json.loads(f.read_text())
        if game.get("gameType") != 2 or game.get("gameState") not in ("OFF", "FINAL"):
            continue
        res = game_result(game)
        goals = parse_shots.parse_goals(game)
        goal_rows += [{**g, "game_date": res["game_date"], "season": res["season"]} for g in goals]
        score += score_rows(game, goals, res)
        spell_rows += spells(game)
    return pd.DataFrame(goal_rows), pd.DataFrame(score), pd.DataFrame(spell_rows)


def main() -> None:
    goals, score, sp = build()
    OUT.mkdir(parents=True, exist_ok=True)
    goals.to_parquet(OUT / "goals.parquet", index=False)
    score.to_parquet(OUT / "score_by_minute.parquet", index=False)
    sp.to_parquet(OUT / "empty_net_spells.parquet", index=False)
    print(f"goals {len(goals):,} | games {score.game_id.nunique():,} x 61 minute marks | empty-net spells {len(sp):,}")


if __name__ == "__main__":
    main()
