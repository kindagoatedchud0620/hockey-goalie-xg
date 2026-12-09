"""W1-B1 (D79 F): season simulator. Plays out the rest of the NHL regular season 100,000 times (seed 42) and appends one row per team.

  python src/season_sim.py [--date YYYY-MM-DD] [--n 100000]    nightly, after the prediction steps; continue-on-error

Inputs: live/model_2026.json (frozen V5 coefficients), live/game_xg.csv (finished games, for tonight's ratings),
live/season_constants.json (overtime share, from A), and from the NHL API via season_data.py: the standings and the remaining schedule.
Output: live/season_sim.csv, APPEND ONLY, columns date, team (abbreviation), playoff, presidents, division, lottery_win_pick1; all are
chances between 0 and 1 over the simulated seasons. It never reads or writes the prediction, result or market files.

Game: the home team wins with the frozen V5 recipe's probability, from tonight's ratings. SHORTCUT (D79, labelled on the page): ratings are
not updated inside a simulated season, so the ranges come out a little too narrow. With the overtime share (every regular-season game
of 2021-22 to 2025-26 that went past regulation, from A) the game ends after regulation; the loser then gets 1 point. Points: 2 for a win,
1 for the loser of an overtime or shootout game. A regulation win counts for the first tie-break; an overtime win does not.
Playoffs: the top 3 of each division by points, then the 2 best of the rest of the conference (wild cards). Ties in points are broken by
regulation wins, then at random (SHORTCUT: the NHL's later tie-breaks are not used). Presidents' Trophy = most points in the league.
Division = first place in the division. Lottery: the 16 teams that miss the playoffs are seeded by points, fewest first; the chance of the
first pick is A's official table (`season_data.lottery_pick1_odds`; seeds 12 to 16 cannot move up 10 spots).
Self-check on every run: 16 teams make the playoffs, 1 wins the Presidents' Trophy, 4 win a division, 1 gets the first pick, in every simulation.
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_xg_logit as gx
import live_predict as lp
import season_data as sd

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "live"
SEED = 42
N_SIMS = 100_000
CHUNK = 10_000
COLS = ["date", "team", "playoff", "presidents", "division", "lottery_win_pick1"]
DIV_SPOTS, WILD_CARDS = 3, 2


# ---------- tonight's win probabilities ----------
def team_rates(hist: pd.DataFrame, season: int) -> pd.DataFrame:
    """Every team's rating after ALL finished games of the season (the same add_ratings as the nightly predictor).
    One future row per team on a day after the history, so a team's rating is built from its real games only."""
    past = lp.history_to_tg(hist[hist["season"] == season])
    teams = sorted(set(past["team"]))
    future = pd.DataFrame({"game_id": [f"future{t}" for t in teams], "season": season, "game_date": "9999-12-31", "team": teams,
                           "opp": teams, "is_home": True, "xg_for": np.nan, "xg_against": np.nan})
    tg = gx.add_ratings(pd.concat([past, future], ignore_index=True).sort_values(["season", "game_date", "game_id"]).reset_index(drop=True),
                        lp.W, lp.K)
    return tg[tg["game_id"].str.startswith("future")].set_index("team")[["rate_for", "rate_against", "league_mean"]]


def remaining_probs(hist: pd.DataFrame, remaining: pd.DataFrame, model: dict) -> np.ndarray:
    """Home-win chance of each remaining game: the frozen recipe, applied with tonight's ratings."""
    r = team_rates(hist, model["season"])
    h, a = r.loc[remaining["home_id"]], r.loc[remaining["away_id"]]
    home_exp = h["rate_for"].to_numpy() + a["rate_against"].to_numpy() - h["league_mean"].to_numpy()
    away_exp = a["rate_for"].to_numpy() + h["rate_against"].to_numpy() - h["league_mean"].to_numpy()
    F = pd.DataFrame({"home_exp": home_exp, "away_exp": away_exp})
    return lp.probabilities(F, [model["coef"]["home_exp"], model["coef"]["away_exp"]], model["intercept"])


# ---------- the simulation ----------
def _key(points, reg_wins, rng):
    """Sort key: points, then regulation wins, then a random number (higher = better)."""
    return points * 1e6 + reg_wins * 1e3 + rng.random(points.shape)


def simulate(standings: pd.DataFrame, remaining: pd.DataFrame, p_home, ot_share: float, n: int = N_SIMS, seed: int = SEED) -> pd.DataFrame:
    """Chances per team (rows in standings order). Raises if any simulated season breaks the 16 / 1 / 4 / 1 counts."""
    st = standings.reset_index(drop=True)
    T, G = len(st), len(remaining)
    idx = {t: i for i, t in enumerate(st["team_id"])}
    hi, ai = remaining["home_id"].map(idx).to_numpy(), remaining["away_id"].map(idx).to_numpy()
    Hinc, Ainc = np.zeros((G, T)), np.zeros((G, T))
    Hinc[np.arange(G), hi] = 1
    Ainc[np.arange(G), ai] = 1
    p = np.asarray(p_home, float)
    base_pts, base_reg = st["points"].to_numpy(float), st["reg_wins"].to_numpy(float)
    conf, div = st["conference"].to_numpy(), st["division"].to_numpy()
    groups_div = [np.where(div == d)[0] for d in sorted(set(div))]
    groups_conf = [(np.where(conf == c)[0]) for c in sorted(set(conf))]
    odds = np.array(sd.lottery_pick1_odds()) / 100
    cum_odds = np.cumsum(odds)
    rng = np.random.default_rng(seed)
    tot = {k: np.zeros(T) for k in ("playoff", "presidents", "division", "lottery_win_pick1")}
    done = 0
    while done < n:
        m = min(CHUNK, n - done)
        hw = rng.random((m, G)) < p                      # home team wins
        ot = rng.random((m, G)) < ot_share               # game went past regulation
        pts = base_pts + np.where(hw, 2.0, ot) @ Hinc + np.where(hw, ot, 2.0) @ Ainc
        reg = base_reg + (hw & ~ot) @ Hinc + (~hw & ~ot) @ Ainc
        key = _key(pts, reg, rng)
        playoff = np.zeros((m, T), bool)
        div_win = np.zeros((m, T), bool)
        for g in groups_div:                              # top 3 of each division
            order = np.argsort(-key[:, g], axis=1)
            rows = np.arange(m)[:, None]
            playoff[rows, g[order[:, :DIV_SPOTS]]] = True
            div_win[np.arange(m), g[order[:, 0]]] = True
        for g in groups_conf:                             # 2 wild cards from the rest of the conference
            rest = np.where(playoff[:, g], -np.inf, key[:, g])
            order = np.argsort(-rest, axis=1)[:, :WILD_CARDS]
            playoff[np.arange(m)[:, None], g[order]] = True
        pres = np.zeros((m, T), bool)
        pres[np.arange(m), key.argmax(axis=1)] = True
        seed_order = np.argsort(np.where(playoff, np.inf, key), axis=1)[:, :T - int(playoff[0].sum())]   # lottery teams, fewest points first
        seed = np.minimum((rng.random(m)[:, None] > cum_odds[None, :]).sum(axis=1), len(odds) - 1)
        lot = np.zeros((m, T), bool)
        lot[np.arange(m), seed_order[np.arange(m), seed]] = True
        assert (playoff.sum(axis=1) == len(groups_div) * DIV_SPOTS + len(groups_conf) * WILD_CARDS).all(), "playoff field is not 16 teams"
        assert (pres.sum(axis=1) == 1).all() and (div_win.sum(axis=1) == len(groups_div)).all() and (lot.sum(axis=1) == 1).all()
        for k, a in (("playoff", playoff), ("presidents", pres), ("division", div_win), ("lottery_win_pick1", lot)):
            tot[k] += a.sum(axis=0)
        done += m
    out = pd.DataFrame({"team": st["abbrev"]})
    for k, v in tot.items():
        out[k] = np.round(v / n, 5)
    return out


# ---------- the nightly step ----------
def append_rows(table: pd.DataFrame, day: str, live=LIVE) -> int:
    """Append one row per team for `day`; a day already in the file is never written twice. Returns rows written."""
    path = Path(live) / "season_sim.csv"
    if path.exists() and day in set(pd.read_csv(path, usecols=["date"])["date"].astype(str)):
        print(f"{day} is already in {path.name}: nothing appended")
        return 0
    out = table.assign(date=day)[COLS]
    out.to_csv(path, mode="a", header=not path.exists(), index=False)
    print(f"appended {len(out)} rows to {path}")
    return len(out)


def run(live=LIVE, today: date | None = None, n: int = N_SIMS, standings=None, remaining=None) -> pd.DataFrame | None:
    live = Path(live)
    today = today or datetime.now(timezone.utc).astimezone(ZoneInfo("America/New_York")).date()
    st = standings if standings is not None else sd.load_standings()
    rem = remaining if remaining is not None else sd.load_remaining(today)
    if rem.empty:
        print("no regular-season games left: nothing to simulate")
        return None
    season = int(str(rem["game_id"].iloc[0])[:4])
    mp = lp.model_path(season, live)
    assert mp.exists(), f"no frozen model for {season}"
    model = json.loads(mp.read_text())
    hist = pd.read_csv(live / "game_xg.csv", dtype={"game_id": str, "game_date": str})
    bad = sd.check_games_total(st, rem)
    assert not bad, f"games played + games left is not {sd.GAMES_PER_TEAM} for teams {bad}: standings and schedule disagree"
    ot = json.loads((live / "season_constants.json").read_text())["overtime_share"]
    table = simulate(st, rem, remaining_probs(hist, rem, model), ot, n=n)
    append_rows(table, today.isoformat(), live)
    return table


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", type=date.fromisoformat, default=None, help="default: today in New York")
    ap.add_argument("--n", type=int, default=N_SIMS)
    a = ap.parse_args()
    t = run(today=a.date, n=a.n)
    if t is not None:
        print(t.sort_values("playoff", ascending=False).to_string(index=False))
