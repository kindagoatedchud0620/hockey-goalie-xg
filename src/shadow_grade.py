"""V6-B1 (D73): the promotion rule for the shadow models. PROGRESS ONLY until the end of 2027-28.

  python src/shadow_grade.py

On every live game with a main prediction (live/predictions.csv), a prediction from the challenger
(live/shadow_predictions.csv) and a result (live/results.csv): each challenger vs the main model in a paired bootstrap of the
per-game log-loss difference (main - challenger; 2,000 resamples, seed 42). A challenger WINS only if
  (1) its log loss is lower AND the 98.33% range (1 - 0.05/3, Bonferroni for 3 challengers) of the difference is entirely above 0, AND
  (2) its calibration slope is in [0.8, 1.2].
A winner is the starting point for Version 7; nothing is swapped before then. Nothing is written.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_eval as ev

LIVE = Path(__file__).resolve().parent.parent / "live"
CHALLENGERS = ("recal", "more", "elo")
CONF = 1 - 0.05 / 3   # 98.33%
SLOPE_BAND = (0.8, 1.2)
BOOT, SEED = 2000, 42
FEW_GAMES = 100


def paired_range(y, p_main, p_chal, conf=CONF, n=BOOT, seed=SEED):
    """Mean, low and high of (main - challenger) log loss per game; same resampling as game_eval.bootstrap_gap."""
    y, pm = ev._as_arrays(y, p_main)
    _, pc = ev._as_arrays(y, p_chal)
    per_game = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pc) + (1 - y) * np.log(1 - pc)))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, per_game.size, size=(n, per_game.size))
    means = per_game[idx].mean(axis=1)
    tail = (1 - conf) / 2 * 100
    lo, hi = np.percentile(means, [tail, 100 - tail])
    return float(per_game.mean()), float(lo), float(hi)


def decide(y, p_main, p_chal) -> dict:
    gap, lo, hi = paired_range(y, p_main, p_chal)
    slope = ev.calibration_slope(y, p_chal)
    c1 = bool(ev.log_loss(y, p_chal) < ev.log_loss(y, p_main) and lo > 0)
    c2 = bool(SLOPE_BAND[0] <= slope <= SLOPE_BAND[1])
    return {"games": len(y), "main_ll": ev.log_loss(y, p_main), "chal_ll": ev.log_loss(y, p_chal), "gap": gap, "low": lo, "high": hi,
            "slope": slope, "c1": c1, "c2": c2, "wins": c1 and c2}


def load(live=LIVE):
    live = Path(live)
    main = pd.read_csv(live / "predictions.csv", dtype={"game_id": str})[["game_id", "p_home"]].rename(columns={"p_home": "p_main"})
    sh = pd.read_csv(live / "shadow_predictions.csv", dtype={"game_id": str})
    res = pd.read_csv(live / "results.csv", dtype={"game_id": str})[["game_id", "home_win"]]
    assert not sh.duplicated(["game_id", "model"]).any(), "a shadow model predicted a game twice"
    return main, sh, res


def joined(main_p, sh, res, model):
    """Games with a main prediction, a prediction from `model` and a result (columns p_main, p_home = challenger, home_win)."""
    return main_p.merge(sh[sh["model"] == model][["game_id", "p_home"]], on="game_id").merge(res, on="game_id")


def main(live=LIVE):
    main_p, sh, res = load(live)
    print("PROGRESS ONLY. Promotion is decided once, at the end of 2027-28 (D73). Nothing is swapped before Version 7.")
    out = {}
    for m in CHALLENGERS:
        g = joined(main_p, sh, res, m)
        if len(g) < 2:
            print(f"\n{m}: {len(g)} graded games, too few.")
            continue
        r = decide(g["home_win"].astype(int).to_numpy(), g["p_main"].to_numpy(), g["p_home"].to_numpy())
        out[m] = r
        note = f" (only {r['games']} games: means little yet)" if r["games"] < FEW_GAMES else ""
        print(f"\n{m}: {r['games']} games{note}")
        print(f"   log loss main {r['main_ll']:.5f}, challenger {r['chal_ll']:.5f}; main minus challenger {r['gap']:+.5f}, "
              f"{CONF:.2%} range {r['low']:+.5f} to {r['high']:+.5f} -> {'PASS' if r['c1'] else 'FAIL'}")
        print(f"   challenger calibration slope {r['slope']:.3f} (band {SLOPE_BAND}) -> {'PASS' if r['c2'] else 'FAIL'}")
        print(f"   {m} {'WOULD WIN' if r['wins'] else 'does not win'} (so far)")
    return out


if __name__ == "__main__":
    main()
