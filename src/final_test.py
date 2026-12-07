"""B10: the ONE final test on held-out season 2025 (D11, D17, D18, D27), plus a rehearsal.

  python src/final_test.py --rehearsal            validation recipe on 2024. Never loads 2025. Safe to repeat.
  python src/final_test.py --confirm-m5-approved  the real run. ONLY after the Manager logs M5. Runs once, ever.
  python src/final_test.py --reproduce            B11 (D32): replay of the frozen recipe. Rebuilds the 2025 predictions,
                                                  asserts every metric equals reports/final_test.txt, then (only then)
                                                  replaces the 2025 rows in predictions_oos.parquet. Never touches the guard file.

Real run: train 2022+2023, grouped isotonic on 2024, frozen settings (train_models.py). Nothing is chosen here.
"""
import argparse
import os
import re
import sys
import pandas as pd
sys.path.insert(0, "src")
import split
from evaluate import ece, metrics, reliability_plot, slice_table
from split import FINAL, VALIDATION, load_dev, load_FINAL_TEST_ONLY, split_by_season
from train_models import run_recipe, predictions_frame

ECE_LINE = 0.010        # D17
SLICE_LINE = 0.02       # D18: |predicted - actual| in goal-rate points
SLICE_MIN_N = 2000      # D18
REHEARSAL_ECE = 0.00523  # known validation result (D24)
FINAL_RECIPE_NAME = "train2022-2023_cal2024"
GUARD_FILE = "final_test.txt"
OOS = "data/processed/predictions_oos.parquet"


def pass_line(test, p):
    """D17 and D18 exactly as logged. Returns (lines, d17_pass, d18_pass)."""
    e = ece(test["is_goal"], p)
    d17 = e <= ECE_LINE
    t = slice_table(test, p)
    big = t[t.n >= SLICE_MIN_N].assign(ok=lambda x: x.gap.abs() <= SLICE_LINE)
    d18 = bool(big.ok.all())
    lines = [f"D17  ECE {e:.5f} <= {ECE_LINE}  -> {'PASS' if d17 else 'FAIL'}",
             f"D18  every slice with {SLICE_MIN_N}+ shots within {SLICE_LINE * 100:.0f} points -> {'PASS' if d18 else 'FAIL'}",
             "     slices with 2000+ shots (gap = predicted - actual):",
             big.round(4).to_string(index=False)]
    if not d18:
        lines.append("     MISSED: " + ", ".join(f"{r.slice}={r.value} ({r.gap * 100:+.2f} pts)" for r in big[~big.ok].itertuples()))
    lines.append(f"FULL PASS LINE (D17 and D18): {'PASS' if d17 and d18 else 'FAIL'}")
    return lines, d17, d18


def _seasons(d):
    return sorted(int(s) for s in d.season.unique())


def score(train, calib, test, label, plot_path):
    """Fit the frozen recipe, score `test`. Returns (report lines, predictions dict)."""
    pred = run_recipe(train, calib)(test)
    y = test["is_goal"]
    lines = [f"{label}", f"train seasons {_seasons(train)}, calibrate {_seasons(calib)}, test {_seasons(test)}, shots {len(test)}", "",
             pd.DataFrame({k: metrics(y, v) for k, v in pred.items()}).T.round(5).to_string(), ""]
    lines += pass_line(test, pred["p_boost_cal"])[0]
    if plot_path:
        reliability_plot(y, {"logreg": pred["p_logreg"], "boost": pred["p_boost"], "boost+grouped isotonic": pred["p_boost_cal"]},
                         plot_path, title=label)
    return lines, pred


def recorded_metrics(guard):
    """Read the metric table that the one real run saved: {model: {metric: printed value}}."""
    if not os.path.exists(guard):
        sys.exit(f"STOP: {guard} not found. Nothing to reproduce against.")
    rows = {}
    for line in open(guard):
        m = re.match(r"^(p_\w+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$", line)
        if m:
            rows[m[1]] = dict(zip(("log_loss", "brier", "auc", "ece"), map(float, m.groups()[1:])))
    if set(rows) != {"p_logreg", "p_boost", "p_boost_cal"}:
        sys.exit(f"STOP: could not read the three-model metric table in {guard}.")
    return rows


def reproduce(path=split.PATH, report_dir="reports", oos_path=OOS):
    """B11 (D32). Read-only on the guard file. Writes predictions_oos.parquet only after every metric matches."""
    recorded = recorded_metrics(os.path.join(report_dir, GUARD_FILE))
    train, calib, test = split_by_season(load_FINAL_TEST_ONLY(path), **FINAL)
    assert set(test.season) == {split.HELD_OUT}
    _, pred = score(train, calib, test, "REPRODUCE", None)
    bad = []
    for model, want in recorded.items():
        got = metrics(test["is_goal"], pred[model])
        for k, v in want.items():
            if abs(round(got[k], 5) - v) > 1e-9:
                bad.append(f"{model} {k}: rebuilt {got[k]:.5f} vs recorded {v}")
    if bad:
        sys.exit("STOP: rebuilt predictions do NOT match the final test record. Nothing written.\n" + "\n".join(bad))
    print("all 12 metrics match the final test record (log loss, Brier, AUC, ECE x 3 models)")
    new = predictions_frame(test, pred, FINAL_RECIPE_NAME).rename(columns={"split": "recipe"})
    oos = pd.read_parquet(oos_path)
    out = pd.concat([oos[oos.season != split.HELD_OUT], new], ignore_index=True)
    out.to_parquet(oos_path, index=False)
    print(f"{oos_path}: now {len(out)} rows, {len(new)} of them 2025 (replaced {len(oos) - (out.season != split.HELD_OUT).sum()})")


def run(rehearsal, path=split.PATH, report_dir="reports", oos_path=OOS, expect_ece=REHEARSAL_ECE):
    if rehearsal:
        # Dev loader only: 2025 is filtered inside the parquet read.
        train, calib, test = split_by_season(load_dev(path), **VALIDATION)
        lines, pred = score(train, calib, test, "REHEARSAL on validation 2024 (not the final test)",
                            f"{report_dir}/reliability_rehearsal.png")
        print("\n".join(lines))
        if expect_ece is not None:
            got = ece(test["is_goal"], pred["p_boost_cal"])
            assert abs(got - expect_ece) < 5e-6, f"rehearsal ECE {got:.5f} != known {expect_ece}: recipe changed!"
            print(f"\nrehearsal reproduces the known ECE {expect_ece}: OK")
        return

    guard = os.path.join(report_dir, GUARD_FILE)
    try:  # atomic create. A crash mid-run still leaves the file, so there is never a second try.
        f = open(guard, "x")
    except FileExistsError:
        sys.exit(f"STOP: {guard} exists. The final test runs exactly once. Not running again.")
    with f:
        f.write("FINAL TEST STARTED. If this is the only line, the run crashed. Do NOT re-run. Tell the Manager.\n")
    df = load_FINAL_TEST_ONLY(path)
    train, calib, test = split_by_season(df, **FINAL)
    assert set(test.season) == {split.HELD_OUT}
    lines, pred = score(train, calib, test, "FINAL TEST on held-out 2025 (D11 forward recipe)",
                        f"{report_dir}/reliability_final.png")
    text = "\n".join(lines)
    with open(guard, "w") as f:
        f.write(text + "\n")
    print(text)
    oos = pd.read_parquet(oos_path)
    assert split.HELD_OUT not in set(oos.season), "2025 already in predictions_oos"
    new = predictions_frame(test, pred, FINAL_RECIPE_NAME).rename(columns={"split": "recipe"})
    pd.concat([oos, new], ignore_index=True).to_parquet(oos_path, index=False)
    print(f"\nappended {len(new)} rows (2025) to {oos_path}; wrote {guard}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--reproduce", action="store_true", help="B11: replay the final recipe, check it matches the record")
    ap.add_argument("--confirm-m5-approved", action="store_true", help="real run, only after the Manager logs M5")
    a = ap.parse_args()
    if a.rehearsal + a.confirm_m5_approved + a.reproduce != 1:
        sys.exit("Give exactly one of --rehearsal, --reproduce or --confirm-m5-approved.")
    reproduce() if a.reproduce else run(a.rehearsal)
