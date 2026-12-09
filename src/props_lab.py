"""W3-B3 (D90 3b): player and goalie props, CALIBRATION ONLY. No prop odds exist on the free plan; nothing here is compared with a price.

  python src/props_lab.py          walk-forward over 2024-25 and 2025-26 (history from 2023-24 on, the honest-xG seasons, D59)

Three families, every number from EARLIER games only (strictly earlier dates), settings fixed before any result was seen:
  1. Skater shots on goal, P(at least k) for k = 1 to 4: Poisson with mean = player rate x opponent factor.
  2. Anytime goal: P(at least 1) = 1 - exp(-lambda), lambda = player xG rate x opponent factor.
  3. Goalie saves, P(at least k) for k = 20, 22, ..., 32: saves ~ Poisson(expected shots against x (1 - league goal rate)).
Player rate = (sum over the last W = 40 earlier games played + K = 20 pseudo-games x position-group mean) / (games + K); the history crosses seasons,
the group mean (forwards or defence) uses strictly earlier dates. Opponent factor = the opponent's shrunk shots-against (or xG-against) rate
(W = 40, K = 20, reset each season, as the V5 ratings) divided by the league mean. Who plays = the dressed players of the game (from the feed's
roster); the goalie = the one who faced the team's first shot (known in practice before the game). No ice time is used (not stored).
Shortcuts: Poisson counts (no overdispersion), no home/away or ice-time effect, saves ignore the goalie's own skill. The calibration tables show the cost.
Shots on goal exclude empty-net shots (removed in the shots table). Baseline for every row = the prior season's constant rate for that position group.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import game_xg_logit as gx

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
CACHE = PROC / "player_games.parquet"
REPORTS = ROOT / "reports"
HISTORY_SEASONS = (2023, 2024, 2025)
TEST_SEASONS = (2024, 2025)
W_P, K_P = 40, 20          # player games
W_T, K_T = 40, 20          # team ratings, as V5
SHOT_KS = (1, 2, 3, 4)
SAVE_KS = (20, 22, 24, 26, 28, 30, 32)
BOOT = 2000
SEED = 42


# ---------------- data ----------------
def read_roster(path: Path) -> list[dict]:
    d = json.loads(path.read_text())
    return [{"game_id": str(d["id"]), "player": s["playerId"], "team": s["teamId"], "pos": s["positionCode"]} for s in d.get("rosterSpots", [])]


def build_player_games(seasons=HISTORY_SEASONS, raw=RAW, force=False) -> pd.DataFrame:
    """One row per dressed player per game: shots, goals, xG; for goalies shots_against, goals_against, starter. Cached (data/ is not in git)."""
    if CACHE.exists() and not force:
        return pd.read_parquet(CACHE)
    ids = sorted(int(p.stem) for p in Path(raw).glob("*.json") if int(p.stem) // 1000000 in seasons)
    ros = pd.DataFrame([r for i in ids for r in read_roster(Path(raw) / f"{i}.json")])
    shots = pd.read_parquet(PROC / "shots.parquet", columns=["shot_id", "game_id", "season", "game_date", "period", "game_seconds", "is_goal", "shooter_id",
                                                              "goalie_id", "shooting_team_id", "defending_team_id"])
    oos = pd.read_parquet(PROC / "predictions_oos.parquet", columns=["shot_id", "p_boost_cal"])
    shots = shots.merge(oos, on="shot_id", how="inner")
    shots = shots[shots["season"].isin(seasons)]
    sk = shots.groupby(["game_id", "shooter_id"]).agg(shots=("is_goal", "size"), goals=("is_goal", "sum"), xg=("p_boost_cal", "sum")).reset_index().rename(columns={"shooter_id": "player"})
    first = shots.sort_values(["game_id", "period", "game_seconds", "shot_id"]).groupby(["game_id", "defending_team_id"]).head(1)[["game_id", "defending_team_id", "goalie_id"]]
    first = first.rename(columns={"goalie_id": "starter_id"})
    gl = shots.groupby(["game_id", "goalie_id"]).agg(shots_against=("is_goal", "size"), goals_against=("is_goal", "sum")).reset_index().rename(columns={"goalie_id": "player"})
    pg = ros.merge(sk, on=["game_id", "player"], how="left").merge(gl, on=["game_id", "player"], how="left")
    pg[["shots", "goals", "xg"]] = pg[["shots", "goals", "xg"]].fillna(0.0)
    starters = first.rename(columns={"defending_team_id": "team", "starter_id": "player"}).assign(started=True)
    pg = pg.merge(starters, on=["game_id", "team", "player"], how="left")
    pg["started"] = pg["started"].fillna(False).astype(bool)
    dates = shots.drop_duplicates("game_id").set_index("game_id")[["season", "game_date"]]
    pg = pg.join(dates, on="game_id")
    pg = pg.dropna(subset=["game_date"])  # a game with no shots rows (none expected)
    pg["group"] = np.where(pg["pos"] == "D", "D", np.where(pg["pos"] == "G", "G", "F"))
    pg.to_parquet(CACHE, index=False)
    return pg


def team_games_from(pg: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Team-game table in the layout `add_ratings` reads, with xg_for / xg_against standing for shots or xG (set by the caller)."""
    sk = pg[pg["group"] != "G"].groupby(["game_id", "team"]).agg(shots=("shots", "sum"), xg=("xg", "sum")).reset_index()
    rows = []
    for side, opp in (("home", "away"), ("away", "home")):
        t = games[["game_id", "season", "game_date", f"{side}_id", f"{opp}_id"]].rename(columns={f"{side}_id": "team", f"{opp}_id": "opp"})
        rows.append(t)
    tg = pd.concat(rows, ignore_index=True)
    tg = tg.merge(sk.rename(columns={"shots": "shots_for", "xg": "xgf"}), on=["game_id", "team"], how="left")
    tg = tg.merge(sk.rename(columns={"team": "opp", "shots": "shots_against", "xg": "xga"}), on=["game_id", "opp"], how="left")
    return tg.dropna(subset=["shots_for", "shots_against"]).sort_values(["season", "game_date", "game_id"]).reset_index(drop=True)


def opponent_factors(tg: pd.DataFrame, kind: str) -> pd.DataFrame:
    """For each team-game: the opponent's shrunk (W, K) rate / league mean, from earlier games of the season. kind: 'shots' or 'xg'."""
    f, a = ("shots_for", "shots_against") if kind == "shots" else ("xgf", "xga")
    t = tg.rename(columns={f: "xg_for", a: "xg_against"})[["game_id", "season", "game_date", "team", "opp", "xg_for", "xg_against"]].copy()
    r = gx.add_ratings(t, W_T, K_T)
    r["lm"] = r["league_mean"]
    return r[["game_id", "team", "opp", "rate_for", "rate_against", "lm"]]


# ---------------- rates ----------------
def player_rates(pg: pd.DataFrame, col: str, W=W_P, K=K_P) -> pd.Series:
    """Shrunk rate of `col` per game BEFORE each row: last W earlier games of the player (all seasons in the table), K pseudo-games at the
    position-group mean over strictly earlier dates. Index = pg index."""
    d = pg.sort_values(["player", "game_date", "game_id"])
    prev = d.groupby("player")[col].shift(1)
    s = prev.groupby(d["player"]).rolling(W, min_periods=0).sum().reset_index(level=0, drop=True)
    n = prev.groupby(d["player"]).rolling(W, min_periods=0).count().reset_index(level=0, drop=True)
    day = d.groupby(["group", "game_date"])[col].agg(["sum", "size"]).sort_index()
    cum = day.groupby(level="group").cumsum() - day  # strictly earlier dates
    mean = (cum["sum"] / cum["size"]).reindex(pd.MultiIndex.from_frame(d[["group", "game_date"]])).to_numpy()
    out = (s.reindex(d.index).fillna(0.0).to_numpy() + K * np.nan_to_num(mean)) / (n.reindex(d.index).fillna(0.0).to_numpy() + K)
    return pd.Series(out, index=d.index).reindex(pg.index)


def skater_table(pg: pd.DataFrame, tg: pd.DataFrame, seasons=TEST_SEASONS) -> pd.DataFrame:
    """Predictions for every dressed skater-game of `seasons`."""
    sk = pg[pg["group"] != "G"].copy()
    sk["rate_shots"] = player_rates(sk, "shots")
    sk["rate_xg"] = player_rates(sk, "xg")
    for kind, col in (("shots", "f_shots"), ("xg", "f_xg")):
        of = opponent_factors(tg, kind)
        fac = (of["rate_against"] / of["lm"].where(of["lm"] > 0)).rename(col)
        of = of.assign(**{col: fac})
        # factor for a skater of team T = rating of the OPPONENT's defence: the row of tg where team == the skater's opponent
        look = of.set_index(["game_id", "team"])[col]
        sk = sk.join(tg[["game_id", "team", "opp"]].drop_duplicates(["game_id", "team"]).set_index(["game_id", "team"])["opp"], on=["game_id", "team"])
        sk[col] = look.reindex(pd.MultiIndex.from_frame(sk[["game_id", "opp"]])).to_numpy()
        sk[col] = sk[col].fillna(1.0)
        sk = sk.drop(columns=["opp"])
    sk = sk[sk["season"].isin(seasons)].copy()
    sk["lam_shots"] = sk["rate_shots"] * sk["f_shots"]
    sk["lam_goal"] = sk["rate_xg"] * sk["f_xg"]
    sk["p_goal"] = 1 - np.exp(-sk["lam_goal"])
    for k in SHOT_KS:
        sk[f"p_shots_{k}"] = poisson.sf(k - 1, sk["lam_shots"])
    return sk


def goalie_table(pg: pd.DataFrame, tg: pd.DataFrame, seasons=TEST_SEASONS) -> pd.DataFrame:
    """Predictions for every starting goalie-game of `seasons`: saves ~ Poisson(expected shots against x (1 - league goal rate))."""
    g = pg[(pg["group"] == "G") & pg["started"]].copy()
    g["saves"] = g["shots_against"].fillna(0) - g["goals_against"].fillna(0)
    t = tg.rename(columns={"shots_for": "xg_for", "shots_against": "xg_against"})[["game_id", "season", "game_date", "team", "opp", "xg_for", "xg_against"]]
    r = gx.add_ratings(t, W_T, K_T).set_index(["game_id", "team"])
    opp = r.reindex(pd.MultiIndex.from_frame(g.merge(tg[["game_id", "team", "opp"]].drop_duplicates(["game_id", "team"]), on=["game_id", "team"], how="left")[["game_id", "opp"]]))
    own = r.reindex(pd.MultiIndex.from_frame(g[["game_id", "team"]]))
    g["exp_shots"] = (own["rate_against"].to_numpy() + opp["rate_for"].to_numpy() - own["league_mean"].to_numpy())
    # league goal rate of earlier games: share of earlier shots that were goals (all earlier dates, honest seasons)
    day = pg[pg["group"] == "G"].groupby("game_date")[["shots_against", "goals_against"]].sum().sort_index().fillna(0)
    cum = day.cumsum() - day
    rate = (cum["goals_against"] / cum["shots_against"]).reindex(g["game_date"]).to_numpy()
    g["goal_rate"] = rate
    g = g[g["season"].isin(seasons) & (g["exp_shots"] > 5)].copy()  # drop a first day with no ratings yet
    g["lam_saves"] = g["exp_shots"] * (1 - g["goal_rate"])
    for k in SAVE_KS:
        g[f"p_saves_{k}"] = poisson.sf(k - 1, g["lam_saves"])
    return g


# ---------------- scoring ----------------
def cluster_gap(game_ids, per_row_gap, n=BOOT, seed=SEED):
    """Mean per-row log-loss gap (baseline minus model) with a 95% range from resampling GAMES (rows of one game are not independent)."""
    d = pd.DataFrame({"g": np.asarray(game_ids), "x": np.asarray(per_row_gap, float)}).groupby("g")["x"].agg(["sum", "size"])
    s, c = d["sum"].to_numpy(), d["size"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(n, len(s)))
    means = s[idx].sum(axis=1) / c[idx].sum(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(s.sum() / c.sum()), float(lo), float(hi)


def row_loss(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def score_prop(name, game_ids, y, p, base):
    y, p, base = np.asarray(y, float), np.asarray(p, float), np.asarray(base, float)
    gap, lo, hi = cluster_gap(game_ids, row_loss(y, base) - row_loss(y, p))
    slope = ev.calibration_slope(y, p) if 0 < y.sum() < len(y) else float("nan")
    return {"prop": name, "rows": int(len(y)), "mean_predicted": float(p.mean()), "actual_rate": float(y.mean()), "log_loss": float(row_loss(y, p).mean()),
            "baseline_log_loss": float(row_loss(y, base).mean()), "slope": slope, "gap_vs_constant": gap, "gap_low": lo, "gap_high": hi}


def baselines(table: pd.DataFrame, history: pd.DataFrame, ycol, by=None) -> np.ndarray:
    """Constant rate of the PRIOR season (per position group when `by` is given) for each row of `table` (its season - 1)."""
    out = np.full(len(table), np.nan)
    for s in table["season"].unique():
        prev = history[history["season"] == s - 1]
        m = table["season"].to_numpy() == s
        if by is None:
            out[m] = prev[ycol].mean()
        else:
            rate = prev.groupby(by)[ycol].mean()
            out[m] = table.loc[m, by].map(rate).to_numpy()
    return out


def scorecard(sk: pd.DataFrame, gl: pd.DataFrame, pg: pd.DataFrame) -> pd.DataFrame:
    rows = []
    skh = pg[pg["group"] != "G"]
    for k in SHOT_KS:
        h = skh.assign(y=(skh["shots"] >= k).astype(float))
        base = baselines(sk, h, "y", by="group")
        rows.append(score_prop(f"skater shots at least {k}", sk["game_id"], sk["shots"] >= k, sk[f"p_shots_{k}"], base))
    h = skh.assign(y=(skh["goals"] >= 1).astype(float))
    rows.append(score_prop("skater scores a goal", sk["game_id"], sk["goals"] >= 1, sk["p_goal"], baselines(sk, h, "y", by="group")))
    gh = pg[(pg["group"] == "G") & pg["started"]].copy()
    gh["saves"] = gh["shots_against"].fillna(0) - gh["goals_against"].fillna(0)
    for k in SAVE_KS:
        h = gh.assign(y=(gh["saves"] >= k).astype(float))
        rows.append(score_prop(f"goalie saves at least {k}", gl["game_id"], gl["saves"] >= k, gl[f"p_saves_{k}"], baselines(gl, h, "y")))
    return pd.DataFrame(rows)


def md(df):
    head = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False))


def report(sc: pd.DataFrame, sk: pd.DataFrame, gl: pd.DataFrame) -> str:
    sav = gl["saves"]
    return "\n".join(["# Player and goalie props, calibration only (W3-B3, D90 3b). No prop odds; information only.", "",
                      f"Walk-forward over 2024-25 and 2025-26: {len(sk):,} skater-games, {len(gl):,} starting goalie-games. Every rate uses earlier games only "
                      "(history from 2023-24). `gap_vs_constant` = baseline (prior season's rate for the position group) minus model log loss, positive = model better; "
                      "95% range from resampling games (2,000, seed 42). `slope` = calibration slope, 1 = calibrated.", "",
                      "## Scorecard", "", md(sc.round(4)), "",
                      "## Notes", "",
                      f"- Goalie saves: mean predicted {gl['lam_saves'].mean():.2f}, actual mean {sav.mean():.2f}; actual variance {sav.var(ddof=1):.1f} vs Poisson {gl['lam_saves'].mean():.1f}. "
                      "If the actual variance is larger, the 'at least' tails are too thin.",
                      "- Skaters: dressed players include those who played very little; the model has no ice time, so low-minute players are over-predicted. That is the biggest known miss.",
                      "- Poisson counts, no home effect, no goalie skill in the saves model, no ice time: all stated shortcuts. Nothing here touches a live file or a price.", ""])


def plots(sk, gl, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    panels = [("Skater 2+ shots", sk["shots"] >= 2, sk["p_shots_2"]), ("Skater scores", sk["goals"] >= 1, sk["p_goal"]),
              ("Goalie 24+ saves", gl["saves"] >= 24, gl["p_saves_24"]), ("Goalie 30+ saves", gl["saves"] >= 30, gl["p_saves_30"])]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.8))
    for ax, (title, y, p) in zip(axes, panels):
        d = pd.DataFrame({"p": np.asarray(p, float), "y": np.asarray(y, float)})
        d["bin"] = pd.qcut(d["p"].rank(method="first"), 10, labels=False)
        r = d.groupby("bin").agg(p=("p", "mean"), y=("y", "mean"))
        lim = (0, max(r["p"].max(), r["y"].max()) * 1.05)
        ax.plot(lim, lim, color="#999", lw=1)
        ax.plot(r["p"], r["y"], "o-", color="#1f77b4")
        ax.set_xlim(lim)
        ax.set_ylim(lim)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("predicted")
        ax.set_ylabel("actual")
    fig.suptitle("Props calibration, 2024-25 and 2025-26 walk-forward (10 equal-count bins)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    from build_games import OUT as GAMES_PATH
    pg = build_player_games()
    games = pd.read_parquet(GAMES_PATH)
    games = games[games["season"].isin(HISTORY_SEASONS)]
    tg = team_games_from(pg, games)
    sk, gl = skater_table(pg, tg), goalie_table(pg, tg)
    sc = scorecard(sk, gl, pg)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "props.md").write_text(report(sc, sk, gl))
    sc.to_csv(REPORTS / "props_table.csv", index=False)
    plots(sk, gl, REPORTS / "props_calibration.png")
    pd.set_option("display.width", 220)
    print(sc.round(4).to_string(index=False))
    from runs_log import log_run
    log_run("props_lab.py", {"W_P": W_P, "K_P": K_P, "W_T": W_T, "K_T": K_T}, {"goal_log_loss": float(sc.loc[sc["prop"] == "skater scores a goal", "log_loss"].iloc[0])})


if __name__ == "__main__":
    main()
