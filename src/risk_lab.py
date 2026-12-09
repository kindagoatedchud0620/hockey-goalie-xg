"""W1-B3 (D79 I): risk lab. SIMULATED games only, seed 42. Nothing here touches the live files or the model.

  python src/risk_lab.py            full lab (10,000 bankroll paths per case), writes reports/risk_lab.*
  python src/risk_lab.py --quick    tiny smoke run, writes nothing

The world (D66 setup): each game's TRUE home-win probability is drawn by resampling the 2025-26 walk-forward predictions of the
frozen V5 recipe. A model is a calibrated partial-information model (signal = logit(truth) + noise, then a calibrated map), with the
noise solved so its true edge over the constant baseline is 0.005 or 0.01. Outcomes ~ Bernoulli(truth).
Prices (D79: "from the recorded market rows once there are at least 300, until then the market-free setup"). There are too few
recorded rows, so the market is SIMULATED too: its own calibrated partial-information signal (independent noise, edge MARKET_EDGE),
with an overround. When live/market.csv holds at least MIN_MARKET_ROWS rows, the overround is the median of the recorded rows instead.
Both numbers are assumptions, printed in the report. Odds files are read for that one number only; no model reads them.

Betting rule = D68: at most one bet per game, the side with the larger model EV, only if EV > 3%. A season is DAYS days of GAMES_PER_DAY
games (shortcut: real days vary from 1 to 16 games; fixed 7 keeps this simple). Every stake is a share of the bankroll at the START of
the day (all bets of a day are placed in the morning), so a day's growth factor does not depend on the bankroll and paths are cheap.
Sizing rules: Kelly 1/8, 1/4, 1/2 and full (uncapped), flat 1%, capped = quarter Kelly capped at 2% (the D68 rule), and simul_1/4 =
quarter of the DAY-LEVEL simultaneous Kelly (shortcut: second-order approximation, f_i = kelly_i / (1 + A) with A = sum of EV_i^2 / var_i;
exact for small stakes). A day's total stake is never above 100% of the bankroll. Risk of ruin = the bankroll ends any day below 50 from 100.
Per-bet Sharpe = mean / sd of profit per unit staked over the bets (as in market_grade), with a 95% bootstrap range (2,000 resamples).
Deflated Sharpe (Bailey and Lopez de Prado 2014): the number of trials N is read from the last "Total N" in docs/TRIES.md.
Shortcut: the variance of the trials' Sharpe ratios is unknown, so the null sampling variance 1/(T-1) is used (all trials have zero skill).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import market_grade as mg
import sim_study as ss

ROOT = Path(__file__).resolve().parent.parent
SEED = 42
PATHS, CHUNK = 10_000, 1_000
DAYS, GAMES_PER_DAY = 286, 7          # about 2,000 games, like the live test
EDGES = (0.005, 0.01)
MARKET_EDGE = 0.012                   # assumption: the market is a calibrated signal a little better than our best case
OVERROUND = 0.045                     # assumption until 300 recorded rows exist
MIN_MARKET_ROWS = 300
RUIN_LEVEL = 50.0
BOOT = 2000
EULER = 0.5772156649015329
FRACTIONS = {"kelly_1/8": 0.125, "kelly_1/4": 0.25, "kelly_1/2": 0.5, "kelly_full": 1.0}
RULES = tuple(FRACTIONS) + ("flat_1pct", "capped_1/4", "simul_1/4")


# ---------- prices ----------
def recorded_overround(live=mg.LIVE):
    """Median overround of the recorded median-book prices (1/home + 1/away - 1), or None while there are too few rows."""
    f = Path(live) / "market.csv"
    if not f.exists():
        return None
    m = pd.read_csv(f)
    m = m[(m["home_med_price"] > 1) & (m["away_med_price"] > 1)]
    if len(m) < MIN_MARKET_ROWS:
        return None
    return float((1 / m["home_med_price"] + 1 / m["away_med_price"] - 1).median())


def trial_count(path=ROOT / "docs" / "TRIES.md"):
    """The grand total in docs/TRIES.md: the last number written right after the word 'total' (e.g. 'Total **428 trials**').
    None if the file or such a line is missing: then no deflated Sharpe is shown (no silent default)."""
    import re
    path = Path(path)
    if not path.exists():
        return None
    found = re.findall(r"total\W{0,6}(\d+)", path.read_text(), flags=re.I)
    return int(found[-1]) if found else None


# ---------- one chunk of simulated seasons ----------
def make_bets(rng, pw, model_q, market_q, paths, margin):
    """Bets of `paths` simulated seasons. Arrays of shape (paths, DAYS, GAMES_PER_DAY)."""
    shape = (paths, DAYS, GAMES_PER_DAY)
    n = paths * DAYS * GAMES_PER_DAY
    idx, p, y = ss.draw(rng, pw, n)
    qm = np.clip(model_q(rng, idx, p), 0.01, 0.99)
    qk = np.clip(market_q(rng, idx, p), 0.07, 0.93)          # keeps every price above 1 even with the overround
    price_h, price_a = 1 / (qk * (1 + margin)), 1 / ((1 - qk) * (1 + margin))
    ev_h, ev_a = qm * price_h - 1, (1 - qm) * price_a - 1
    home = ev_h >= ev_a
    out = {"ev": np.where(home, ev_h, ev_a), "price": np.where(home, price_h, price_a),
           "pm": np.where(home, qm, 1 - qm), "won": np.where(home, y == 1, y == 0)}
    out = {k: v.reshape(shape) for k, v in out.items()}
    out["mask"] = out["ev"] > mg.MIN_EV
    return out


def play(b, rule):
    """Bankroll paths (paths, DAYS+1) for one sizing rule, from BANKROLL0."""
    k1 = np.where(b["mask"], b["ev"] / (b["price"] - 1), 0.0)        # single-bet Kelly share of the bankroll
    if rule in FRACTIONS:
        f = FRACTIONS[rule] * k1
    elif rule == "flat_1pct":
        f = np.where(b["mask"], 0.01, 0.0)
    elif rule == "capped_1/4":
        f = np.minimum(mg.KELLY_FRACTION * k1, mg.STAKE_CAP)
    elif rule == "simul_1/4":
        var = b["price"] ** 2 * b["pm"] * (1 - b["pm"])               # variance of the return of one unit staked
        A = np.where(b["mask"], b["ev"] ** 2 / var, 0.0).sum(axis=2, keepdims=True)
        f = mg.KELLY_FRACTION * k1 / (1 + A)
    else:
        raise ValueError(rule)
    f = f / np.maximum(f.sum(axis=2, keepdims=True), 1.0)             # a day never stakes more than the whole bankroll
    r = np.where(b["won"], b["price"] - 1, -1.0)
    growth = np.maximum(1 + (f * r).sum(axis=2), 0.0)                 # rounding must not push a wiped-out bankroll below zero
    return np.hstack([np.full((growth.shape[0], 1), mg.BANKROLL0), mg.BANKROLL0 * np.cumprod(growth, axis=1)])


def summarize(paths_by_rule):
    rows = []
    for rule, path in paths_by_rule.items():
        peak = np.maximum.accumulate(path, axis=1)
        dd = np.where(peak > 0, (peak - path) / peak, 0).max(axis=1) * 100
        final = path[:, -1]
        rows.append({"rule": rule, "median_final": float(np.median(final)), "p5_final": float(np.percentile(final, 5)),
                     "p95_final": float(np.percentile(final, 95)), "share_below_start": float((final < mg.BANKROLL0).mean()),
                     "risk_of_ruin": float((path.min(axis=1) < RUIN_LEVEL).mean()), "median_max_drawdown_pct": float(np.median(dd))})
    return pd.DataFrame(rows)


# ---------- Sharpe and deflated Sharpe ----------
def sharpe(r):
    r = np.asarray(r, float)
    return float(r.mean() / r.std(ddof=1)) if len(r) > 1 and r.std(ddof=1) > 0 else float("nan")


def sharpe_with_range(r, n=BOOT, seed=SEED):
    """Per-bet Sharpe and its 95% bootstrap range (resamples the bets)."""
    r = np.asarray(r, float)
    idx = np.random.default_rng(seed).integers(0, len(r), size=(n, len(r)))
    s = r[idx].mean(axis=1) / r[idx].std(axis=1, ddof=1)
    lo, hi = np.percentile(s, [2.5, 97.5])
    return sharpe(r), float(lo), float(hi)


def expected_max_sharpe(n_trials, var_sr):
    """Expected best Sharpe among n_trials trials of zero skill (Bailey and Lopez de Prado 2014, eq. 7)."""
    if n_trials <= 1:
        return 0.0
    return float(np.sqrt(var_sr) * ((1 - EULER) * norm.ppf(1 - 1 / n_trials) + EULER * norm.ppf(1 - 1 / (n_trials * np.e))))


def deflated_sharpe(r, n_trials):
    """Chance the true Sharpe is above zero after n_trials tries (shortcut variance 1/(T-1), see the docstring). Returns (dsr, sr0)."""
    r = np.asarray(r, float)
    T, sr = len(r), sharpe(r)
    sr0 = expected_max_sharpe(n_trials, 1 / (T - 1))
    den = np.sqrt(1 - skew(r) * sr + (kurtosis(r, fisher=False) - 1) / 4 * sr ** 2)
    return float(norm.cdf((sr - sr0) * np.sqrt(T - 1) / den)), sr0


# ---------- the lab ----------
def run(pw, paths=PATHS, market_edge=MARKET_EDGE, edges=EDGES, margin=OVERROUND, log=print):
    sg_mk, ab_mk = ss.calibrated_for_edge(pw, market_edge)
    market_q = ss.q_calibrated(sg_mk, ab_mk)
    tables, fans, sharpes = [], {}, {}
    for ei, edge in enumerate(edges):
        sg, ab = ss.calibrated_for_edge(pw, edge)
        model_q = ss.q_calibrated(sg, ab)
        acc = {r: [] for r in RULES}
        sr_bets, n_bets = None, []
        for c, start in enumerate(range(0, paths, CHUNK)):
            m = min(CHUNK, paths - start)
            b = make_bets(np.random.default_rng([SEED, ei, c]), pw, model_q, market_q, m, margin)
            for r in RULES:
                acc[r].append(play(b, r))
            n_bets.append(b["mask"].sum(axis=(1, 2)))
            if c == 0:   # per-bet profit of the first simulated season of this case
                won, price, mask = b["won"][0], b["price"][0], b["mask"][0]
                sr_bets = np.where(won, price - 1, -1.0)[mask]
        full = {r: np.vstack(v) for r, v in acc.items()}
        t = summarize(full)
        t.insert(0, "model_edge", edge)
        t["mean_bets"] = float(np.concatenate(n_bets).mean())
        tables.append(t)
        fans[edge] = np.percentile(full["capped_1/4"], [5, 25, 50, 75, 95], axis=0)
        sharpes[edge] = {"bets": len(sr_bets), "range": sharpe_with_range(sr_bets), "returns": sr_bets}
        log(f"  edge {edge}: model noise {sg:.3f}, true slope check skipped (calibrated by construction), {t['mean_bets'].iloc[0]:.0f} bets a season")
    return {"table": pd.concat(tables, ignore_index=True), "fans": fans, "sharpe": sharpes, "market_edge": market_edge, "margin": margin,
            "paths": paths}


def report(res, tries, margin_source):
    t = res["table"]
    L = ["# Risk lab (D79 I). SIMULATED games only. PROGRESS ONLY: nothing here is a result about the live model.", "",
         f"Seed {SEED}. {res['paths']:,} simulated seasons per case, {DAYS} days of {GAMES_PER_DAY} games (about {DAYS * GAMES_PER_DAY:,} games). "
         f"Bankroll starts at {mg.BANKROLL0:.0f}. Bets as D68: EV above {mg.MIN_EV:.0%}, one side per game. Ruin = ends a day below {RUIN_LEVEL:.0f}.",
         f"The true win chances are the 2025-26 walk-forward predictions, resampled. The model is a calibrated partial-information model "
         f"with a true edge of 0.005 or 0.01 (log loss over the constant baseline; a perfect model has 0.017). The market is simulated: "
         f"a calibrated signal with edge {res['market_edge']} and an overround of {res['margin']:.1%} ({margin_source}).",
         "If the market is better than the model, no sizing rule makes money: this lab shows how fast each rule loses, not a plan to win.", ""]
    for edge in EDGES:
        s = t[t["model_edge"] == edge]
        L += [f"## Model edge {edge} ({s['mean_bets'].iloc[0]:.0f} bets a season)", "",
              "| rule | median final | 5% to 95% of final | ended below 100 | risk of ruin | median max drawdown |", "|---|---|---|---|---|---|"]
        for r in s.itertuples():
            L.append(f"| {r.rule} | {r.median_final:.1f} | {r.p5_final:.1f} to {r.p95_final:.1f} | {r.share_below_start:.0%} | "
                     f"{r.risk_of_ruin:.1%} | {r.median_max_drawdown_pct:.0f}% |")
        L.append("")
    L += ["## Sharpe (per bet) and deflated Sharpe, on ONE simulated season of each case (capped rule bets)", ""]
    for edge, s in res["sharpe"].items():
        sr, lo, hi = s["range"]
        line = f"- edge {edge}: {s['bets']} bets, Sharpe {sr:+.3f}, 95% bootstrap range {lo:+.3f} to {hi:+.3f}."
        if tries is None:
            line += " Deflated Sharpe not computed: docs/TRIES.md has no total yet."
        else:
            dsr, sr0 = deflated_sharpe(s["returns"], tries)
            line += f" After {tries} tries (best Sharpe expected from luck alone {sr0:+.3f}): deflated Sharpe {dsr:.2f} (chance the true Sharpe is above 0)."
        L.append(line)
    L += ["", "Shortcuts: fixed 7 games a day; ruin checked at day ends; simultaneous Kelly is a second-order approximation; the deflated "
              "Sharpe uses the null variance 1/(T-1) for the trials' Sharpe ratios; the market and its overround are assumed (see top)."]
    return "\n".join(L) + "\n"


def plots(res, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = res["table"]
    fig, ax = plt.subplots(figsize=(7, 4))
    for edge, c in zip(EDGES, ("#4c78a8", "#e45756")):
        s = t[t["model_edge"] == edge].set_index("rule").loc[list(RULES)]
        ax.plot(range(len(RULES)), s["risk_of_ruin"] * 100, "o-", color=c, label=f"model edge {edge}")
    ax.set_xticks(range(len(RULES)), RULES, rotation=30, ha="right")
    ax.set(ylabel="risk of ruin, % of seasons", title="Risk of ruin by sizing rule (simulated games)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out / "risk_ruin.png", dpi=110)
    plt.close(fig)
    fig, axs = plt.subplots(1, len(EDGES), figsize=(9, 3.6), sharey=True)
    for ax, edge in zip(np.atleast_1d(axs), EDGES):
        f = res["fans"][edge]
        d = np.arange(f.shape[1])
        ax.fill_between(d, f[0], f[4], alpha=0.2, color="#4c78a8", label="5% to 95%")
        ax.fill_between(d, f[1], f[3], alpha=0.35, color="#4c78a8", label="25% to 75%")
        ax.plot(d, f[2], color="#1f3b5c", label="median")
        ax.axhline(mg.BANKROLL0, color="grey", lw=0.8)
        ax.set(title=f"capped quarter Kelly, model edge {edge}", xlabel="day")
    np.atleast_1d(axs)[0].set_ylabel("bankroll (start 100)")
    np.atleast_1d(axs)[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "risk_fan.png", dpi=110)
    plt.close(fig)


def main():
    quick = "--quick" in sys.argv
    pw = ss.load_pool()
    overround = recorded_overround()
    margin, source = (overround, "median of the recorded rows") if overround is not None else (OVERROUND, "assumed: fewer than 300 recorded rows")
    res = run(pw, paths=300 if quick else PATHS, margin=margin)
    text = report(res, trial_count(), source)
    print(text)
    if not quick:
        out = ROOT / "reports"
        out.mkdir(exist_ok=True)
        (out / "risk_lab.md").write_text(text)
        res["table"].to_csv(out / "risk_lab_table.csv", index=False)
        plots(res, out)
        print("wrote reports/risk_lab.md, risk_lab_table.csv, risk_ruin.png, risk_fan.png")
    return res


if __name__ == "__main__":
    main()
