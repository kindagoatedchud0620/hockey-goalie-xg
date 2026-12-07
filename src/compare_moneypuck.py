"""V2-B2 (D39): our shot model vs MoneyPuck's xG, shot level. Benchmark only, report-only, no pass rule.

  python src/compare_moneypuck.py

MoneyPuck xG is never a feature or training input. Conversion to our shots-on-goal footing (step-forward):
isotonic regression of MoneyPuck xG onto actual goals, fitted on the PRIOR season's matched shots,
applied to the next season. So the prior season converts the next one. Same shots for both models.
Reads only the matched file and load_dev() (dev seasons).
"""
import sys
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "src")
from evaluate import metrics, reliability_table, slice_table
from split import load_dev

MATCHED = "data/processed/moneypuck_matched.parquet"
CONVERTED = "data/processed/moneypuck_converted.parquet"
PLOT = "reports/reliability_moneypuck.png"
SEASONS = (2023, 2024)  # 2022 only fits the conversion for 2023
SLICE_MIN_N = 2000      # same slices and size rule as D18


def convert(prior_xg, prior_goal, xg):
    """MoneyPuck xG -> probability of a goal on our footing. Fit on prior season only."""
    iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(prior_xg, np.asarray(prior_goal, int))
    return iso.predict(xg)


def paired_logloss_diff(y, p_a, p_b):
    """Per-shot log loss of A minus B: mean and 95% range. Negative = A is better."""
    y, a, b = (np.asarray(v, float) for v in (y, p_a, p_b))
    ll = lambda p: -(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
    d = ll(a) - ll(b)
    se = d.std(ddof=1) / np.sqrt(len(d))
    return d.mean(), d.mean() - 1.96 * se, d.mean() + 1.96 * se


def main(matched=MATCHED, converted=CONVERTED, plot=PLOT, shots=None):
    mp = pd.read_parquet(matched)
    assert set(mp.season) <= {2022, 2023, 2024}
    shots = load_dev()[["shot_id", "shot_type", "distance", "rebound", "shooter_skaters", "defender_skaters"]] if shots is None else shots
    pd.set_option("display.width", 170)
    out, fig_data = [], {}
    for s in SEASONS:
        prior, cur = mp[mp.season == s - 1], mp[mp.season == s]
        cur = cur.assign(p_moneypuck=convert(prior["mp_xgoal"], prior["is_goal"], cur["mp_xgoal"])).merge(shots, on="shot_id", how="left")
        assert cur["distance"].notna().all(), "matched shot missing from shots table"
        y = cur["is_goal"]
        print(f"\n===== {s}: {len(cur)} matched shots, {int(y.sum())} goals (conversion fitted on {s - 1}: {len(prior)} shots) =====")
        rows = {"ours (p_boost_cal)": metrics(y, cur["p_boost_cal"]),
                "MoneyPuck converted": metrics(y, cur["p_moneypuck"]),
                "MoneyPuck raw (not converted)": metrics(y, cur["mp_xgoal"])}
        print(pd.DataFrame(rows).T.round(5).to_string())
        d, lo, hi = paired_logloss_diff(y, cur["p_boost_cal"], cur["p_moneypuck"])
        print(f"log loss, ours minus MoneyPuck converted: {d:+.5f} (95% range {lo:+.5f} to {hi:+.5f}); negative = ours better")
        ours, theirs = slice_table(cur, cur["p_boost_cal"]), slice_table(cur, cur["p_moneypuck"])
        t = ours.merge(theirs, on=["slice", "value", "n", "obs"], suffixes=("_ours", "_mp"))
        t = t[t.n >= SLICE_MIN_N][["slice", "value", "n", "obs", "pred_ours", "gap_ours", "pred_mp", "gap_mp"]]
        print(f"Slices with {SLICE_MIN_N}+ shots (gap = predicted - actual):")
        print(t.round(4).to_string(index=False))
        out.append(cur[["shot_id", "game_id", "season", "goalie_id", "defending_team_id", "is_goal", "p_boost_cal", "p_moneypuck"]])
        fig_data[s] = (y, cur["p_boost_cal"], cur["p_moneypuck"])
    pd.concat(out, ignore_index=True).to_parquet(converted, index=False)
    print(f"\nwrote {converted}")

    fig, axes = plt.subplots(1, len(SEASONS), figsize=(10.5, 5.2))
    for ax, s in zip(axes, SEASONS):
        y, a, b = fig_data[s]
        ax.plot([0, 1], [0, 1], "k--", lw=1, label="perfect")
        for name, p in (("ours", a), ("MoneyPuck (converted)", b)):
            r = reliability_table(y, p)
            ax.plot(r.pred, r.obs, "o-", label=name)
        top = max(reliability_table(y, p).pred.max() for p in (a, b)) * 1.1
        ax.set_xlim(0, top); ax.set_ylim(0, top)
        ax.set_title(f"{s}-{str(s + 1)[2:]}, matched shots"); ax.set_xlabel("predicted goal probability"); ax.legend()
    axes[0].set_ylabel("actual goal rate")
    fig.tight_layout(); fig.savefig(plot, dpi=130); plt.close(fig)


if __name__ == "__main__":
    main()
