"""Train models on the validation recipe. Run: python src/train_models.py"""
import sys
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, "src")
from evaluate import metrics, reliability_plot, slice_table  # noqa: E402
from features import make_X  # noqa: E402
from split import load_dev, validation_split  # noqa: E402

SEED = 42


def fit_logreg(train):
    m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, random_state=SEED))
    return m.fit(make_X(train, onehot=True), train["is_goal"].astype(int))


def predict_logreg(m, df):
    return m.predict_proba(make_X(df, onehot=True))[:, 1]


if __name__ == "__main__":
    train, calib, valid = validation_split(load_dev())
    m = fit_logreg(train)
    p = predict_logreg(m, valid)
    print("logreg, VALIDATE 2024:", {k: round(v, 5) for k, v in metrics(valid["is_goal"], p).items()})
    reliability_plot(valid["is_goal"], {"logreg": p}, "reports/reliability_logreg_val.png",
                     title="Logistic regression, validation 2024")
    pd.set_option("display.width", 120)
    print(slice_table(valid, p).round(4).to_string(index=False))
