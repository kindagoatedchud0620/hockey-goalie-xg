"""Train the model ladder on the validation recipe. Run: python src/train_models.py"""
import sys
import lightgbm as lgb
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, "src")
from calibrate import (apply_isotonic, apply_isotonic_by_group, fit_isotonic,  # noqa: E402
                       fit_isotonic_by_group)
from evaluate import metrics, reliability_plot, slice_table  # noqa: E402
from features import make_X  # noqa: E402
from split import load_dev, validation_split  # noqa: E402

SEED = 42


def fit_logreg(train):
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=SEED))
    return m.fit(make_X(train, onehot=True), train["is_goal"].astype(int))


def predict_logreg(m, df):
    return m.predict_proba(make_X(df, onehot=True))[:, 1]


# FROZEN LightGBM settings (D12). Chosen inside TRAIN only: fit 2021, early-stop on 2022.
# Grid num_leaves {7,15,31} x min_child_samples {100,400}: all within 0.0005 log loss;
# best was 15 leaves, min_child 100, 373 rounds. 400 rounds used for the 2x bigger refit.
# Never changed after this. The final test reuses these exactly.
LGBM_PARAMS = dict(n_estimators=400, learning_rate=0.03, num_leaves=15, min_child_samples=100,
                   subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5,
                   random_state=SEED, deterministic=True, force_row_wise=True, verbose=-1)


def fit_lgbm(train):
    return lgb.LGBMClassifier(**LGBM_PARAMS).fit(make_X(train), train["is_goal"].astype(int))


def predict_lgbm(m, df):
    return m.predict_proba(make_X(df))[:, 1]


GROUPED_CAL = True  # D22 try result: KEEP (validation rebound gap +0.4 pts, ECE 0.0052). Frozen.


def run_recipe(train, calib, grouped=None):
    """Fit all three rungs. Returns a function: df -> {p_logreg, p_boost, p_boost_cal}.
    grouped=True: separate isotonic for rebound and non-rebound shots (D22)."""
    grouped = GROUPED_CAL if grouped is None else grouped
    lr, gb = fit_logreg(train), fit_lgbm(train)
    pc, yc = predict_lgbm(gb, calib), calib["is_goal"].astype(int)
    iso = fit_isotonic_by_group(pc, yc, calib["rebound"]) if grouped else fit_isotonic(pc, yc)

    def predict(df):
        pb = predict_lgbm(gb, df)
        cal = apply_isotonic_by_group(iso, pb, df["rebound"]) if grouped else apply_isotonic(iso, pb)
        return {"p_logreg": predict_logreg(lr, df), "p_boost": pb, "p_boost_cal": cal}
    return predict


def predictions_frame(df, preds, role):
    out = df[["shot_id", "game_id", "season", "goalie_id", "defending_team_id", "is_goal"]].copy()
    for k, v in preds.items():
        out[k] = v
    out["split"] = role  # extra column (not in contract 2): train/calib/valid, so users know which rows are in-sample
    return out


if __name__ == "__main__":
    train, calib, valid = validation_split(load_dev())
    predict = run_recipe(train, calib)
    pv = predict(valid)
    y = valid["is_goal"]
    pd.set_option("display.width", 140)
    print("VALIDATE 2024")
    print(pd.DataFrame({k: metrics(y, v) for k, v in pv.items()}).T.round(5).to_string())
    reliability_plot(y, {"logreg": pv["p_logreg"], "boost": pv["p_boost"], "boost+isotonic": pv["p_boost_cal"]},
                     "reports/reliability_val.png", title="Validation 2024: all three models")
    for k in ("p_boost", "p_boost_cal"):
        t = slice_table(valid, pv[k]).round(4); print("\nSLICES", k); print(t.to_string(index=False))
    parts = [predictions_frame(d, predict(d), r) for d, r in ((train, "train"), (calib, "calib"), (valid, "valid"))]
    out = pd.concat(parts, ignore_index=True)
    assert 2025 not in set(out.season)
    out.to_parquet("data/processed/predictions.parquet", index=False)
    print("\nwrote predictions.parquet", out.shape)
    from runs_log import log_run
    log_run("train_models.py", {"train": "2021-2022", "calibration": "2023", "validation": "2024"}, {k: metrics(y, v) for k, v in pv.items()})
