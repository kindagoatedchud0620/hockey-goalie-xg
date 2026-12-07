"""V3-B1 (D41): does the hierarchical goalie model forecast 2025 better than the current method? ONE run.

  python src/hier_prediction_check.py

Fit goalie_hier.fit_hier on the 2023 and 2024 goalie rows ONLY. Test goalies: 500+ shots in 2025 and a row in
2023 or 2024. Each method predicts the goalie's 2025 y (goals above the average goalie per 100 shots):
  current:       his shrunk value from his latest earlier season (gsax_shrunk - league_mean_gsax) * 100 / shots
  hierarchical:  posterior mean of his career level
Score = 2025-shots-weighted mean squared error against his actual 2025 y. Hierarchical wins only if STRICTLY lower.
No shot model is run; goalie rows come from the existing official predictions (D41). Nothing is tuned.
"""
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, "src")
import goalie_eval as ge
import goalie_hier as gh

FIT_SEASONS, TEST_SEASON, MIN_SHOTS = (2023, 2024), 2025, ge.MIN_SHOTS


def test_set(rows):
    """One row per test goalie: 2025 y and weight, plus the current method's prediction from his latest earlier season."""
    rows = rows.assign(cur=(rows["gsax_shrunk"] - rows["league_mean_gsax"]) * 100 / rows["shots_faced"])
    earlier = rows[rows["season"].isin(FIT_SEASONS)].sort_values("season").groupby("goalie_id").last()["cur"]
    t = rows[(rows["season"] == TEST_SEASON) & (rows["shots_faced"] >= MIN_SHOTS) & rows["goalie_id"].isin(earlier.index)]
    return pd.DataFrame({"goalie_id": t["goalie_id"].to_numpy(), "y": t["y"].to_numpy(),
                         "w": t["shots_faced"].to_numpy(), "pred_current": earlier.loc[t["goalie_id"]].to_numpy()})


def wmse(pred, y, w):
    return float(np.average((np.asarray(pred) - np.asarray(y)) ** 2, weights=w))


def main(preds=None, fit=gh.fit_hier):
    preds = pd.read_parquet(ge.OOS) if preds is None else preds
    rows = gh.make_rows(preds)
    fit_rows = rows[rows["season"].isin(FIT_SEASONS)].reset_index(drop=True)
    assert set(fit_rows["season"]) <= set(FIT_SEASONS)  # the hierarchical fit never sees the test season
    for target in gh.TARGET_ACCEPTS:
        idata = fit(fit_rows, target_accept=target)
        checks = gh.fit_checks(idata)
        print(f"Fit checks (D41), fit on {list(FIT_SEASONS)} only, {len(fit_rows)} goalie-seasons, target_accept {target}:")
        for name, (val, ok) in checks.items():
            print(f"  {name}: {val:.4g}  {'PASS' if ok else 'FAIL'}")
        if all(ok for _, ok in checks.values()):
            break
    else:
        raise SystemExit("STOP: a fit check failed at every target_accept. Tell the Manager. No score printed.")

    career = idata.posterior["career"].mean(("chain", "draw"))
    career = pd.Series(career.to_numpy(), index=idata.posterior["goalie"].to_numpy())
    t = test_set(rows)
    t["pred_hier"] = career.loc[t["goalie_id"]].to_numpy()
    cur, hier = wmse(t["pred_current"], t["y"], t["w"]), wmse(t["pred_hier"], t["y"], t["w"])
    print(f"\nTest goalies (500+ shots in {TEST_SEASON}, a row in {FIT_SEASONS[0]} or {FIT_SEASONS[1]}): {len(t)}, "
          f"{int(t['w'].sum())} shots")
    print(f"Shot-weighted mean squared error against actual {TEST_SEASON} y (per 100 shots, squared):")
    print(f"  current method : {cur:.5f}")
    print(f"  hierarchical   : {hier:.5f}")
    print(f"VERDICT: {'HIERARCHICAL WINS' if hier < cur else 'HIERARCHICAL DOES NOT WIN'} (needs strictly lower)")

    # Information only, not part of the D41 rule.
    rng = np.random.default_rng(42)
    d = []
    for _ in range(2000):
        s = t.iloc[rng.integers(0, len(t), len(t))]
        d.append(wmse(s["pred_hier"], s["y"], s["w"]) - wmse(s["pred_current"], s["y"], s["w"]))
    lo, hi = np.quantile(d, [0.025, 0.975])
    print(f"\nFor information only: score of always predicting 'average' (0): {wmse(np.zeros(len(t)), t['y'], t['w']):.5f}")
    print(f"For information only: hierarchical minus current, bootstrap over goalies: {hier - cur:+.5f} (95% range {lo:+.5f} to {hi:+.5f})")
    return t, cur, hier


if __name__ == "__main__":
    main()
