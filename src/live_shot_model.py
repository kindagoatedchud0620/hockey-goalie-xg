"""V5 frozen live shot model (D58): train 2023 + 2024, calibrate 2025, frozen LightGBM (D12) and grouped
isotonic (D24), via the same train_models.run_recipe path. Saved to live/shot_model/ as a LightGBM text
file plus a JSON (isotonic curves, recipe, package versions, row counts). Nothing is tuned.

Usage: python src/live_shot_model.py            (train, save, check)
Other code: load(dir) -> predict(df) gives p_boost_cal for a shots table (same columns as shots.parquet).
"""
import json
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_models  # noqa: E402
from evaluate import ece  # noqa: E402
from features import make_X  # noqa: E402
from split import load_FINAL_TEST_ONLY, split_by_season  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "live" / "shot_model"
TRAIN, CALIB = (2023, 2024), (2025,)


def _curve(iso):
    return {"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}


def fit_and_save(train, calib, out=OUT):
    """Fit through run_recipe's own pieces (so the code path is the same), then write the files."""
    gb = train_models.fit_lgbm(train)
    pc, yc = train_models.predict_lgbm(gb, calib), calib["is_goal"].astype(int)
    iso = train_models.fit_isotonic_by_group(pc, yc, calib["rebound"])
    out.mkdir(parents=True, exist_ok=True)
    gb.booster_.save_model(str(out / "lgbm.txt"))
    meta = {"recipe": "train2023-2024_cal2025", "train_seasons": list(TRAIN), "calib_seasons": list(CALIB),
            "train_rows": len(train), "calib_rows": len(calib), "lgbm_params": train_models.LGBM_PARAMS,
            "isotonic": {str(g): _curve(i) for g, i in iso.items()},
            "versions": {"lightgbm": lgb.__version__, "scikit-learn": sklearn.__version__, "numpy": np.__version__,
                         "pandas": pd.__version__}}
    (out / "recipe.json").write_text(json.dumps(meta, indent=1))
    return meta


def load(path=OUT):
    booster = lgb.Booster(model_file=str(Path(path) / "lgbm.txt"))
    meta = json.loads((Path(path) / "recipe.json").read_text())
    curves = {g == "True": (np.array(c["x"]), np.array(c["y"])) for g, c in meta["isotonic"].items()}

    def predict(df):
        p = booster.predict(make_X(df))
        out = p.copy()
        for g, (x, y) in curves.items():  # linear between thresholds, flat beyond the ends (= sklearn "clip")
            m = (df["rebound"] == g).to_numpy()
            out[m] = np.interp(p[m], x, y)
        return out
    return predict


def main():
    df = load_FINAL_TEST_ONLY()  # 2025-26 is development data now (D58)
    train, calib, _ = split_by_season(df, TRAIN, CALIB, (2026,))
    meta = fit_and_save(train, calib)
    p = load()(calib)
    size = sum(f.stat().st_size for f in OUT.iterdir())
    print(f"train {TRAIN}: {meta['train_rows']:,} shots; calibrate {CALIB}: {meta['calib_rows']:,} shots")
    print(f"ECE on the 2025 calibration shots (sanity check, in-sample for the isotonic): {ece(calib['is_goal'], p):.5f}")
    print(f"Saved {OUT}: lgbm.txt {(OUT / 'lgbm.txt').stat().st_size / 1e3:.0f} KB, recipe.json {(OUT / 'recipe.json').stat().st_size / 1e3:.0f} KB, total {size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
