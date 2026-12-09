"""W2-I4 (D84): the live goalie form for the Leafs page. Read-only. Never read by model or prediction code.

  python src/goalie_live.py

Reads live/goalie_games.csv (A's W2-A4): one row per goalie per team-game, shots against, goals against and the frozen live
model's xG against. Per goalie, goals saved above expected = xG against minus goals against. The shrinkage is the goalie
evaluator's own (`goalie_eval.shrink`, normal-normal empirical Bayes), fitted over every goalie in the live season, so the
"average goalie" is the same yardstick as the goalie table. Shortcut: the per-shot variance is approximated from each goalie's
average xG (the live file keeps no per-shot probabilities), so the ranges are a little rough. Goalies under MIN_SHOTS are shown
but not ranked (D26). Names come from the NHL player endpoint, with the id as a fallback.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import goalie_eval as ge  # noqa: E402
import nhl_api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
FILE = "goalie_games.csv"
TORONTO = 10
MIN_SHOTS = ge.MIN_SHOTS          # 500 shots faced before a rank is printed (D26)
Z95 = ge.Z95
COLS = ["goalie_id", "season", "shots_against", "goals_against", "xg_against"]
_names: dict = {}


def load(live=LIVE) -> pd.DataFrame | None:
    p = Path(live) / FILE
    if not p.exists():
        return None
    return pd.read_csv(p, dtype={"game_id": str, "goalie_id": "int64", "team_id": "int64"})


def goalie_table(rows: pd.DataFrame, team_id: int = TORONTO) -> pd.DataFrame:
    """One row per goalie of `team_id` in the latest season of the file. Empty frame when there are none."""
    if rows is None or rows.empty:
        return pd.DataFrame()
    season = int(rows["season"].max())
    s = rows[rows["season"] == season]
    g = (s.groupby(["goalie_id", "team_id"], as_index=False)
           .agg(shots_against=("shots_against", "sum"), goals_against=("goals_against", "sum"), xg_against=("xg_against", "sum")))
    n = g["shots_against"].to_numpy(float)
    d = (g["xg_against"] - g["goals_against"]).to_numpy(float) / n               # expected minus allowed, per shot
    pbar = g["xg_against"].to_numpy(float) / n
    var = n * pbar * (1 - pbar)                                                  # approximate Bernoulli variance of the goal count
    mu, _tau2, theta, post_var = ge.shrink(d, var / n ** 2)
    g["season"] = season
    g["gsax_raw"] = (g["xg_against"] - g["goals_against"]).round(3)
    g["gsax_shrunk"] = theta * n
    g["interval_low"] = (theta - Z95 * np.sqrt(post_var)) * n
    g["interval_high"] = (theta + Z95 * np.sqrt(post_var)) * n
    g["league_mean_gsax"] = mu * n
    g["above_avg"] = g["gsax_shrunk"] - g["league_mean_gsax"]
    g["ranked"] = g["shots_against"] >= MIN_SHOTS
    return g[g["team_id"] == team_id].sort_values("above_avg", ascending=False).reset_index(drop=True)


def goalie_name(gid) -> str:
    """Name from the NHL player endpoint, cached for this process. Falls back to the id; never raises."""
    gid = int(gid)
    if gid not in _names:
        try:
            d = nhl_api.get_json(f"https://api-web.nhle.com/v1/player/{gid}/landing", tries=2)   # short: a name is not worth a long wait
            _names[gid] = f"{d['firstName']['default']} {d['lastName']['default']}"
        except Exception:
            _names[gid] = f"goalie {gid}"
    return _names[gid]


def main(live=LIVE):
    t = goalie_table(load(live))
    if t.empty:
        print("no Toronto goalie rows yet")
        return t
    t = t.assign(name=t["goalie_id"].map(goalie_name))
    print(t[["name", "shots_against", "gsax_shrunk", "interval_low", "interval_high", "above_avg", "ranked"]].round(2).to_string(index=False))
    return t


if __name__ == "__main__":
    main()
