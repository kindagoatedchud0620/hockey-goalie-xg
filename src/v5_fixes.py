"""V5-B2 (D58, D59): the four fixes, each run once against the plain xG logistic. Keep rule, combination, final recipe.

  python src/v5_fixes.py

Fixes (D59 wording), each a switch on the same predictor:
  recal  recalibration: slope and intercept from a logistic of the outcome on logit(p).
         2024-25: fitted on the second half of 2023-24 (by date), predicted by the plain model fitted on the first half.
         2025-26: fitted on the plain model's 2024-25 walk-forward predictions.
  carry  ratings carried across seasons, 0.5 fixed (v5_walkforward.carry_ratings).
  more   logistic fitted on every earlier season with honest xG (2023-24 on).
  home   home term = logit of the home-win rate of the two most recent full seasons before S, a fixed offset.
Keep rule (D58): pooled log loss lower AND |slope - 1| smaller than the plain model. Kept fixes are combined once; if the
combination is not better on both, the best single kept fix (lowest pooled log loss) is used. None kept: plain model.
Nothing is retuned: W, K, 0.5 and the two-season window are fixed. Every number comes from one run of this script.
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
import game_xg_logit as gx
import v5_walkforward as wf

FIXES = ("recal", "carry", "more", "home")
KEEP_ORDER = FIXES
HOME_SEASONS = 2
CLIP = 1e-6


def fit_with_offset(X, y, offset):
    """Unpenalised logistic on X with a FIXED intercept `offset` (fix 4). Returns coefficients."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    def nll(b):
        z = X @ b + offset
        return np.sum(np.logaddexp(0, z) - y * z)
    return minimize(nll, np.zeros(X.shape[1]), method="BFGS").x


def home_offset(ctx, season):
    g = ctx.all_games[ctx.all_games["season"].isin(range(season - HOME_SEASONS, season))]
    assert len(g), f"no games to measure home ice before {season}"
    r = float(g["home_win"].mean())
    return float(logit(r))


def base_predict(ctx, fit, test, season, flags):
    """Model of D54 with the switches carry / more / home (recal is a wrapper). fit, test: game rows."""
    F = ctx.F_carry if "carry" in flags else ctx.F
    if "home" in flags:
        b = fit_with_offset(F.loc[fit["game_id"]], fit["home_win"], home_offset(ctx, season))
        return expit(F.loc[test["game_id"]].to_numpy() @ b + home_offset(ctx, season))
    m = gx.fit_logit(F.loc[fit["game_id"]], fit["home_win"])
    return m.predict_proba(F.loc[test["game_id"]])[:, 1]


def fit_games_for(ctx, season, flags):
    seasons = range(wf.FIRST_SEASON, season) if "more" in flags else [season - 1]
    return ctx.games[ctx.games["season"].isin(seasons)]


def walk_predict(ctx, season, flags):
    fit, test = fit_games_for(ctx, season, flags), ctx.games[ctx.games["season"] == season]
    assert fit["season"].max() < season
    return pd.Series(base_predict(ctx, fit, test, season, flags), index=test["game_id"].to_numpy())


def calibration_map(y, p):
    m = LogisticRegression(penalty=None, max_iter=2000).fit(logit(np.clip(p, CLIP, 1 - CLIP)).reshape(-1, 1), np.asarray(y, int))
    return float(m.intercept_[0]), float(m.coef_[0][0])


def calibration_data(ctx, season, flags):
    """(y, p) of EARLIER predictions made without looking at `season`: the data the recalibration is fitted on."""
    if season == wf.FIRST_SEASON + 1:  # 2024-25: second half of 2023-24, plain model fitted on the first half
        g = ctx.games[ctx.games["season"] == wf.FIRST_SEASON].sort_values(["game_date", "game_id"])
        cut = g["game_date"].iloc[len(g) // 2]
        first, second = g[g["game_date"] < cut], g[g["game_date"] >= cut]
        p = base_predict(ctx, first, second, wf.FIRST_SEASON, flags)
        return second["home_win"].to_numpy(int), p
    prev = walk_predict(ctx, season - 1, flags)  # 2025-26: last season's walk-forward predictions
    y = ctx.games.set_index("game_id").loc[prev.index, "home_win"].to_numpy(int)
    return y, prev.to_numpy()


def make_predict(flags):
    flags = frozenset(flags)
    core = flags - {"recal"}
    def predict(ctx, season):
        p = walk_predict(ctx, season, core)
        if "recal" in flags:
            a, b = calibration_map(*calibration_data(ctx, season, core))
            p = pd.Series(expit(a + b * logit(np.clip(p.to_numpy(), CLIP, 1 - CLIP))), index=p.index)
        return p
    return predict


def run_recipe(ctx, flags):
    return wf.score(wf.walk_forward(ctx, make_predict(flags)))


def better(row, ref):
    return bool(row["log_loss"] < ref["log_loss"] and abs(row["slope"] - 1) < abs(ref["slope"] - 1))


def decide(ref, singles, run_combo):
    """singles: {fix: score row}. run_combo(flags) -> score row. Returns (final flags, kept, combo row or None, reason)."""
    kept = [f for f in KEEP_ORDER if better(singles[f], ref)]
    if not kept:
        return (), kept, None, "no fix kept: the plain model is used"
    if len(kept) == 1:
        return (kept[0],), kept, None, "one fix kept: it is the recipe"
    combo = run_combo(kept)
    if better(combo, ref):
        return tuple(kept), kept, combo, "combination of all kept fixes is better than plain on both: used"
    best = min(kept, key=lambda f: singles[f]["log_loss"])
    return (best,), kept, combo, f"combination not better than plain on both: best single kept fix ({best}) is used"


def row(name, s):
    return {"recipe": name, **{k: s[k] for k in ("log_loss", "brier", "slope", "gap", "gap_low", "gap_high")},
            "abs_slope_minus_1": abs(s["slope"] - 1)}


def main():
    ctx = wf.load_context()
    ref = run_recipe(ctx, ())
    singles = {f: run_recipe(ctx, (f,)) for f in FIXES}  # each fix once
    final, kept, combo, reason = decide(ref, singles, lambda k: run_recipe(ctx, k))
    rows = [row("plain (reference)", ref)] + [row(f"fix: {f}", singles[f]) for f in FIXES]
    if combo is not None:
        rows.append(row("combination of kept: " + "+".join(kept), combo))
    t = pd.DataFrame(rows)
    t["kept"] = ["" if i == 0 else ("KEEP" if r.startswith("fix") and r[5:] in kept else "") for i, r in enumerate(t["recipe"])]
    pd.set_option("display.width", 200)
    print(f"V5-B2, walk-forward 2024-25 + 2025-26 pooled ({int(ref['games'])} games). Keep = pooled log loss lower AND |slope - 1| smaller than plain.")
    print(t.round(5).to_string(index=False))
    print(f"\nKept fixes: {list(kept) or 'none'}")
    print(f"Decision: {reason}")
    print(f"FINAL RECIPE: xG logistic, W={wf.W}, K={wf.K}, fixes = {list(final) or 'none (plain)'}")
    fin = row("final", run_recipe(ctx, final)) if final else row("final", ref)
    print(f"Final recipe pooled: log loss {fin['log_loss']:.5f}, slope {fin['slope']:.3f}, gap {fin['gap']:+.5f} ({fin['gap_low']:+.5f} to {fin['gap_high']:+.5f})")
    for f in FIXES:
        print(f"  {f}: per season " + ", ".join(f"{s} slope {ev.calibration_slope(d['y'], d['p']):.3f}" for s, d in
              wf.walk_forward(ctx, make_predict((f,))).groupby("season")))
    t.to_csv(Path(__file__).resolve().parent.parent / "data" / "processed" / "v5_fixes_table.csv", index=False)
    from runs_log import log_run
    log_run("v5_fixes.py", {"fixes_tried": list(FIXES), "final": list(final), "W": wf.W, "K": wf.K},
            {k: fin[k] for k in ("log_loss", "slope", "gap", "gap_low", "gap_high")})


if __name__ == "__main__":
    main()
