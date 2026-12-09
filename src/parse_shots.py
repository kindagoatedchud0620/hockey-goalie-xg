"""Turn raw game files into one shots table: one row per shot on goal.

Shots on goal = `shot-on-goal` events + `goal` events (goals are their own
event type in the NHL feed). Missed and blocked shots are NOT shots on goal.
Removed: empty-net shots, shootout shots, penalty shots.

Every feature uses only events BEFORE the shot. goalie_id is kept for the
goalie evaluator only and is never a model feature.

Field names were checked against real data: see docs/api-field-notes.md.

Usage: python src/parse_shots.py
"""
import json
import math
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "shots.parquet"

SHOT_TYPES = {"shot-on-goal", "goal"}
REBOUND_WINDOW_SECONDS = 3  # a shot on goal this close before = rebound
NET_X = 89  # feet from centre ice to the goal line


def elapsed_seconds(period: int, time_in_period: str) -> int:
    """Seconds since the game started. Each period is 20 min (5 min OT is fine as 1200 base)."""
    mm, ss = time_in_period.split(":")
    return (period - 1) * 1200 + int(mm) * 60 + int(ss)


def skaters_from_situation(code: str):
    """situationCode is 4 digits: away goalie, away skaters, home skaters, home goalie."""
    away_goalie, away_skaters, home_skaters, home_goalie = (int(c) for c in code)
    return away_goalie, away_skaters, home_skaters, home_goalie


def shot_geometry(x: float, y: float, target_sign: int):
    """Distance and angle to the net the shooter attacks.

    target_sign is +1 if the shooter attacks the +x net, -1 for the -x net.
    Angle is measured from the line straight out from the net (0 = straight on).
    """
    dx = target_sign * NET_X - x
    distance = math.hypot(dx, y)
    angle = math.degrees(math.atan2(abs(y), abs(dx)))
    return distance, angle


def parse_goals(game: dict) -> list[dict]:
    """One row per goal in regulation or overtime (shootout goals are not goals), empty-net goals included (parse_game drops them).
    seconds_elapsed is game seconds (see elapsed_seconds); team_id is the scoring team; home_score and away_score are AFTER the
    goal; empty_net is 1 if the net the goal went into had no goalie; strength is scorer skaters v defender skaters at the goal,
    so a scorer with 6 skaters had its own goalie pulled. Needs no coordinates or goalie, so it never filters a goal out."""
    home_id = game["homeTeam"]["id"]
    rows = []
    for play in game["plays"]:
        if play["typeDescKey"] != "goal" or play.get("periodDescriptor", {}).get("periodType") == "SO":
            continue
        d = play["details"]
        away_g, away_sk, home_sk, home_g = skaters_from_situation(play["situationCode"])
        home_scored = d["eventOwnerTeamId"] == home_id
        scorer, defender = (home_sk, away_sk) if home_scored else (away_sk, home_sk)
        period = play["periodDescriptor"]["number"]
        rows.append({"game_id": str(game["id"]), "period": period, "seconds_elapsed": elapsed_seconds(period, play["timeInPeriod"]),
                     "team_id": d["eventOwnerTeamId"], "home_score": d["homeScore"], "away_score": d["awayScore"],
                     "empty_net": int((away_g if home_scored else home_g) == 0), "strength": f"{scorer}v{defender}"})
    return rows


def parse_game(game: dict, removed: Counter | None = None, keep_xy: bool = False) -> list[dict]:
    """keep_xy adds _x, _y (raw rink spot) and _target (+1/-1 net attacked). Off by default,
    so shots.parquet and data contract 1 never change. Used by export_sim_shots.py."""
    removed = removed if removed is not None else Counter()
    game_id = str(game["id"])
    home_id = game["homeTeam"]["id"]
    away_id = game["awayTeam"]["id"]
    season = int(str(game["season"])[:4])  # 20252026 -> 2025 (data contract 1)
    game_date = game["gameDate"]

    rows = []
    prev = None  # previous play (any type), used for "last event" features
    prev_t = None  # game seconds of that previous play
    last_sog_seconds = None  # time of the most recent shot on goal ...
    last_sog_team = None  # ... and the team that took it (rebound = same team)
    score_home = score_away = 0  # running score, updated AFTER each goal

    shot_number = 0
    for play in game["plays"]:
        kind = play["typeDescKey"]
        period_info = play.get("periodDescriptor", {})
        period = period_info.get("number")
        period_type = period_info.get("periodType")
        t = elapsed_seconds(period, play["timeInPeriod"]) if period else None

        if kind in SHOT_TYPES:
            d = play.get("details", {})
            goalie_id = d.get("goalieInNetId")
            shooting_team = d.get("eventOwnerTeamId")
            _, away_sk_now, home_sk_now, _ = skaters_from_situation(play["situationCode"])
            # first matching filter wins, so each removed shot is counted once
            if period_type == "SO":
                reason = "shootout"
            elif goalie_id is None:
                reason = "empty net"
            elif min(away_sk_now, home_sk_now) < 3:
                # penalty shot: 1 skater vs 0 (real play always has 3+ a side)
                reason = "penalty shot"
            elif "xCoord" not in d or "yCoord" not in d:
                reason = "no coordinates"
            else:
                reason = None
            skip = reason is not None
            if skip:
                removed[reason] += 1
            if not skip:
                shooter_is_home = shooting_team == home_id
                side = play["homeTeamDefendingSide"]
                # home defends 'right' (+x) -> home shoots toward -x, and vice versa
                home_target = -1 if side == "right" else 1
                target = home_target if shooter_is_home else -home_target
                distance, angle = shot_geometry(d["xCoord"], d["yCoord"], target)

                away_g, away_sk, home_sk, home_g = skaters_from_situation(play["situationCode"])
                if shooter_is_home:
                    shooter_skaters, defender_skaters = home_sk, away_sk
                    score_diff = score_home - score_away
                else:
                    shooter_skaters, defender_skaters = away_sk, home_sk
                    score_diff = score_away - score_home

                rebound = (
                    t is not None
                    and last_sog_seconds is not None
                    and last_sog_team == shooting_team
                    and t - last_sog_seconds <= REBOUND_WINDOW_SECONDS
                )
                secs_since_last = (
                    t - prev_t if t is not None and prev_t is not None else None
                )

                shot_number += 1
                rows.append({
                    "shot_id": f"{game_id}-{shot_number:04d}",
                    "game_id": game_id,
                    "season": season,
                    "game_date": game_date,
                    "period": period,
                    "game_seconds": t,
                    "is_goal": kind == "goal",
                    "shot_type": d.get("shotType"),
                    "distance": distance,
                    "angle": angle,
                    "rebound": rebound,
                    "secs_since_last_event": secs_since_last,
                    "last_event_type": prev["typeDescKey"] if prev else None,
                    "shooter_skaters": shooter_skaters,
                    "defender_skaters": defender_skaters,
                    "score_diff": score_diff,
                    "shooter_is_home": shooter_is_home,
                    # kept for the goalie evaluator only, never a model feature
                    "goalie_id": goalie_id,
                    # goal events name the shooter 'scoringPlayerId' instead
                    "shooter_id": d.get("shootingPlayerId", d.get("scoringPlayerId")),
                    "shooting_team_id": shooting_team,
                    "defending_team_id": away_id if shooter_is_home else home_id,
                    **({"_x": d["xCoord"], "_y": d["yCoord"], "_target": target} if keep_xy else {}),
                })

            if kind in SHOT_TYPES:
                last_sog_seconds, last_sog_team = t, shooting_team

        if kind == "goal":
            d = play.get("details", {})
            if "homeScore" in d and "awayScore" in d:
                score_home, score_away = d["homeScore"], d["awayScore"]

        prev, prev_t = play, t

    return rows


def build_table(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    rows, removed = [], Counter()
    for path in sorted(raw_dir.glob("*.json")):
        rows.extend(parse_game(json.loads(path.read_text()), removed))
    print(f"Shot events seen: {len(rows) + sum(removed.values()):,}")
    for reason in ("shootout", "empty net", "penalty shot", "no coordinates"):
        print(f"  removed {reason}: {removed[reason]:,}")
    return pd.DataFrame(rows)


def main() -> None:
    df = build_table()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"Wrote {len(df)} shots from {df['game_id'].nunique()} games to {OUT}")


if __name__ == "__main__":
    main()
