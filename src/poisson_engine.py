"""W3-B3 (D90 3b): one Poisson engine for moneyline, puck line, totals and the overtime / shootout split. RESEARCH ONLY.

  python src/poisson_engine.py        walk-forward 2024-25 (fit 2023-24) and 2025-26 (fit 2024-25); writes reports/poisson_engine*.

It never replaces V5, never reads a live file and never reads a betting price. Information only: nothing here can be promoted.

Engine (settings fixed before any result was looked at):
  1. Regulation goals: home ~ Poisson(exp(a_home + b x log home_exp)), away ~ Poisson(exp(a_away + b x log away_exp)), where
     home_exp / away_exp are the V5 xG ratings (same W = 40, K = 20, earlier games only). Fitted on the single prior season.
     Regulation goals include empty-net goals (they are in the final score). A game that went to overtime or a shootout was tied
     after regulation: the loser's score counts for both sides.
  2. Overtime: P(tie after regulation) from independent Poisson is too low (real hockey has more ties). The diagonal of the joint
     score table is scaled by c = (overtime share of the prior season) / (mean raw tie chance of the prior season), the rest is scaled
     down to keep the sum at 1. The overtime winner: logistic regression of home win on logit(home share of regulation wins), fitted
     on the prior season's overtime and shootout games. Share of those games that ended in overtime (not a shootout): prior season.
  3. Moneyline = P(home ahead in regulation) + P(tie) x P(home wins the overtime/shootout).
     Puck line -1.5 = P(home margin >= 2), from the same table (overtime and shootout games have margin 1).
     Totals: regulation total, plus ONE goal for tied games that end in overtime (a shootout goal does not count toward totals).
Shortcuts: independent Poisson (no goal-pair dependence, no overdispersion); the calibration tables show where that costs us.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression, PoissonRegressor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
SEASONS = (2024, 2025)  # D59: 2024-25 and 2025-26
MAXG = 16               # goals per side in the score table (a side above 15 goals is below 1e-9)
LINES = (4.5, 5.5, 6.5, 7.5)
MAX_TIE = 0.6
CLIP = 1e-6


def regulation_goals(g: pd.DataFrame) -> pd.DataFrame:
    """Add reg_home / reg_away (and `ot`, `ended_ot`, `total_graded`). Same rule as game_poisson."""
    g = g.copy()
    extra = g["end_type"].isin(["OT", "SO"])
    g["reg_home"] = g["home_goals"] - (extra & g["home_win"]).astype(int)
    g["reg_away"] = g["away_goals"] - (extra & ~g["home_win"]).astype(int)
    assert (g.loc[extra, "reg_home"] == g.loc[extra, "reg_away"]).all(), "an OT/SO game was not tied in regulation"
    g["ot"] = extra
    g["ended_ot"] = g["end_type"] == "OT"
    g["total_graded"] = g["home_goals"] + g["away_goals"] - (g["end_type"] == "SO").astype(int)
    return g


def score_table(lam_h, lam_a):
    """(games, MAXG, MAXG) independent Poisson joint: [game, home goals, away goals]."""
    k = np.arange(MAXG)
    ph = poisson.pmf(k[None, :], np.asarray(lam_h)[:, None])
    pa = poisson.pmf(k[None, :], np.asarray(lam_a)[:, None])
    return ph[:, :, None] * pa[:, None, :]


def raw_tie(table):
    return np.einsum("gii->g", table)


def home_share(table):
    """P(home ahead) / (P(home ahead) + P(away ahead)), regulation, per game."""
    up = np.triu(np.ones((MAXG, MAXG)), 1)  # home goals < away goals
    away = (table * up).sum(axis=(1, 2))
    home = (table * up.T).sum(axis=(1, 2))
    return home / (home + away)


MIN_EXP = 0.5  # a V5 rating at or below this means "no earlier games yet" (first day of a season: league mean 0)


def fill_unrated(exp, fallback):
    """Games with no earlier game to build a rating from (first day of a season) get the fallback; returns (values, count replaced)."""
    exp = np.asarray(exp, float)
    bad = ~(exp > MIN_EXP)
    return np.where(bad, fallback, exp), int(bad.sum())


def fit(F: pd.DataFrame, games: pd.DataFrame) -> dict:
    """Engine parameters from the prior season's games only. F: home_exp / away_exp indexed by game_id; games: regulation_goals() rows."""
    h, a = F.loc[games["game_id"], "home_exp"].to_numpy(), F.loc[games["game_id"], "away_exp"].to_numpy()
    fb_h, fb_a = float(np.mean(h[h > MIN_EXP])), float(np.mean(a[a > MIN_EXP]))
    h, a = fill_unrated(h, fb_h)[0], fill_unrated(a, fb_a)[0]
    X = np.column_stack([np.r_[np.ones(len(h)), np.zeros(len(h))], np.log(np.r_[h, a])])
    y = np.r_[games["reg_home"].to_numpy(), games["reg_away"].to_numpy()]
    m = PoissonRegressor(alpha=0.0, max_iter=2000).fit(X, y)
    p = {"a_away": float(m.intercept_), "home_gap": float(m.coef_[0]), "b": float(m.coef_[1]), "fallback_home": fb_h, "fallback_away": fb_a}
    lam_h, lam_a = rates(h, a, p)
    t = score_table(lam_h, lam_a)
    ot = games["ot"].to_numpy()
    p["tie_scale"] = float(ot.mean() / raw_tie(t).mean())
    s = logit(np.clip(home_share(t), CLIP, 1 - CLIP))[ot]
    mo = LogisticRegression(C=np.inf, max_iter=2000).fit(s.reshape(-1, 1), games["home_win"].to_numpy()[ot].astype(int))
    p["ot_alpha"], p["ot_gamma"] = float(mo.intercept_[0]), float(mo.coef_[0][0])
    p["ot_home_rate"] = float(games["home_win"].to_numpy()[ot].mean())
    p["ended_ot_share"] = float(games["ended_ot"].to_numpy()[ot].mean())
    p["fit_games"], p["fit_ot_games"] = int(len(games)), int(ot.sum())
    return p


def rates(home_exp, away_exp, p):
    lam_h = np.exp(p["a_away"] + p["home_gap"] + p["b"] * np.log(home_exp))
    lam_a = np.exp(p["a_away"] + p["b"] * np.log(away_exp))
    return lam_h, lam_a


def price(home_exp, away_exp, p, lines=LINES) -> pd.DataFrame:
    """One row per game: every market from one joint table. Inputs are the V5 ratings only."""
    home_exp, away_exp = fill_unrated(home_exp, p["fallback_home"])[0], fill_unrated(away_exp, p["fallback_away"])[0]
    lam_h, lam_a = rates(home_exp, away_exp, p)
    return price_rates(lam_h, lam_a, p, lines)


def price_rates(lam_h, lam_a, p, lines=LINES) -> pd.DataFrame:
    """Every market from the two goal rates (and the fitted tie scale / OT parameters). Used by the live recorder: the rates fix P(over) for any line."""
    lam_h, lam_a = np.asarray(lam_h, float), np.asarray(lam_a, float)
    t = score_table(lam_h, lam_a)
    tie = raw_tie(t)
    target = np.minimum(p["tie_scale"] * tie, MAX_TIE)
    eye = np.eye(MAXG, dtype=bool)
    t = np.where(eye, t * (target / tie)[:, None, None], t * ((1 - target) / (1 - tie))[:, None, None])
    share = home_share(t)  # same ratio as before the rescale
    p_home_ot = expit(p["ot_alpha"] + p["ot_gamma"] * logit(np.clip(share, CLIP, 1 - CLIP)))
    ii, jj = np.indices((MAXG, MAXG))
    p_reg_home = (t * (ii > jj)).sum(axis=(1, 2))
    out = pd.DataFrame({"lam_home": lam_h, "lam_away": lam_a, "p_ot": target, "p_home_ot": p_home_ot,
                        "p_home_reg": p_reg_home, "p_home": p_reg_home + target * p_home_ot})
    out["p_home_m2"] = (t * (ii - jj >= 2)).sum(axis=(1, 2))   # home -1.5
    out["p_away_m2"] = (t * (jj - ii >= 2)).sum(axis=(1, 2))   # away -1.5
    tot = (ii + jj)
    s = p["ended_ot_share"]
    for line in lines:
        reg_over = (t * (~eye) * (tot > line)).sum(axis=(1, 2))
        tie_over = (t * eye * ((tot > line) * (1 - s) + (tot + 1 > line) * s)).sum(axis=(1, 2))
        out[f"p_over_{line}"] = reg_over + tie_over
    out["exp_total"] = (t * (~eye) * tot).sum(axis=(1, 2)) + (t * eye * (tot + s)).sum(axis=(1, 2))
    return out


# ---------------- walk-forward and scoring ----------------
def walk_forward(ctx, seasons=SEASONS) -> pd.DataFrame:
    """For each season S: fit on S-1 games only, price S. Needs a v5_walkforward Context (ratings F and games)."""
    import v5_fixes as fx
    games = regulation_goals(ctx.games)
    parts = []
    for s in seasons:
        fit_g, test = games[games["season"] == s - 1], games[games["season"] == s]
        assert fit_g["season"].max() < test["season"].min()
        p = fit(ctx.F, fit_g)
        t = price(ctx.F.loc[test["game_id"], "home_exp"], ctx.F.loc[test["game_id"], "away_exp"], p)
        t.index = test["game_id"].to_numpy()
        t["season"] = s
        t["v5_p_home"] = fx.walk_predict(ctx, s, ("home",)).reindex(t.index).to_numpy()
        t["base_home"] = ev.baseline_rate(fit_g["home_win"])
        t["base_ot"] = fit_g["ot"].mean()
        t["base_home_ot"] = p["ot_home_rate"]
        t["base_m2_home"] = ((fit_g["home_goals"] - fit_g["away_goals"]) >= 2).mean()
        t["base_m2_away"] = ((fit_g["away_goals"] - fit_g["home_goals"]) >= 2).mean()
        for line in LINES:
            t[f"base_over_{line}"] = (fit_g["total_graded"] > line).mean()
        for k, v in p.items():
            t[f"par_{k}"] = v
        parts.append(t.join(test.set_index("game_id")[["home_win", "home_goals", "away_goals", "ot", "ended_ot", "total_graded", "end_type"]]))
    return pd.concat(parts)


def reliability(y, p, bins=5):
    """Equal-count bins by prediction: rows (mean predicted, actual rate, n)."""
    d = pd.DataFrame({"p": np.asarray(p, float), "y": np.asarray(y, float)})
    d["bin"] = pd.qcut(d["p"].rank(method="first"), bins, labels=False)
    r = d.groupby("bin").agg(predicted=("p", "mean"), actual=("y", "mean"), n=("y", "size"))
    return r


def score_binary(name, y, p, base):
    y, p = np.asarray(y, int), np.asarray(p, float)
    base = np.asarray(base, float)
    row = {"market": name, "games": int(len(y)), "mean_predicted": float(p.mean()), "actual_rate": float(y.mean()),
           "log_loss": ev.log_loss(y, p), "baseline_log_loss": ev.log_loss(y, base), "brier": ev.brier(y, p)}
    row["slope"] = ev.calibration_slope(y, p) if 0 < y.sum() < len(y) else float("nan")
    gap, lo, hi = ev.bootstrap_gap(y, p, base)  # baseline minus model; positive = model better than the constant
    row.update(gap_vs_constant=gap, gap_low=lo, gap_high=hi)
    return row


def scorecard(t: pd.DataFrame) -> pd.DataFrame:
    rows = [score_binary("moneyline (engine)", t["home_win"], t["p_home"], t["base_home"]),
            score_binary("moneyline (V5)", t["home_win"], t["v5_p_home"], t["base_home"]),
            score_binary("goes to overtime", t["ot"], t["p_ot"], t["base_ot"])]
    ot = t[t["ot"]]
    rows.append(score_binary("home wins OT/SO (given OT)", ot["home_win"], ot["p_home_ot"], ot["base_home_ot"]))
    rows.append(score_binary("home -1.5", (t["home_goals"] - t["away_goals"]) >= 2, t["p_home_m2"], t["base_m2_home"]))
    rows.append(score_binary("away -1.5", (t["away_goals"] - t["home_goals"]) >= 2, t["p_away_m2"], t["base_m2_away"]))
    for line in LINES:
        rows.append(score_binary(f"total over {line}", t["total_graded"] > line, t[f"p_over_{line}"], t[f"base_over_{line}"]))
    return pd.DataFrame(rows)


def v5_vs_engine(t: pd.DataFrame):
    """Paired bootstrap 95% range of (V5 minus engine) log loss, moneyline. Positive = engine better. Information only."""
    return ev.bootstrap_gap(t["home_win"], t["p_home"], t["v5_p_home"])


def totals_check(t: pd.DataFrame) -> dict:
    """Does the engine get the average total and the spread right?"""
    y = t["total_graded"].to_numpy(float)
    # model variance of the total from the priced distribution is not stored; use the Poisson floor lam_h + lam_a for comparison
    floor = (t["lam_home"] + t["lam_away"]).to_numpy()
    return {"mean_pred_total": float(t["exp_total"].mean()), "mean_actual_total": float(y.mean()),
            "actual_variance_of_total": float(y.var(ddof=1)), "poisson_floor_variance": float(floor.mean())}


def md(df, index=False):
    d = df.reset_index() if index else df
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "---|" * len(d.columns) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in d.itertuples(index=False))


def report(t: pd.DataFrame, sc: pd.DataFrame, plot_path=None) -> str:
    gap, lo, hi = v5_vs_engine(t)
    tc = totals_check(t)
    pars = t.groupby("season")[[c for c in t.columns if c.startswith("par_")]].first().round(4)
    lines = ["# Poisson engine, walk-forward (W3-B3, D90 3b). RESEARCH ONLY: information, no promotion.", "",
             f"Seasons scored: 2024-25 and 2025-26, each fitted on the season before ({len(t)} games). Baselines are the prior season's rates "
             "(constant). `gap_vs_constant` = baseline log loss minus engine log loss (positive = better than the constant), with a 95% paired bootstrap "
             "range (2,000, seed 42). `slope` = calibration slope (1 = calibrated).", "",
             "## Scorecard", "", md(sc.round(4)), "",
             f"## Moneyline: engine vs V5 (information only)\n\nEngine minus V5 in log loss, paired bootstrap: gap (V5 minus engine) {gap:+.5f}, 95% range {lo:+.5f} to {hi:+.5f} "
             "(positive = engine better). The engine does not replace V5.", "",
             "## Totals", "", f"Mean predicted total {tc['mean_pred_total']:.3f} vs actual {tc['mean_actual_total']:.3f}. Variance of the actual total "
             f"{tc['actual_variance_of_total']:.2f}; a plain Poisson total has variance about {tc['poisson_floor_variance']:.2f}. "
             + ("The actual spread is SMALLER than Poisson: the engine's tails are too wide." if tc["actual_variance_of_total"] < tc["poisson_floor_variance"]
                else "The actual spread is larger than Poisson: the engine's tails are too thin.") + " See the over 4.5 and over 7.5 rows.", "",
             "## Fitted parameters per season (fit on the season before)", "", md(pars, index=True), "",
             "## Limits", "", "Independent Poisson goals (no overdispersion, no goal-pair dependence). Regulation goals include empty-net goals. No betting price is used or "
             "compared here; the comparison with the market's no-vig over probability waits for `live/market_totals.csv` (end of 2027-28, information only)."]
    return "\n".join(lines) + "\n"


def plots(t: pd.DataFrame, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    panels = [("Moneyline (engine)", t["home_win"], t["p_home"]), ("Goes to overtime", t["ot"], t["p_ot"]),
              ("Home -1.5", (t["home_goals"] - t["away_goals"]) >= 2, t["p_home_m2"]), ("Total over 5.5", t["total_graded"] > 5.5, t["p_over_5.5"])]
    fig, axes = plt.subplots(1, 4, figsize=(15, 3.8))
    for ax, (title, y, p) in zip(axes, panels):
        r = reliability(y, p, bins=8)
        ax.plot([0, 1], [0, 1], color="#999", lw=1)
        ax.plot(r["predicted"], r["actual"], "o-", color="#1f77b4")
        lo, hi = min(r["predicted"].min(), r["actual"].min()), max(r["predicted"].max(), r["actual"].max())
        ax.set_xlim(lo - 0.03, hi + 0.03)
        ax.set_ylim(lo - 0.03, hi + 0.03)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("predicted")
        ax.set_ylabel("actual")
    fig.suptitle("Poisson engine calibration, 2024-25 and 2025-26 walk-forward (8 equal-count bins)", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    import v5_walkforward as wf
    ctx = wf.load_context()
    t = walk_forward(ctx)
    sc = scorecard(t)
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "poisson_engine.md").write_text(report(t, sc))
    sc.to_csv(REPORTS / "poisson_engine_table.csv", index=False)
    plots(t, REPORTS / "poisson_engine_calibration.png")
    pd.set_option("display.width", 200)
    print(sc.round(4).to_string(index=False))
    gap, lo, hi = v5_vs_engine(t)
    print(f"\nengine vs V5 moneyline (V5 minus engine): {gap:+.5f}, 95% range {lo:+.5f} to {hi:+.5f}")
    from runs_log import log_run
    log_run("poisson_engine.py", {"seasons": list(SEASONS), "maxg": MAXG, "lines": list(LINES)},
            {"engine_log_loss": float(sc.iloc[0]["log_loss"]), "v5_log_loss": float(sc.iloc[1]["log_loss"]), "gap_v5_minus_engine": gap})


if __name__ == "__main__":
    main()
