"""V4-B3: rebuild the game pipeline in order and compare the three rungs on 2024-25 validation (D50-D52).

  python src/run_games.py                 build_games -> game_elo -> game_xg_logit -> game_poisson -> comparison
  python src/run_games.py --compare-only  only the comparison table, from the prediction files already on disk

Compares Elo (rung 1), xG logistic (rung 2) and Bayesian Poisson (rung 3) plus the constant baseline (the 2023-24
home-win rate). Applies the D52 rule: the simplest rung wins unless a more complex one is lower in log loss by at
least 0.002. Reads games only through load_games_dev(): the held-out season is never loaded. No betting prices.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev
from build_games import load_games_dev

ROOT = Path(__file__).resolve().parent.parent
STEPS = ["build_games.py", "game_elo.py", "game_xg_logit.py", "game_poisson.py"]
RUNGS = [("Elo (rung 1)", "pred_elo.parquet"), ("xG logistic (rung 2)", "pred_xg_logit.parquet"),
         ("Poisson (rung 3)", "pred_poisson.parquet")]  # simplest to most complex
VALID_SEASON, TRAIN_SEASON, MIN_GAIN = 2024, 2023, 0.002


def choose(log_losses: list, names: list, min_gain: float = MIN_GAIN):
    """D52. Start with the simplest rung. A more complex rung replaces the current pick only if it is
    lower in log loss by at least min_gain. Returns (picked index, comparison lines)."""
    pick, lines = 0, []
    for i in range(1, len(log_losses)):
        gain = log_losses[pick] - log_losses[i]
        take = gain >= min_gain
        lines.append(f"  {names[i]} vs current pick {names[pick]}: log loss lower by {gain:+.5f} "
                     f"(needs {min_gain}) -> {'takes over' if take else 'does not'}")
        if take:
            pick = i
    return pick, lines


def compare(data_dir: Path = ROOT / "data" / "processed"):
    games = load_games_dev()
    valid = games[games["season"] == VALID_SEASON].sort_values(["game_date", "game_id"])
    base = ev.baseline_rate(games[games["season"] == TRAIN_SEASON]["home_win"])
    y = valid["home_win"].to_numpy(int)
    pb = np.full(len(y), base)
    rows, probs = [], []
    for name, f in RUNGS:
        p = pd.read_parquet(data_dir / f)
        p = p[p["game_id"].isin(valid["game_id"])]  # pred_elo also holds 2023-24
        assert p["game_id"].is_unique and set(p["game_id"]) == set(valid["game_id"]), f"{f}: not exactly the {VALID_SEASON} games"
        p = valid[["game_id"]].merge(p, on="game_id", how="left")["p_home"].to_numpy()
        probs.append(p)
        gap, lo, hi = ev.bootstrap_gap(y, p, pb)
        rows.append({"model": name, "log_loss": ev.log_loss(y, p), "brier": ev.brier(y, p),
                     "slope": ev.calibration_slope(y, p), "gap_vs_baseline": gap, "gap_low": lo, "gap_high": hi})
    rows.insert(0, {"model": f"baseline (always {base:.4f})", "log_loss": ev.log_loss(y, pb), "brier": ev.brier(y, pb),
                    "slope": np.nan, "gap_vs_baseline": 0.0, "gap_low": np.nan, "gap_high": np.nan})
    t = pd.DataFrame(rows)
    pd.set_option("display.width", 160)
    print(f"\n2024-25 VALIDATION, {len(y)} games. Baseline = 2023-24 home-win rate. gap = baseline minus model log loss (95% range).")
    print(t.round(5).to_string(index=False))
    pick, lines = choose(list(t["log_loss"].iloc[1:]), [n for n, _ in RUNGS])
    print("\nD52 rule (simplest rung wins unless a more complex one is lower by at least 0.002):")
    print("\n".join(lines))
    print(f"CHOSEN RUNG: {RUNGS[pick][0]}")
    return t, RUNGS[pick][0]


if __name__ == "__main__":
    if "--compare-only" not in sys.argv:
        for step in STEPS:
            print(f"\n===== {step} =====", flush=True)
            subprocess.run([sys.executable, "-W", "ignore", str(Path(__file__).parent / step)], cwd=ROOT, check=True)
    compare()
