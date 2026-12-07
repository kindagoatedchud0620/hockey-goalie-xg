"""Shooter-skill feature (V2, D37): shrunk past goal rate of the shooter.

shooter_skill = (past goals + K * league_rate) / (past shots + K)

"Past" = this shooter's shots on goal on game dates strictly before this shot's
date (same game and same day excluded, earlier seasons included if in the frame).
No history gives exactly league_rate. Pure function, writes nothing.
"""
import pandas as pd

K = 100  # fixed before any result (D37)


def add_shooter_skill(df: pd.DataFrame, league_rate: float) -> pd.DataFrame:
    """Return df plus a `shooter_skill` column. league_rate: goal rate of the training seasons."""
    # goals and shots per shooter per day, then a running total that leaves out the day itself
    daily = (df.groupby(["shooter_id", "game_date"])["is_goal"]
               .agg(goals="sum", shots="size").sort_index())
    past = daily.groupby(level="shooter_id").cumsum() - daily
    skill = (past["goals"] + K * league_rate) / (past["shots"] + K)
    out = df.copy()
    out["shooter_skill"] = skill.reindex(pd.MultiIndex.from_frame(df[["shooter_id", "game_date"]])).to_numpy()
    return out
