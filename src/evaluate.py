"""Metrics, reliability plot, slice checks."""
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _quantile_bins(p, bins):
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    return np.clip(np.searchsorted(edges[1:-1], p, side="right"), 0, bins - 1)


def reliability_table(y, p, bins=10):
    """Equal-count bins (D12): n, mean predicted, actual rate per bin."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    b = _quantile_bins(p, bins)
    return pd.DataFrame({"bin": b, "y": y, "p": p}).groupby("bin").agg(
        n=("y", "size"), pred=("p", "mean"), obs=("y", "mean")).reset_index(drop=True)


def ece(y, p, bins=10):
    """Expected calibration error: bin-size-weighted mean of |obs - pred|."""
    t = reliability_table(y, p, bins)
    return float((t.n * (t.obs - t.pred).abs()).sum() / t.n.sum())


def metrics(y, p, bins=10):
    y, p = np.asarray(y, int), np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return {"log_loss": log_loss(y, p), "brier": brier_score_loss(y, p),
            "auc": roc_auc_score(y, p), "ece": ece(y, p, bins)}


def reliability_plot(y, preds, path, bins=10, title="Reliability (validation)"):
    """preds: {name: probabilities}. Dots near the diagonal = calibrated."""
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="perfect")
    for name, p in preds.items():
        t = reliability_table(y, p, bins)
        ax.plot(t.pred, t.obs, "o-", label=name)
    top = max(reliability_table(y, p, bins).pred.max() for p in preds.values())
    ax.set_xlim(0, top * 1.1); ax.set_ylim(0, top * 1.1)
    ax.set_xlabel("predicted goal probability"); ax.set_ylabel("actual goal rate")
    ax.set_title(title); ax.legend(); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def strength_state(df):
    d = df["shooter_skaters"] - df["defender_skaters"]
    # 6 shooter skaters = own goalie pulled (extra attacker), not a power play
    return np.select([df["shooter_skaters"] == 6, d > 0, d < 0],
                     ["extra attacker", "power play", "short handed"], "even")


def slices(df):
    """The slice columns used for checks (spec section 3)."""
    return {
        "shot_type": df["shot_type"].fillna("unknown"),
        "distance_band": pd.cut(df["distance"], [-1, 10, 20, 30, 45, 60, 1e9],
                                labels=["0-10", "10-20", "20-30", "30-45", "45-60", "60+"]).astype(str),
        "rebound": df["rebound"].map({True: "rebound", False: "no rebound"}),
        "strength": pd.Series(strength_state(df), index=df.index),
    }


def slice_table(df, p):
    """Per slice value: n, predicted mean, actual rate, gap (pred - obs)."""
    rows = []
    p = pd.Series(np.asarray(p, float), index=df.index)
    for name, key in slices(df).items():
        for val, idx in df.groupby(key).groups.items():
            n = len(idx)
            pred, obs = p[idx].mean(), df.loc[idx, "is_goal"].mean()
            rows.append((name, val, n, pred, obs, pred - obs))
    return pd.DataFrame(rows, columns=["slice", "value", "n", "pred", "obs", "gap"])
