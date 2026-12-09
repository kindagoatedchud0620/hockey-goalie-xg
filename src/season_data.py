"""W1-A1 (D79) season data for the season simulator: standings, remaining schedule, overtime share, draft-lottery rules.

STANDINGS: GET https://api-web.nhle.com/v1/standings/now. Fields checked on a real response (2026-12-08): `standings[]` with
  teamAbbrev.default, teamName.default, conferenceAbbrev (E, W), divisionAbbrev (A, M, C, P), gamesPlayed, points, wins,
  losses, otLosses, regulationWins, regulationPlusOtWins, goalFor, goalAgainst. There is NO team id in it: ids come from
  market_fetch.TEAM_IDS by team name (32 of 32 match).
SCHEDULE: GET https://api-web.nhle.com/v1/schedule/{date} (one week per call), as in live_update.py.
  Remaining = regular-season games (gameType 2) whose gameState is not OFF/FINAL (FUT, PRE, LIVE, CRIT).
  check_games_total() compares gamesPlayed + remaining with the season length for every team (integrity check).
  FOUND ON REAL DATA (2026-12-08): 2026-27 is an 84-game season, not 82: all 32 teams have gamesPlayed + remaining = 84
  (1,344 games in all; 2021-22 to 2025-26 had 82 and 1,312). GAMES_PER_TEAM is therefore 84 for this season.
OVERTIME SHARE: share of 2021-22 to 2025-26 regular-season games that went past regulation (OT or shootout), from
  data/processed/games.parquet. data/ is not on GitHub, so write_constants() stores the result in live/season_constants.json
  once (python src/season_data.py --write-constants); the nightly job reads that file.
DRAFT LOTTERY (official source: NHL "2026 NHL Draft Lottery" guide, pages 3 and 29, read 2026-12-08):
  https://media.nhl.com/site/asset/public/ext/2025-26/2026DraftLotteryGuide.pdf
  - Participants: the 16 teams that missed the playoffs, seeded by regular-season points, fewest first (seed 1).
  - Odds to win the first draw by seed, in force since 2022 ("2022 - Present" column): 18.5, 13.5, 11.5, 9.5, 8.5, 7.5, 6.5,
    6.0, 5.0, 3.5, 3.0, 2.5, 2.0, 1.5, 0.5, 0.5 percent (1,000 combinations, sum 100).
  - Two draws: the first sets the first pick, the second sets the second pick. The guide: "The odds for the remaining teams
    will increase on a proportionate basis for the 2nd Lottery Draw". The other 14 teams take picks 3 to 16 in inverse order
    of points.
  - A team can move up at most 10 spots, so only seeds 1 to 11 can receive the first pick. The guide's table of odds to
    receive the first pick gives seeds 12 to 16 0.0% and seed 1 25.5% = 18.5% + the 7.0% that belonged to seeds 12 to 16.
SHORTCUTS (not in the guide, labelled): the guide prints the pick-1 table only. For the SECOND draw I apply the same two rules
  to the teams still in: seeds 13 to 16 cannot reach pick 2 (11 or more spots), and their share goes to the worst remaining
  seed. This is my reading, not a printed table; it moves pick-2 odds by a few tenths of a percent at most.
"""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_games  # noqa: E402
from market_fetch import TEAM_IDS, norm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONSTANTS = ROOT / "live" / "season_constants.json"
STANDINGS_URL = "https://api-web.nhle.com/v1/standings/now"
SCHEDULE_URL = "https://api-web.nhle.com/v1/schedule/{day}"
FINAL_STATES = {"OFF", "FINAL"}
GAMES_PER_TEAM = 84  # 2026-27; the check above is what found it

LOTTERY_ODDS = [18.5, 13.5, 11.5, 9.5, 8.5, 7.5, 6.5, 6.0, 5.0, 3.5, 3.0, 2.5, 2.0, 1.5, 0.5, 0.5]  # percent, by seed 1..16
LOTTERY_DRAWS = 2
MAX_MOVE_UP = 10
PICK1_ODDS_OFFICIAL = [25.5, 13.5, 11.5, 9.5, 8.5, 7.5, 6.5, 6.0, 5.0, 3.5, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0]  # guide, page 3


def _get(url: str) -> dict:
    r = requests.get(url, headers=download_games.HEADERS, timeout=download_games.TIMEOUT)
    r.raise_for_status()
    return r.json()


def load_standings(fetch=lambda: _get(STANDINGS_URL), teams: int = 32) -> pd.DataFrame:
    """One row per team: team_id, abbrev, conference, division, games_played, points, wins, reg_wins, row (regulation + OT wins)."""
    raw = fetch()
    rows = []
    for t in raw["standings"]:
        name = t["teamName"]["default"]
        assert norm(name) in TEAM_IDS, f"unknown team name in standings: {name}"
        rows.append({"team_id": TEAM_IDS[norm(name)], "abbrev": t["teamAbbrev"]["default"], "conference": t["conferenceAbbrev"],
                     "division": t["divisionAbbrev"], "games_played": t["gamesPlayed"], "points": t["points"], "wins": t["wins"],
                     "reg_wins": t["regulationWins"], "row": t["regulationPlusOtWins"], "goal_diff": t["goalFor"] - t["goalAgainst"]})
    df = pd.DataFrame(rows).sort_values("team_id").reset_index(drop=True)
    assert len(df) == teams and df["team_id"].is_unique, f"standings must list {teams} different teams"
    return df


def load_remaining(today: date, fetch=lambda day: _get(SCHEDULE_URL.format(day=day))) -> pd.DataFrame:
    """Regular-season games not yet final, from today to the end of the regular season: game_id, game_date, start_utc, home_id, away_id."""
    first = fetch(today.isoformat())
    last = date.fromisoformat(first["regularSeasonEndDate"])
    games, day, resp = {}, today, first
    while day <= last:
        for wk in resp["gameWeek"]:
            for g in wk["games"]:
                if g["gameType"] == 2 and g["gameState"] not in FINAL_STATES and wk["date"] >= today.isoformat():
                    games[g["id"]] = {"game_id": str(g["id"]), "game_date": wk["date"], "start_utc": g["startTimeUTC"],
                                      "home_id": g["homeTeam"]["id"], "away_id": g["awayTeam"]["id"]}
        day += timedelta(days=7)
        resp = fetch(day.isoformat()) if day <= last else None
    return pd.DataFrame(list(games.values()), columns=["game_id", "game_date", "start_utc", "home_id", "away_id"]).sort_values(
        ["start_utc", "game_id"]).reset_index(drop=True)


def check_games_total(standings: pd.DataFrame, remaining: pd.DataFrame, per_team: int = GAMES_PER_TEAM) -> list[int]:
    """Team ids whose games played + games still to play is not per_team (empty list = the two sources agree)."""
    left = pd.concat([remaining["home_id"], remaining["away_id"]]).value_counts()
    total = standings.set_index("team_id")["games_played"] + left.reindex(standings["team_id"]).fillna(0).astype(int).to_numpy()
    return sorted(total[total != per_team].index.tolist())


def overtime_share(games: pd.DataFrame) -> dict:
    """Share of games that went past regulation (OT or shootout), overall and per season. games: season, end_type."""
    past = games["end_type"].isin(["OT", "SO"])
    per = past.groupby(games["season"]).mean()
    return {"overtime_share": float(past.mean()), "games": int(len(games)), "ot": int((games["end_type"] == "OT").sum()),
            "so": int((games["end_type"] == "SO").sum()), "by_season": {int(s): float(v) for s, v in per.items()}}


def write_constants(path: Path = CONSTANTS) -> dict:
    games = pd.read_parquet(ROOT / "data" / "processed" / "games.parquet", columns=["season", "end_type"])
    out = overtime_share(games)
    out["seasons"] = f"{games['season'].min()}-{games['season'].max()} (starting years)"
    out["definition"] = "games ended in overtime or a shootout / all regular-season games"
    path.write_text(json.dumps(out, indent=1) + "\n")
    return out


def lottery_pick1_odds() -> list[float]:
    """Odds (percent) to receive the first pick by seed: seeds beyond the 10-spot limit get 0 and their share goes to seed 1."""
    eligible = MAX_MOVE_UP + 1
    odds = [o if s < eligible else 0.0 for s, o in enumerate(LOTTERY_ODDS)]
    odds[0] += sum(LOTTERY_ODDS[eligible:])
    return odds


def _draw(seeds: list[int], pick: int, rng: np.random.Generator) -> int:
    """Draw the team that gets `pick` from the seeds still in: odds proportional to the base odds, seeds that would move up
    more than MAX_MOVE_UP are ineligible and their share goes to the worst (lowest-numbered) remaining seed."""
    w = np.array([LOTTERY_ODDS[s - 1] for s in seeds], float)
    w = w / w.sum() * 100 if pick > 1 else w  # second draw: remaining odds scaled up proportionally
    ok = np.array([s - pick <= MAX_MOVE_UP for s in seeds])
    w2 = np.where(ok, w, 0.0)
    w2[int(np.argmin(seeds))] += w[~ok].sum()
    return seeds[int(rng.choice(len(seeds), p=w2 / w2.sum()))]


def lottery_order(rng: np.random.Generator) -> list[int]:
    """One lottery: the seeds (1 = fewest points) in pick order 1..16. Two draws, then inverse order of points."""
    left, picks = list(range(1, 17)), []
    for pick in range(1, LOTTERY_DRAWS + 1):
        w = _draw(left, pick, rng)
        picks.append(w)
        left.remove(w)
    return picks + left


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-constants", action="store_true", help="once: store the overtime share in live/season_constants.json")
    a = ap.parse_args()
    if a.write_constants:
        out = write_constants()
        print(f"Wrote {CONSTANTS}: {out['overtime_share']:.4f} of {out['games']:,} games went past regulation "
              f"({out['ot']:,} OT, {out['so']:,} shootouts)")
        return
    st, rem = load_standings(), load_remaining(date.today())
    bad = check_games_total(st, rem)
    print(f"{len(st)} teams, {len(rem)} games left; games played + left = {GAMES_PER_TEAM} for every team: {not bad}" + (f" (off: {bad})" if bad else ""))


if __name__ == "__main__":
    main()
