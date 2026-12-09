"""W3-B4 (D90 3c): in-game win-probability curves, post-game chart data and the goalie-pull optimizer. RESEARCH / DISPLAY ONLY.

  python src/ingame.py        fits on 2021-22 to 2025-26 play-by-play tables (data/processed/, from Engineer A's ingame_tables.py), writes reports/ingame_*.

Nothing here touches a prediction, a live prediction file or a price. The curves describe how games go; they are not a pre-game model.

1. Win curve: P(home wins | home goal lead, seconds left in regulation). Two candidates, both fitted on 2021-22 to 2024-25 and scored on 2025-26
   at every minute mark (0 to 59), ONE selection fixed before any score was seen: the one with the lower pooled log loss is used.
     "poisson": remaining goals ~ Poisson with each side's average goal rate for the minutes still to play (all goals, empty-net included),
                P(win) = P(lead + remaining home - remaining away > 0) + P(= 0) x home win rate of games tied after regulation.
     "table":   the observed home win rate for (minute mark, lead clipped to -4..+4), with a +1 win and +2 games smoothing toward 0.5.
   The final curve is refitted on all five seasons. In overtime (after second 3600) the chance is the home OT/shootout win rate until the goal.
2. Post-game chart data: `chart_data(goals, home_id, ...)` turns one game's goal rows into points (second, score, P(home wins)) at every goal
   (just before and just after) and every minute, plus the biggest swing. Only goals at or before a point's second are read for that point.
3. Goalie-pull optimizer: for a team trailing by 1, 2 or 3 with 10 minutes left, the pull time (seconds left, kept pulled to the end) that maximises
   expected points (2 for a regulation win, 1.5 for a tie after regulation, 0 for a loss; overtime coin flip). Rates: while the net is empty, the pulled
   team's goals for and against per second from Engineer A's empty-net spells (period 3, trailing, started in the last 10 minutes), time-weighted;
   normal play: each team's non-empty-net goal rate in the last 10 minutes. Sensitivity: the same with spells of 30 seconds or more only (the
   short ones include extra-attacker moments on a delayed penalty, which A warned about).
Limits: constant rates (no score-effects on style except through the average), no team strength, no penalties, no ice-time; the pulled rates come
from the (late) pulls teams really chose, so earlier pulls are extrapolation. A "goalie pulled" event does not exist in the feed (spells start at the
first play that SHOWS the empty net).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import skellam

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
REG = 3600
CLIP = 4
TRAIN, TEST = (2021, 2022, 2023, 2024), (2025,)
PULL_START = 600                       # seconds left when the optimizer starts
PULL_GRID = list(range(0, 601, 10))    # candidate pull times, seconds left (0 = never pull)
DEFICITS = (1, 2, 3)
PTS_WIN, PTS_TIE = 2.0, 1.5


# ---------------- fitting ----------------
def fit_rates(goals: pd.DataFrame, games: pd.DataFrame) -> dict:
    """Goals per game per side in each regulation minute (0..59), all goals, from `games` (game_id, home_id) only. Overtime goals are not in regulation."""
    g = goals[(goals["seconds_elapsed"] < REG) & goals["game_id"].isin(games["game_id"])].merge(games[["game_id", "home_id"]], on="game_id")
    m = (g["seconds_elapsed"] // 60).astype(int)
    home = g["team_id"] == g["home_id"]
    n = len(games)
    return {"home": (np.bincount(m[home], minlength=60) / n).tolist(), "away": (np.bincount(m[~home], minlength=60) / n).tolist()}


def fit_ot(sbm: pd.DataFrame) -> float:
    """Home win rate of games tied after regulation (minute mark 60 on the grid is the end of regulation)."""
    end = sbm[sbm["minute"] == 60]
    tied = end[end["home_goals"] == end["away_goals"]]
    return float(tied["home_win"].mean())


def fit_table(sbm: pd.DataFrame) -> pd.DataFrame:
    d = sbm[sbm["minute"] < 60].copy()
    d["lead"] = (d["home_goals"] - d["away_goals"]).clip(-CLIP, CLIP)
    t = d.groupby(["minute", "lead"])["home_win"].agg(wins="sum", games="size").reset_index()
    t["p_home"] = (t["wins"] + 1) / (t["games"] + 2)
    return t


def remaining_mean(rate: list, sec_left) -> np.ndarray:
    """Expected goals still to come for a side with per-minute `rate` when `sec_left` seconds of regulation remain (linear inside the minute)."""
    r = np.asarray(rate, float)
    tail = np.r_[np.cumsum(r[::-1])[::-1], 0.0]  # tail[m] = goals expected from minute m to the end
    s = np.clip(np.asarray(sec_left, float), 0, REG)
    elapsed = REG - s
    m = np.minimum((elapsed // 60).astype(int), 59)
    frac = elapsed / 60 - m
    return tail[m] - frac * r[m]


def win_prob(lead, sec_left, params) -> np.ndarray:
    """P(home wins) for a home goal `lead` with `sec_left` seconds of regulation left (poisson candidate)."""
    lead = np.asarray(lead, float)
    mh, ma = remaining_mean(params["rates"]["home"], sec_left), remaining_mean(params["rates"]["away"], sec_left)
    mh, ma = np.maximum(mh, 1e-12), np.maximum(ma, 1e-12)
    need = -lead  # home wins in regulation if (remaining home - remaining away) > -lead
    p_win = skellam.sf(need, mh, ma)
    p_tie = skellam.pmf(need, mh, ma)
    return p_win + p_tie * params["p_home_ot"]


def table_prob(lead, minute, table: pd.DataFrame) -> np.ndarray:
    key = table.set_index(["minute", "lead"])["p_home"]
    idx = pd.MultiIndex.from_arrays([np.asarray(minute, int), np.clip(np.asarray(lead, int), -CLIP, CLIP)])
    return key.reindex(idx).fillna(0.5).to_numpy()


def evaluate(sbm: pd.DataFrame, train_goals, train_games, test_ids, params_train, table_train) -> dict:
    test = sbm[sbm["game_id"].isin(test_ids) & (sbm["minute"] < 60)]
    lead = (test["home_goals"] - test["away_goals"]).to_numpy()
    y = test["home_win"].to_numpy(int)
    p_poisson = win_prob(lead, REG - test["minute"].to_numpy() * 60, params_train)
    p_table = table_prob(lead, test["minute"].to_numpy(), table_train)
    return {"rows": int(len(y)), "poisson": ev.log_loss(y, p_poisson), "table": ev.log_loss(y, p_table),
            "poisson_slope": ev.calibration_slope(y, p_poisson), "table_slope": ev.calibration_slope(y, p_table),
            "base": ev.log_loss(y, np.full(len(y), y.mean()))}


def fit_all(seasons, goals, sbm, games) -> dict:
    g = games[games["season"].isin(seasons)]
    return {"rates": fit_rates(goals, g), "p_home_ot": fit_ot(sbm[sbm["season"].isin(seasons)])}


# ---------------- post-game chart ----------------
def chart_data(goals: pd.DataFrame, home_id: int, final_home_win: bool, params: dict, method: str = "poisson", table: pd.DataFrame = None) -> dict:
    """One game's goal rows (columns period, seconds_elapsed, team_id, home_score, away_score) -> chart points.
    Each point reads only goals at or before its second. Regulation: a point every minute and one just before and just after every goal."""
    gl = goals.sort_values("seconds_elapsed").reset_index(drop=True)

    def p_at(sec, lead):
        if sec >= REG:
            return float(params["p_home_ot"])
        if method == "table":
            return float(table_prob([lead], [int(sec // 60)], table)[0])
        return float(win_prob([lead], REG - sec, params)[0])

    def score_before(sec):  # goals strictly before `sec`
        d = gl[gl["seconds_elapsed"] < sec]
        return (int(d["home_score"].iloc[-1]), int(d["away_score"].iloc[-1])) if len(d) else (0, 0)

    pts = [{"sec": s, "home": score_before(s)[0], "away": score_before(s)[1], "p_home": p_at(s, score_before(s)[0] - score_before(s)[1]), "event": None}
           for s in range(0, REG + 1, 60)]
    swings = []
    for _, r in gl.iterrows():
        s = int(r["seconds_elapsed"])
        before = score_before(s)
        after = (int(r["home_score"]), int(r["away_score"]))
        p0, p1 = p_at(s, before[0] - before[1]), p_at(s, after[0] - after[1])
        if s >= REG:  # an overtime goal ends the game
            p1 = 1.0 if after[0] > after[1] else 0.0
        side = "home" if int(r["team_id"]) == int(home_id) else "away"
        pts.append({"sec": s, "home": before[0], "away": before[1], "p_home": p0, "event": None})
        pts.append({"sec": s, "home": after[0], "away": after[1], "p_home": p1, "event": f"{side} goal"})
        swings.append({"sec": s, "side": side, "swing": abs(p1 - p0), "p_before": p0, "p_after": p1})
    pts = sorted(pts, key=lambda x: (x["sec"], x["event"] is not None))
    if len(gl) and gl["seconds_elapsed"].max() >= REG:  # drop minute marks after the overtime goal
        end = int(gl["seconds_elapsed"].max())
        pts = [p for p in pts if p["sec"] <= end]
    top = max(swings, key=lambda x: x["swing"]) if swings else None
    return {"points": pts, "biggest_swing": top, "final_home_win": bool(final_home_win), "method": method}


# ---------------- goalie pull ----------------
def pull_rates(spells: pd.DataFrame, goals: pd.DataFrame, games: pd.DataFrame, min_len: int = 0) -> dict:
    """Per-second rates. Empty-net: the pulled team's goals for / against while its net was empty (period 3, trailing, begun in the last 10 minutes).
    Normal: each team's non-empty-net goals per second over the last 10 minutes of regulation."""
    s = spells[(spells["period"] == 3) & (spells["pulled_diff"] < 0) & (spells["start_sec"] >= REG - PULL_START) & (spells["start_sec"] < REG)]
    s = s[(s["end_sec"] - s["start_sec"]) >= min_len]
    secs = float((s["end_sec"] - s["start_sec"]).sum())
    g = goals[(goals["seconds_elapsed"] >= REG - PULL_START) & (goals["seconds_elapsed"] < REG) & (goals["empty_net"] == 0) & goals["game_id"].isin(games["game_id"])]
    normal = len(g) / (2 * len(games) * PULL_START)
    return {"spells": int(len(s)), "empty_net_seconds": secs, "goals_for_per_sec": float(s["goals_for"].sum() / secs), "goals_against_per_sec": float(s["goals_against"].sum() / secs),
            "normal_per_sec": float(normal), "mean_len": float((s["end_sec"] - s["start_sec"]).mean())}


def normal_by_deficit(sbm: pd.DataFrame, goals: pd.DataFrame, games: pd.DataFrame, first=50, last=56) -> dict:
    """Version 2 (added after version 1 failed its reality check, said in the report): non-empty-net goal rate per second of the TRAILING and the LEADING
    team in minutes `first` to `last` (before pulls become common), by deficit 1, 2, 3+. Minute-level state: the score before the minute."""
    m = sbm[(sbm["minute"] >= first) & (sbm["minute"] <= last) & sbm["game_id"].isin(games["game_id"])].merge(games[["game_id", "home_id", "away_id"]], on="game_id")
    m["diff"] = m["home_goals"] - m["away_goals"]
    m = m[m["diff"] != 0].copy()
    m["trail_id"] = np.where(m["diff"] < 0, m["home_id"], m["away_id"])
    m["lead_id"] = np.where(m["diff"] < 0, m["away_id"], m["home_id"])
    m["d"] = m["diff"].abs().clip(upper=3)
    g = goals[(goals["empty_net"] == 0) & (goals["seconds_elapsed"] < REG)].copy()
    g["minute"] = g["seconds_elapsed"] // 60
    cnt = g.groupby(["game_id", "minute", "team_id"]).size()
    m["trail_goals"] = cnt.reindex(pd.MultiIndex.from_arrays([m["game_id"], m["minute"], m["trail_id"]])).fillna(0).to_numpy()
    m["lead_goals"] = cnt.reindex(pd.MultiIndex.from_arrays([m["game_id"], m["minute"], m["lead_id"]])).fillna(0).to_numpy()
    out = {}
    for d, x in m.groupby("d"):
        out[int(d)] = (float(x["trail_goals"].sum() / (60 * len(x))), float(x["lead_goals"].sum() / (60 * len(x))))
    return out


def pull_outcome(deficit: int, pull_at: int, rates: dict, start: int = PULL_START) -> dict:
    """Trailing by `deficit` with `start` seconds left; normal play until `pull_at` seconds left, then pulled to the end (pull_at = 0: never pull)."""
    normal_s, pulled_s = start - pull_at, pull_at
    nt, nl = rates.get("normal_by_deficit", {}).get(deficit, (rates["normal_per_sec"], rates["normal_per_sec"]))  # trailing team, leading team
    a = nt * normal_s + rates["goals_for_per_sec"] * pulled_s      # goals the trailing team scores
    b = nl * normal_s + rates["goals_against_per_sec"] * pulled_s  # goals it concedes
    a, b = max(a, 1e-12), max(b, 1e-12)  # skellam is undefined at a mean of exactly 0
    win = float(skellam.sf(deficit, a, b))
    tie = float(skellam.pmf(deficit, a, b))
    return {"deficit": deficit, "pull_at": pull_at, "p_win_reg": win, "p_tie": tie, "p_tie_or_win": win + tie, "exp_points": PTS_WIN * win + PTS_TIE * tie}


def pull_table(rates: dict) -> pd.DataFrame:
    return pd.DataFrame([pull_outcome(d, t, rates) for d in DEFICITS for t in PULL_GRID])


def best_pull(table: pd.DataFrame) -> pd.DataFrame:
    """Best pull time per deficit by expected points (ties: the later pull); gain over never pulling."""
    rows = []
    for d, g in table.groupby("deficit"):
        g = g.sort_values(["exp_points", "pull_at"], ascending=[False, True])
        b, never = g.iloc[0], g[g["pull_at"] == 0].iloc[0]
        rows.append({"deficit": d, "best_pull_at_sec_left": int(b["pull_at"]), "exp_points": b["exp_points"], "exp_points_never": never["exp_points"],
                     "gain": b["exp_points"] - never["exp_points"], "p_tie_or_win": b["p_tie_or_win"], "p_tie_or_win_never": never["p_tie_or_win"]})
    return pd.DataFrame(rows)


def real_pull_times(spells: pd.DataFrame) -> pd.DataFrame:
    """What teams really do: median seconds left when a trailing team's net went empty in period 3 (spells of 30 seconds or more)."""
    s = spells[(spells["period"] == 3) & (spells["pulled_diff"] < 0) & (spells["end_sec"] - spells["start_sec"] >= 30)].copy()
    s["left"] = REG - s["start_sec"]
    s["deficit"] = (-s["pulled_diff"]).clip(upper=3)
    return s.groupby("deficit")["left"].agg(["median", "size"]).reset_index().rename(columns={"median": "median_seconds_left", "size": "spells"})


def validate_pull(sbm: pd.DataFrame, rates: dict, median_left: dict) -> pd.DataFrame:
    """Does the rate model reproduce what really happens? Games where a side trailed by d at the 50-minute mark (10 minutes left): the real share that
    was tied or ahead at the end of regulation, against the model with (a) no pull and (b) a pull at the real median time for that deficit."""
    a = sbm[sbm["minute"] == 50][["game_id", "home_goals", "away_goals"]]
    b = sbm[sbm["minute"] == 60][["game_id", "home_goals", "away_goals"]].rename(columns={"home_goals": "h60", "away_goals": "a60"})
    m = a.merge(b, on="game_id")
    rows = []
    for d in DEFICITS:
        h = m[(m["away_goals"] - m["home_goals"]) == d]   # home trails by d
        w = m[(m["home_goals"] - m["away_goals"]) == d]   # away trails by d
        tied_or_won = np.r_[(h["h60"] >= h["a60"]).to_numpy(), (w["a60"] >= w["h60"]).to_numpy()]
        rows.append({"deficit": d, "games": int(len(tied_or_won)), "real_tie_or_win": float(tied_or_won.mean()),
                     "model_never_pull": pull_outcome(d, 0, rates)["p_tie_or_win"],
                     "model_pull_at_real_median": pull_outcome(d, int(median_left[d]), rates)["p_tie_or_win"]})
    return pd.DataFrame(rows)


# ---------------- report ----------------
def md(df):
    head = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False))


def load_tables():
    games = pd.read_parquet(PROC / "games.parquet")
    return (pd.read_parquet(PROC / "goals.parquet"), pd.read_parquet(PROC / "score_by_minute.parquet"),
            pd.read_parquet(PROC / "empty_net_spells.parquet"), games)


def make_plots(params, table, curve_table, best_all, sample, path_curve, path_pull, path_game):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.5))
    secs = np.arange(0, REG + 1, 30)
    for lead in range(-3, 4):
        ax.plot(secs / 60, win_prob(np.full(len(secs), lead), REG - secs, params), label=f"home {lead:+d}" if lead else "tied")
    ax.set_xlabel("minute of regulation")
    ax.set_ylabel("P(home wins)")
    ax.set_title("Win chance by goal lead and time (2021-22 to 2025-26)")
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(path_curve, dpi=130)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for d in DEFICITS:
        t = curve_table[curve_table["deficit"] == d]
        ax.plot(t["pull_at"] / 60, t["exp_points"], label=f"trailing by {d}")
        b = t.sort_values(["exp_points", "pull_at"], ascending=[False, True]).iloc[0]
        ax.plot([b["pull_at"] / 60], [b["exp_points"]], "ko")
    ax.set_xlabel("minutes left when the goalie is pulled (0 = never)")
    ax.set_ylabel("expected points from here (10 minutes left)")
    ax.set_title("Goalie pull: when? (dots = best by these rates)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path_pull, dpi=130)
    plt.close(fig)
    p = pd.DataFrame(sample["points"])
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.step(p["sec"] / 60, p["p_home"], where="post")
    ax.axhline(0.5, color="#999", lw=1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("minute")
    ax.set_ylabel("P(home wins)")
    ax.set_title("Sample post-game chart")
    fig.tight_layout()
    fig.savefig(path_game, dpi=130)
    plt.close(fig)


def main():
    goals, sbm, spells, games = load_tables()
    train_ids = games.loc[games["season"].isin(TRAIN), "game_id"]
    test_ids = games.loc[games["season"].isin(TEST), "game_id"]
    pt = fit_all(TRAIN, goals, sbm, games)
    tt = fit_table(sbm[sbm["season"].isin(TRAIN)])
    ev_row = evaluate(sbm, goals, games, test_ids, pt, tt)
    method = "poisson" if ev_row["poisson"] <= ev_row["table"] else "table"  # the rule fixed in the docstring
    params = fit_all(TRAIN + TEST, goals, sbm, games)
    params["method"] = method
    table = fit_table(sbm)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "ingame_win_curve_params.json").write_text(json.dumps(params))
    table.to_csv(REPORTS / "ingame_win_curve_table.csv", index=False)
    # checkpoints table: P(home wins) by lead and minute from the chosen method
    cps = pd.DataFrame([{"minute": m, **{f"lead {l:+d}": round(float(win_prob([l], REG - 60 * m, params)[0]), 4) for l in range(-3, 4)}} for m in (0, 10, 20, 30, 40, 50, 55, 59)])
    # sample post-game chart: the real 2025-26 game with the biggest swing in the first 5 test games would be cherry-picking: take the first test game with an OT goal
    g25 = goals[goals["game_id"].isin(test_ids)]
    ot_games = g25[g25["period"] == 4]["game_id"].drop_duplicates()
    gid = str(ot_games.iloc[0])
    row = games[games["game_id"] == gid].iloc[0]
    sample = chart_data(g25[g25["game_id"] == gid], int(row["home_id"]), bool(row["home_win"]), params, method, table)
    sample["game_id"] = gid
    (REPORTS / "ingame_sample_game.json").write_text(json.dumps(sample))
    # goalie pull
    r_all = pull_rates(spells, goals, games)
    r_30 = pull_rates(spells, goals, games, min_len=30)
    r1 = dict(r_all)  # version 1: one normal rate for both teams
    nb = normal_by_deficit(sbm, goals, games)
    r_all["normal_by_deficit"] = r_30["normal_by_deficit"] = nb  # version 2 (used)
    t1 = pull_table(r1)
    t_all, t_30 = pull_table(r_all), pull_table(r_30)
    b_all, b_30 = best_pull(t_all), best_pull(t_30)
    t_all.to_csv(REPORTS / "ingame_pull_table.csv", index=False)
    t_30.to_csv(REPORTS / "ingame_pull_table_30s.csv", index=False)
    real = real_pull_times(spells)
    med = dict(zip(real["deficit"], real["median_seconds_left"]))
    val, val1 = validate_pull(sbm, r_all, med), validate_pull(sbm, r1, med)
    b1 = best_pull(t1)
    make_plots(params, table, t_all, b_all, sample, REPORTS / "ingame_win_curve.png", REPORTS / "ingame_pull.png", REPORTS / "ingame_sample_game.png")
    rep = ["# In-game win curves and the goalie-pull optimizer (W3-B4, D90 3c). Display / research only.", "",
           f"## Win curve: choice on 2025-26 (fit 2021-22 to 2024-25), {ev_row['rows']:,} minute marks", "",
           md(pd.DataFrame([{"candidate": "poisson", "log_loss": round(ev_row["poisson"], 5), "slope": round(ev_row["poisson_slope"], 3)},
                            {"candidate": "table", "log_loss": round(ev_row["table"], 5), "slope": round(ev_row["table_slope"], 3)},
                            {"candidate": "constant (home win rate)", "log_loss": round(ev_row["base"], 5), "slope": ""}])), "",
           f"Rule fixed before the scores: lower log loss is used. **Used: {method}.** Final curve refitted on all five seasons. Home win rate of games tied after regulation: {params['p_home_ot']:.3f}.", "",
           "P(home wins) by minute and goal lead (the displayed curve):", "", md(cps), "",
           "## Goalie pull (rates from real empty-net spells)", "",
           f"Empty-net rates (per second, pulled team): all qualifying spells {r_all['spells']:,} ({r_all['empty_net_seconds']:.0f} s): goals for {r_all['goals_for_per_sec']:.5f}, goals against {r_all['goals_against_per_sec']:.5f}; "
           f"spells of 30 s or more {r_30['spells']:,}: for {r_30['goals_for_per_sec']:.5f}, against {r_30['goals_against_per_sec']:.5f}. Normal play (per team, last 10 minutes, no empty net): {r_all['normal_per_sec']:.5f}.", "",
           "Best pull time with 10 minutes left (kept pulled to the end), all spells:", "", md(b_all.round(4)), "",
           "Same, spells of 30 seconds or more only (sensitivity):", "", md(b_30.round(4)), "",
           "What teams really do (spells of 30 s or more):", "", md(real.round(1)), "",
           "**Reality check (trailing at the 50-minute mark; share tied or ahead at the end of regulation).** Version 1 (one normal goal rate for both teams) FAILED it: "
           "it under-predicted how often trailing teams tie (see the table below). Version 2 (used) only changes the normal-play rates to the trailing and the leading team's own "
           "rates by deficit, measured in minutes 50 to 56 (before pulls are common). Version 2 was built AFTER seeing version 1 fail; both are shown.", "",
           "Version 1:", "", md(val1.round(4)), "", "Version 2 (used):", "", md(val.round(4)), "", "Version 1 best pull times (for the record):", "", md(b1.round(4)), "",
           f"Normal rates by deficit (trailing, leading; goals per second): { {k: (round(v[0], 5), round(v[1], 5)) for k, v in nb.items()} }.", "",
           "## Limits", "", "Constant rates; no team strength, penalties or ice time; the pulled rates come from the pulls teams really chose (mostly under 3 minutes left), so a pull "
           "earlier than that is extrapolation; extra-attacker moments on a delayed penalty are inside the all-spells rates; a pulled team that regains the puck and then returns the goalie is "
           "treated as pulled to the end. Information only: not a model of any team's decision."]
    (REPORTS / "ingame.md").write_text("\n".join(rep) + "\n")
    pd.set_option("display.width", 200)
    print(ev_row, "used:", method)
    print(b_all.round(4).to_string(index=False))
    print(b_30.round(4).to_string(index=False))
    print(real.round(1).to_string(index=False))
    print(val1.round(4).to_string(index=False))
    print(val.round(4).to_string(index=False))
    print(r_all, r_30)
    from runs_log import log_run
    log_run("ingame.py", {"train": list(TRAIN), "test": list(TEST)}, {"poisson": ev_row["poisson"], "table": ev_row["table"], "method": method})


if __name__ == "__main__":
    main()
