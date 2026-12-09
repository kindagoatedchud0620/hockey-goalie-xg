"""W4-B1: one chart for post 4 from the finished feature test (reports/feature_test_table.csv). Reads that table only; changes no result.

  python src/feature_chart.py     writes reports/feature_test_ranges.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def main(table=ROOT / "reports" / "feature_test_table.csv", out=ROOT / "reports" / "feature_test_ranges.png"):
    t = pd.read_csv(table)
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    y = list(range(len(t)))[::-1]
    for yi, (_, r) in zip(y, t.iterrows()):
        ax.plot([r["low_99_375"], r["high_99_375"]], [yi, yi], color="#7a9cc6", lw=4, solid_capstyle="butt")
        ax.plot([r["gain"]], [yi], "o", color="#1f4e8c")
    ax.axvline(0, color="#c0392b", lw=1.5)
    ax.set_yticks(y)
    ax.set_yticklabels(t["feature"].str.replace(r"^\d ", "", regex=True))
    ax.set_xlabel("log-loss gain over V5 (positive = better); bar = 99.375% range")
    ax.set_title("Eight features, none clear of zero (2,624 games)")
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
