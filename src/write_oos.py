"""B9b (D23, contract 4): honest step-forward predictions for 2023 and 2024.
Each season is predicted only by models trained on EARLIER seasons. 2025 is NOT here (B10 appends it).
Run: python src/write_oos.py"""
import sys
import pandas as pd
sys.path.insert(0, "src")
from evaluate import metrics
from split import load_dev, split_by_season
from train_models import predictions_frame, run_recipe

OUT = "data/processed/predictions_oos.parquet"
RECIPES = {  # name: (train, calibrate, predict)
    "train2021_cal2022": ((2021,), (2022,), (2023,)),
    "train2021-2022_cal2023": ((2021, 2022), (2023,), (2024,)),
}

if __name__ == "__main__":
    df = load_dev()  # 2025 never loaded
    parts = []
    for name, (tr, ca, te) in RECIPES.items():
        train, calib, test = split_by_season(df, tr, ca, te)
        pred = run_recipe(train, calib)(test)  # frozen LightGBM + D22 grouped isotonic
        part = predictions_frame(test, pred, name).rename(columns={"split": "recipe"})
        parts.append(part)
        print(f"\n{name} -> predict {te}, {len(test)} shots")
        print(pd.DataFrame({k: metrics(test["is_goal"], pred[k]) for k in pred}).T.round(5).to_string())
    out = pd.concat(parts, ignore_index=True)
    assert set(out.season) == {2023, 2024}
    out.to_parquet(OUT, index=False)
    print("\nwrote", OUT, out.shape)
