"""V6-C1 (D65): "is the edge real?" simulation study. One command, seed 42.

  python src/sim_study.py            full study (2,000 simulations per cell)
  python src/sim_study.py --quick    tiny version for a smoke test (writes nothing to reports/)

A known true world: each game's TRUE home-win probability is drawn by resampling (with replacement) the 2025-26 walk-forward
predictions of the frozen V5 recipe (the realistic spread). Outcomes y ~ Bernoulli(true p). A model is built on top of the
truth, and scored exactly as in the real tests, with game_eval.py: D51.1 = log loss below the baseline AND the 95% bootstrap
range of the gap above 0; D51.2 = calibration slope in [0.8, 1.2]. Baseline = a constant equal to the true mean home-win rate.
Only the 2025-26 prediction spread is taken from real data; no real outcome is used. Nothing here touches the live model.
Q1 power | Q2 slope check | Q3 too many tries. Results are information only: no rule of V4 or V5 changes (D65).
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
from run_games import choose

ROOT = Path(__file__).resolve().parent.parent
SEED = 42
NSIM = 2000
BOOT = 500                       # bootstrap resamples inside each simulation (game_eval default is 2000; cut for time)
NS = (700, 2000, 2624)
Q3_NS = (1312, 2624)
TARGETS = (0.005, 0.01, 0.02)
SLOPE_BAND = (0.8, 1.2)
D52_GAIN = 0.002
HERMITE = np.polynomial.hermite.hermgauss(80)


# ---------- the true world and the models built on it ----------
def ce(p, q):
    """Expected log loss of forecast q when the truth is p, per game."""
    q = np.clip(q, ev.EPS, 1 - ev.EPS)
    return -(p * np.log(q) + (1 - p) * np.log1p(-q))


def edge(pw, q):
    """True expected edge of forecast q over the constant true-mean baseline (log loss, higher = better)."""
    return float(ce(pw, np.full_like(pw, pw.mean())).mean() - ce(pw, q).mean())


def stretch(pool, c):
    m = logit(pool.mean())
    return expit(m + c * (logit(pool) - m))


def shrink(pw, s):
    m = logit(pw.mean())
    return expit(m + s * (logit(pw) - m))


def noise_cost(pw, sigma):
    """Expected log loss of truth + N(0, sigma) noise on the logit scale (Gauss-Hermite over the noise, mean over games)."""
    x, w = HERMITE
    z = np.sqrt(2) * x
    L = logit(pw)[:, None] + sigma * z[None, :]
    return float((ce(pw[:, None], expit(L)) * (w / np.sqrt(np.pi))[None, :]).sum(axis=1).mean())


def zero_edge_sigma(pw):
    """Noise size at which truth + noise has EXACTLY the baseline's expected log loss (zero true edge)."""
    base = float(ce(pw, np.full_like(pw, pw.mean())).mean())
    return brentq(lambda s: noise_cost(pw, s) - base, 1e-6, 5.0)


def noise_for_edge(pw, target):
    """Noise size at which truth + noise has the given true edge (0 noise = the truth, zero_edge_sigma = no edge)."""
    base = float(ce(pw, np.full_like(pw, pw.mean())).mean())
    return brentq(lambda sg: base - noise_cost(pw, sg) - target, 1e-9, zero_edge_sigma(pw))


BIG = 400_000  # size of the large independent samples (calibration map and true slopes)


def logistic_fit(x, y, iters=50):
    """y ~ logistic(a + b x), unpenalised Newton. Returns (a, b)."""
    X = np.column_stack([np.ones_like(x), x])
    beta = np.array([float(logit(y.mean())), 0.0])  # start from "no information": safe when the signal is mostly noise
    for _ in range(iters):
        q = expit(X @ beta)
        step = np.linalg.solve(X.T @ (X * (q * (1 - q))[:, None]), X.T @ (y - q))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(beta[0]), float(beta[1])


def calibrated_map(pw, sigma):
    """Calibrated partial information: signal = logit(truth) + N(0, sigma); model = logistic fit of y on the signal, fitted on
    ONE large independent simulated sample (BIG games, its own fixed seed, same draws for every sigma). Returns (a, b)."""
    rng = np.random.default_rng([SEED, 777])
    idx, p, y = draw(rng, pw, BIG)
    return logistic_fit(logit(p) + sigma * rng.standard_normal(BIG), y)


def calibrated_edge(pw, sigma):
    """True expected edge of the calibrated model (exact expectation over the games and the signal noise)."""
    a, b = calibrated_map(pw, sigma)
    x, w = HERMITE
    z = np.sqrt(2) * x
    q = expit(a + b * (logit(pw)[:, None] + sigma * z[None, :]))
    cost = float((ce(pw[:, None], q) * (w / np.sqrt(np.pi))[None, :]).sum(axis=1).mean())
    return float(ce(pw, np.full_like(pw, pw.mean())).mean() - cost)


def calibrated_for_edge(pw, target):
    sg = brentq(lambda g: calibrated_edge(pw, g) - target, 1e-4, 3.0, xtol=1e-5)
    return sg, calibrated_map(pw, sg)


def q_calibrated(sigma, ab):
    a, b = ab
    return lambda rng, idx, p: expit(a + b * (logit(p) + sigma * rng.standard_normal(len(p))))


def true_slope(pw, make_q):
    """True calibration slope of a model: measured on one large independent simulated sample (BIG games, own fixed seed)."""
    rng = np.random.default_rng([SEED, 888])
    idx, p, y = draw(rng, pw, BIG)
    return ev.calibration_slope(y, make_q(rng, idx, p))


def stretch_for_edge(pool, target):
    return brentq(lambda c: edge(stretch(pool, c), stretch(pool, c)) - target, 1.0, 4.0)


def shrink_for_edge(pw, target):
    return brentq(lambda s: edge(pw, shrink(pw, s)) - target, 1e-6, 1.0)


# ---------- one simulated season of games ----------
def draw(rng, pw, n):
    idx = rng.integers(0, len(pw), n)
    p = pw[idx]
    return idx, p, (rng.random(n) < p).astype(int)


def simulate_power(rng, pw, n, nsim, make_q, boot=True):
    """make_q(rng, idx, p) -> model probabilities. Returns arrays over simulations."""
    b = np.full(n, pw.mean())
    out = {k: np.empty(nsim) for k in ("ll_model", "ll_base", "gap_low", "slope")}
    for i in range(nsim):
        idx, p, y = draw(rng, pw, n)
        q = make_q(rng, idx, p)
        lo = ev.bootstrap_gap(y, q, b, n=BOOT, seed=SEED)[1] if boot else np.nan
        out["ll_model"][i], out["ll_base"][i], out["gap_low"][i], out["slope"][i] = ev.log_loss(y, q), ev.log_loss(y, b), lo, ev.calibration_slope(y, q)
    d51_1 = (out["ll_model"] < out["ll_base"]) & (out["gap_low"] > 0) if boot else np.zeros(nsim, bool)
    d51_2 = (out["slope"] >= SLOPE_BAND[0]) & (out["slope"] <= SLOPE_BAND[1])
    return d51_1, d51_2, out["slope"]


def rate(x):
    r = float(np.mean(x))
    return r, float(np.sqrt(max(r * (1 - r), 1e-12) / len(x)))


def q_fixed(qpool):
    return lambda rng, idx, p: qpool[idx]


def q_noise(sigma):
    return lambda rng, idx, p: expit(logit(p) + sigma * rng.standard_normal(len(p)))


# ---------- Q3: selection among candidates with no real difference ----------
def simulate_selection(rng, pw, n, nsim, sigma, k, rule):
    """k candidates = truth + independent logit noise of the same size (so the same expected log loss). Returns the chosen
    candidate's measured log loss minus its true expected log loss on those games, per simulation, and a flag 'something was picked'."""
    diff, picked, kept_any = np.empty(nsim), np.empty(nsim, bool), np.empty(nsim, bool)
    for i in range(nsim):
        idx, p, y = draw(rng, pw, n)
        qs = [expit(logit(p) + sigma * rng.standard_normal(n)) for _ in range(k)]
        ll = [ev.log_loss(y, q) for q in qs]
        if rule == "D52":  # V4: candidate 0 is the simplest rung
            pick, _ = choose(ll, list(range(k)), D52_GAIN)
            kept_any[i] = pick > 0
        else:  # V5 keep rule: candidate 0 is the plain model, 1..k-1 are fixes
            sl = [abs(ev.calibration_slope(y, q) - 1) for q in qs]
            kept = [j for j in range(1, k) if ll[j] < ll[0] and sl[j] < sl[0]]
            kept_any[i] = bool(kept)
            pick = min(kept, key=lambda j: ll[j]) if kept else 0  # several kept: best single (the combination is not simulated)
        picked[i] = pick > 0
        diff[i] = ll[pick] - float(ce(p, qs[pick]).mean())
    return diff, picked, kept_any


def pct_se(x, q, rng, reps=200):
    return float(np.std([np.percentile(rng.choice(x, len(x)), q) for _ in range(reps)]))


# ---------- the study ----------
def run(pool, nsim=NSIM, ns=NS, q3_ns=Q3_NS, log=print):
    cid = iter(range(10_000))
    rng_for = lambda: np.random.default_rng([SEED, next(cid)])
    res = {"info": {}, "q1": [], "q2": [], "q3": []}
    pw = pool
    sig0 = zero_edge_sigma(pw)
    full = edge(pw, pw)
    c20 = stretch_for_edge(pool, 0.02)
    res["info"] = dict(true_mean=float(pw.mean()), spread_sd=float(pw.std()), full_truth_edge=full, zero_edge_sigma=sig0, stretch_for_0_02=c20,
                       shrink={t: shrink_for_edge(pw, t) for t in TARGETS if t < full}, nsim=nsim, boot=BOOT)
    log(f"World: {len(pool)} resampled probabilities, mean {pw.mean():.4f}, sd {pw.std():.4f}. A perfect model's true edge over the baseline is {full:.5f}.")
    log(f"Zero-edge noise (logit sd) = {sig0:.4f}. Stretch factor for a true edge of 0.02: {c20:.4f}.")

    # Q1 power. Cases: (label, world, q builder, true edge, main curve?, new case?)
    cases = [("edge 0 (truth + noise)", pw, q_noise(sig0), 0.0, True, False)]
    for t in TARGETS[:2]:
        sg = noise_for_edge(pw, t)
        cases.append((f"edge {t}, + noise, overconfident (sd {sg:.3f})", pw, q_noise(sg), t, False, False))
    for t in TARGETS[:2]:
        s_ = shrink_for_edge(pw, t)
        cases.append((f"edge {t}, truth shrunk (s={s_:.3f}), best case", pw, q_fixed(shrink(pw, s_)), t, False, False))
    cases.append((f"edge {full:.4f} (truth itself)", pw, q_fixed(pw), full, True, False))
    pw20 = stretch(pool, c20)
    cases.append(("edge 0.02 (world stretched, model = its truth)", pw20, q_fixed(pw20), 0.02, True, False))
    for t in TARGETS[:2]:  # the main case (D66): calibrated partial information
        sg, ab = calibrated_for_edge(pw, t)
        res["info"].setdefault("calibrated", {})[t] = dict(sigma=sg, a=ab[0], b=ab[1])
        cases.append((f"edge {t}, calibrated partial information (sd {sg:.3f})", pw, q_calibrated(sg, ab), t, True, True))
    k_new = 0
    for name, world, qf, t, main, new in cases:
        ts = true_slope(world, qf)
        if "overconfident" in name:
            name = name.replace("overconfident", f"overconfident (true slope {ts:.2f})")
        for n in ns:
            if new:
                rg, k_new = np.random.default_rng([SEED, 5000 + k_new]), k_new + 1
            else:
                rg = rng_for()
            d1, d2, sl = simulate_power(rg, world, n, nsim, qf)
            (r1, e1), (r2, e2), (rb, eb) = rate(d1), rate(d2), rate(d1 & d2)
            res["q1"].append(dict(case=name, true_edge=t, n=n, true_slope=ts, main=main, d51_1=r1, se1=e1, d51_2=r2, se2=e2, both=rb, seb=eb))
            log(f"Q1 {name:66s} true slope {ts:5.2f} n={n:5d}: D51.1 {r1:.3f}±{e1:.3f}  D51.2 {r2:.3f}±{e2:.3f}  both {rb:.3f}±{eb:.3f}")

    # Q2 slope
    for name, qpool in (("perfect model (true slope 1)", pw), ("overconfident (true slope 0.75)", expit(logit(pw) / 0.75))):
        for n in ns:
            _, d2, sl = simulate_power(rng_for(), pw, n, nsim, q_fixed(qpool), boot=False)
            r2, e2 = rate(d2)
            res["q2"].append(dict(model=name, n=n, d51_2=r2, se=e2, slope_q=np.percentile(sl, [2.5, 50, 97.5]), slopes=sl))
            log(f"Q2 {name:34s} n={n:5d}: D51.2 pass {r2:.3f}±{e2:.3f}  slope 2.5/50/97.5% = {np.percentile(sl, 2.5):.3f} / {np.percentile(sl, 50):.3f} / {np.percentile(sl, 97.5):.3f}")

    # Q3 too many tries
    for label, k, rule in (("V4: 3 candidates, D52 rule", 3, "D52"), ("V5: plain + 4 fixes, keep rule", 5, "V5")):
        for n in q3_ns:
            rg = rng_for()
            diff, picked, kept_any = simulate_selection(rg, pw, n, nsim, sig0, k, rule)
            m, se = float(diff.mean()), float(diff.std() / np.sqrt(nsim))
            p05, pse = float(np.percentile(diff, 5)), pct_se(diff, 5, rg)
            rk, ek = rate(kept_any)
            res["q3"].append(dict(label=label, n=n, mean=m, se=se, p05=p05, p05_se=pse, rate=rk, rate_se=ek, diff=diff))
            log(f"Q3 {label:34s} n={n:5d}: measured - true log loss: mean {m:+.5f}±{se:.5f}, 5th pct {p05:+.5f}±{pse:.5f}; "
                f"something other than the first/plain chosen in {rk:.3f}±{ek:.3f} of sims")
    return res


# ---------- report ----------
def report(res):
    i = res["info"]
    L = ["# V6-C1: is the edge real? A simulation study (D65)", "",
         f"One script (`src/sim_study.py`), seed {SEED}, {i['nsim']:,} simulations per cell, bootstrap {i['boot']} resamples inside each simulation "
         "(the real tests use 2,000). Every cell reports its Monte Carlo error (the ± is one standard error).", "",
         "**World.** True home-win probability per game = resampled 2025-26 walk-forward predictions of the frozen V5 recipe "
         f"(mean {i['true_mean']:.4f}, sd {i['spread_sd']:.4f}). Outcomes are drawn from the truth. Baseline = a constant equal to the true mean. "
         f"A perfect model's true edge over this baseline is only **{i['full_truth_edge']:.4f}** in log loss. "
         "Scored with `game_eval.py`; D51.1 = log loss below baseline and the 95% bootstrap range of the gap above 0; D51.2 = slope in [0.8, 1.2].", "",
         "## Q1. Power: how often does a model with a true edge pass D51?", "",
         "Edges 0.005 and 0.01, three ways. (a) **Calibrated partial information (the main case, D66)**: signal = logit(truth) + N(0, sigma); the model is the logistic fit of the outcome on the signal, fitted once on a large independent simulated sample (400,000 games, own fixed seed); sigma is solved so the model's true edge hits the target. Its true slope is about 1. "
         "(b) **Edge + noise, overconfident**: truth plus logit noise with no recalibration. It has the right edge but is overconfident by construction (true slope shown), so its D51.2 and 'both' rates mostly show D51.2 working, not bad luck. "
         "(c) **Truth shrunk** toward the mean (factor s solved for the target): a quiet, efficient forecaster, underconfident (true slope far above 1), so its small edge is easy to detect (a best case). "
         "The true slope of every model is measured on one large simulated sample (400,000 games). "
         f"A perfect model cannot reach 0.02 in this world, so for that row the world's logit spread is stretched by {i['stretch_for_0_02']:.3f} until the truth's own edge is 0.02, and the model is its truth. "
         f"Edge 0: truth plus independent noise (logit sd {i['zero_edge_sigma']:.3f}) whose expected log loss equals the baseline's: real per-game differences, no real edge.", "",
         "| model | true slope | n | D51.1 | D51.2 | both |", "|---|---|---|---|---|---|"]
    for r in res["q1"]:
        L.append(f"| {r['case']} | {r['true_slope']:.2f} | {r['n']} | {r['d51_1']:.3f} ± {r['se1']:.3f} | {r['d51_2']:.3f} ± {r['se2']:.3f} | {r['both']:.3f} ± {r['seb']:.3f} |")
    L += ["", "## Q2. The slope check", "", "| model | n | D51.2 pass rate | slope 2.5% | median | 97.5% |", "|---|---|---|---|---|---|"]
    for r in res["q2"]:
        a, b, c = r["slope_q"]
        L.append(f"| {r['model']} | {r['n']} | {r['d51_2']:.3f} ± {r['se']:.3f} | {a:.3f} | {b:.3f} | {c:.3f} |")
    L += ["", "## Q3. Too many tries", "",
          f"Candidates = truth plus independent logit noise of the same size (sd {i['zero_edge_sigma']:.3f}), so all have the same expected log loss and none is truly better. "
          "Table: the chosen candidate's measured log loss minus its true expected log loss on the same games (negative = it looks better than it is). "
          "V5 keep rule: when several fixes are kept, the best single one is used (the combination step is not simulated). "
          "Independent noise makes candidates less alike than the real V5 fixes (which are variants of one model), so this is the harsher case for V5.", "",
          "| selection | n | mean | 5th percentile | chosen is not the first/plain |", "|---|---|---|---|---|"]
    for r in res["q3"]:
        L.append(f"| {r['label']} | {r['n']} | {r['mean']:+.5f} ± {r['se']:.5f} | {r['p05']:+.5f} ± {r['p05_se']:.5f} | {r['rate']:.3f} ± {r['rate_se']:.3f} |")
    L += ["", "Plots: `sim_power.png`, `sim_slope.png`, `sim_selection.png`.", "",
          "Information only. No pass line or rule of V4 or V5 is changed because of these results (D65)."]
    return "\n".join(L) + "\n"


def plots(res, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    ns = sorted({r["n"] for r in res["q1"]})
    cases = list(dict.fromkeys(r["case"] for r in res["q1"]))
    fig, ax = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for a, key, title in zip(ax, ("d51_1", "d51_2", "both"), ("D51.1: beats the baseline", "D51.2: slope in 0.8 to 1.2", "Both parts")):
        for n, mk in zip(ns, "osD"):
            pts = sorted((r["true_edge"], r[key]) for r in res["q1"] if r["n"] == n and r["main"])
            a.plot(*zip(*pts), marker=mk, label=f"n = {n}")
        a.set_title(title); a.set_xlabel("true log-loss edge over the baseline"); a.grid(alpha=.3)
    ax[0].set_ylabel("pass rate"); ax[0].axhline(0.025, color="grey", ls=":", lw=1); ax[0].legend()
    fig.suptitle("Q1: how often a model with a TRUE edge (calibrated, true slope about 1) passes D51 (dotted line: 2.5%)"); fig.tight_layout(); fig.savefig(out / "sim_power.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for a, name in zip(ax, ("perfect model (true slope 1)", "overconfident (true slope 0.75)")):
        rows = [r for r in res["q2"] if r["model"] == name]
        a.boxplot([r["slopes"] for r in rows], whis=(2.5, 97.5), showfliers=False, tick_labels=[f"n = {r['n']}" for r in rows])
        a.axhspan(*SLOPE_BAND, color="green", alpha=.12); a.axhline(1, color="k", lw=.8)
        for j, r in enumerate(rows, 1):
            a.text(j, 0.36, f"pass {r['d51_2']:.0%}", ha="center")
        a.set_title(name); a.set_ylim(0.3, 1.55); a.grid(alpha=.3)
    ax[0].set_ylabel("measured calibration slope"); fig.suptitle("Q2: slope spread (box = 25 to 75%, whiskers = 2.5 to 97.5%, green = D51.2 band)")
    fig.tight_layout(); fig.savefig(out / "sim_slope.png", dpi=130); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4), sharex=True)
    for a, lab in zip(ax, dict.fromkeys(r["label"] for r in res["q3"])):
        for r in (x for x in res["q3"] if x["label"] == lab):
            a.hist(r["diff"], bins=50, alpha=.5, label=f"n = {r['n']}: mean {r['mean']:+.4f}")
        a.axvline(0, color="k", lw=.8); a.set_title(lab); a.set_xlabel("measured minus true log loss of the chosen candidate"); a.legend()
    fig.suptitle("Q3: candidates with NO real difference; the chosen one looks better than it is"); fig.tight_layout()
    fig.savefig(out / "sim_selection.png", dpi=130); plt.close(fig)


def load_pool():
    import v5_fixes as fx
    import v5_walkforward as wf
    ctx = wf.load_context()
    return fx.make_predict(("home",))(ctx, 2025).to_numpy()  # 2025-26 walk-forward, frozen V5 recipe


def main():
    quick = "--quick" in sys.argv
    pool = load_pool()
    res = run(pool, nsim=40 if quick else NSIM, ns=(700,) if quick else NS, q3_ns=(1312,) if quick else Q3_NS)
    text = report(res)
    if not quick:
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports" / "sim_study.md").write_text(text)
        plots(res, ROOT / "reports")
        print("\nwrote reports/sim_study.md, sim_power.png, sim_slope.png, sim_selection.png")
    return res


if __name__ == "__main__":
    main()
