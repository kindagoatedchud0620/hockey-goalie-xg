"""V2-B1 (D37): does a shooter-skill feature help calibration? ONE run, validation recipe only.

  python src/try_shooter_skill.py

load_dev() only: 2025 is never loaded. Train 2021+2022, calibrate 2023, test 2024. Frozen LightGBM (D12),
grouped isotonic (D24). The only change between the two models is one extra feature, added HERE (features.FEATURES
stays the MVP list). The constant 100 (shooter_skill.K) and the rule below were fixed before any result.
"""
import sys
import pandas as pd
sys.path.insert(0, "src")
import features
import train_models
from evaluate import ece, metrics, reliability_plot, slice_table
from shooter_skill import add_shooter_skill
from split import VALIDATION, load_dev, split_by_season
import split

MIN_LOGLOSS_GAIN = 0.0005   # D37 rule 2
SLICE_MIN_N, SLICE_LINE = 2000, 0.02  # D18 slice rule, reused by D37 rule 3
PLOT = "reports/reliability_shooter_skill_val.png"


def make_X_skill(df, onehot=False):
    """MVP features plus shooter_skill. Same category levels and encoding as features.make_X."""
    X = features.make_X(df, onehot)
    X["shooter_skill"] = df["shooter_skill"].astype(float).to_numpy()
    return X


def fit_predict(train, calib, test, with_skill):
    """Existing run_recipe path (frozen settings, grouped isotonic). with_skill swaps in the one extra feature."""
    original = train_models.make_X
    train_models.make_X = make_X_skill if with_skill else original
    try:
        return pd.Series(train_models.run_recipe(train, calib)(test)["p_boost_cal"], index=test.index)
    finally:
        train_models.make_X = original


def verdict(base, skill):
    """D37 rule. base/skill: dict(ece, log_loss, slices=slice_table restricted to 2000+ shots). Returns (checks, helps)."""
    m = base["slices"].merge(skill["slices"], on=["slice", "value"], suffixes=("_base", "_skill"))
    newly_failing = m[(m.gap_base.abs() <= SLICE_LINE) & (m.gap_skill.abs() > SLICE_LINE)]
    checks = [
        (f"1. ECE goes down ({base['ece']:.5f} -> {skill['ece']:.5f})", skill["ece"] < base["ece"]),
        (f"2. log loss down by >= {MIN_LOGLOSS_GAIN} ({base['log_loss']:.5f} -> {skill['log_loss']:.5f}, "
         f"gain {base['log_loss'] - skill['log_loss']:+.5f})", base["log_loss"] - skill["log_loss"] >= MIN_LOGLOSS_GAIN),
        ("3. no 2000+ slice newly fails the 2-point check"
         + ("" if newly_failing.empty else ": " + ", ".join(f"{r.slice}={r.value}" for r in newly_failing.itertuples())),
         newly_failing.empty),
    ]
    return checks, all(ok for _, ok in checks)


def main(path=split.PATH, plot=PLOT, expect_base_ece=0.00523):
    dev = load_dev(path)  # 2025 is filtered inside the parquet read
    train_seasons = VALIDATION["train"]
    league_rate = dev[dev.season.isin(train_seasons)]["is_goal"].mean()  # training seasons only
    dev = add_shooter_skill(dev, league_rate)  # needs earlier seasons in the frame for history
    train, calib, test = split_by_season(dev, **VALIDATION)
    y = test["is_goal"]
    print(f"VALIDATION 2024, {len(test)} shots. Train {list(train_seasons)}, calibrate {list(VALIDATION['calib'])}. "
          f"League rate (2021+2022) {league_rate:.5f}\n")

    p = {"MVP": fit_predict(train, calib, test, False), "MVP + shooter_skill": fit_predict(train, calib, test, True)}
    res = {}
    for name, pp in p.items():
        t = slice_table(test, pp)
        res[name] = dict(ece=ece(y, pp), log_loss=metrics(y, pp)["log_loss"], slices=t[t.n >= SLICE_MIN_N])
    print(pd.DataFrame({k: metrics(y, v) for k, v in p.items()}).T.round(5).to_string())

    pd.set_option("display.width", 160)
    both = res["MVP"]["slices"].merge(res["MVP + shooter_skill"]["slices"], on=["slice", "value", "n"], suffixes=("_mvp", "_skill"))
    print("\nSlices with 2000+ shots (gap = predicted - actual):")
    print(both[["slice", "value", "n", "obs_mvp", "pred_mvp", "gap_mvp", "pred_skill", "gap_skill"]].round(4).to_string(index=False))

    # rank first: equal-size thirds even when many shooters tie at the league rate (ties split by row order)
    thirds = pd.qcut(test["shooter_skill"].rank(method="first"), 3, labels=["low skill", "middle", "high skill"])
    rows = [(g, len(i), y[i].mean(), p["MVP"][i].mean(), p["MVP + shooter_skill"][i].mean())
            for g, i in test.groupby(thirds, observed=True).groups.items()]
    print("\nShooter thirds (reported check, not part of the rule):")
    print(pd.DataFrame(rows, columns=["third", "n", "actual", "pred_mvp", "pred_skill"]).round(4).to_string(index=False))

    checks, helps = verdict(res["MVP"], res["MVP + shooter_skill"])
    print("\nD37 RULE")
    for text, ok in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {text}")
    print(f"VERDICT: shooter skill {'HELPS' if helps else 'DOES NOT HELP (rule not met)'}")
    reliability_plot(y, p, plot, title="Validation 2024: shooter skill experiment")
    if expect_base_ece is not None:  # sanity: the MVP arm must equal the known validation result
        assert abs(res["MVP"]["ece"] - expect_base_ece) < 5e-6, "MVP arm no longer reproduces ECE 0.00523"


if __name__ == "__main__":
    main()
