"""Goalie vs defense split per team-season (V3, D43). Report-only; the goalie table is unchanged.

Per team-season: N shots on goal allowed, xGA = sum of p_boost_cal, GA = goals allowed.
Per season (league): Nbar = mean N over teams, gbar = league goals / league shots, r = league goals / league xG.
  volume  = (N - Nbar) * gbar          more or fewer shots than average
  quality = r * xGA - N * gbar         harder or easier shots than average
  goalie  = GA - r * xGA               goals beyond what the shots predicted
  total   = GA - Nbar * gbar           volume + quality + goalie, exactly
Positive = MORE goals against than average (bad). Rank 1 = best (fewest goals added).

Usage: python src/team_split.py
"""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OOS = ROOT / "data" / "processed" / "predictions_oos.parquet"
OUT = ROOT / "data" / "processed" / "team_split.parquet"
LEAFS_OUT = ROOT / "reports" / "team_split_leafs.csv"
PLOT_OUT = ROOT / "reports" / "team_split.png"
TORONTO_ID = 10
Z95 = 1.96
PIECES = ["volume", "quality", "goalie", "total"]


def build_split(preds: pd.DataFrame) -> pd.DataFrame:
    """One row per team-season with the three pieces, the total, the goalie luck range and ranks."""
    p = preds["p_boost_cal"]
    t = (preds.assign(var=p * (1 - p), xga=p, ga=preds["is_goal"].astype(float))
              .groupby(["season", "defending_team_id"])
              .agg(N=("ga", "size"), xGA=("xga", "sum"), GA=("ga", "sum"), var=("var", "sum"))
              .reset_index().rename(columns={"defending_team_id": "team_id"}))
    lg = t.groupby("season").agg(Nbar=("N", "mean"), shots=("N", "sum"), goals=("GA", "sum"), xg=("xGA", "sum"))
    t = t.join(lg.assign(gbar=lg["goals"] / lg["shots"], r=lg["goals"] / lg["xg"])[["Nbar", "gbar", "r"]], on="season")
    t["volume"] = (t["N"] - t["Nbar"]) * t["gbar"]
    t["quality"] = t["r"] * t["xGA"] - t["N"] * t["gbar"]
    t["goalie"] = t["GA"] - t["r"] * t["xGA"]
    t["total"] = t["GA"] - t["Nbar"] * t["gbar"]
    assert np.allclose(t["volume"] + t["quality"] + t["goalie"], t["total"], rtol=0, atol=1e-9), "pieces must add up"
    half = Z95 * t["r"] * np.sqrt(t["var"])  # luck range of the goalie piece only
    t["goalie_low"], t["goalie_high"] = t["goalie"] - half, t["goalie"] + half
    t["defense"] = t["volume"] + t["quality"]
    for c in PIECES + ["defense"]:
        t[f"rank_{c}"] = t.groupby("season")[c].rank(method="min").astype(int)  # fewest goals added = 1
    return t.drop(columns=["Nbar", "gbar", "r", "var"])


def team_abbrevs(seasons) -> dict:
    """(season, team_id) -> abbreviation, from `homeTeam.abbrev` / `awayTeam.abbrev` in the raw games."""
    ab = {}
    for season in seasons:
        n = 0
        for path in sorted((ROOT / "data" / "raw").glob(f"{season}02*.json")):
            g = json.loads(path.read_text())
            for side in ("homeTeam", "awayTeam"):
                ab.setdefault((season, g[side]["id"]), g[side]["abbrev"])
            n = sum(1 for k in ab if k[0] == season)
            if n >= 32:
                break
    return ab


def leafs_rows(t: pd.DataFrame) -> pd.DataFrame:
    """Toronto's seasons plus a 3-season total (pieces added up, goalie range combined in quadrature)."""
    tor = t[t["team_id"] == TORONTO_ID].sort_values("season").copy()
    tor["season"] = tor["season"].astype(str)
    cols = ["N", "xGA", "GA", "volume", "quality", "goalie", "total", "defense"]
    half = np.sqrt((((tor["goalie_high"] - tor["goalie_low"]) / 2) ** 2).sum())
    tot = {**tor[cols].sum().to_dict(), "season": f'{tor["season"].iloc[0]}-{tor["season"].iloc[-1]} total',
           "team_id": TORONTO_ID, "team": "TOR"}
    tot["goalie_low"], tot["goalie_high"] = tot["goalie"] - half, tot["goalie"] + half
    out = pd.concat([tor, pd.DataFrame([tot])], ignore_index=True)
    ranks = [c for c in out.columns if c.startswith("rank_")]
    out[ranks] = out[ranks].astype("Int64")  # the total row has no rank
    return out


def split_plot(t: pd.DataFrame, path: Path = PLOT_OUT) -> None:
    """x = defense (volume + quality), y = goalie piece. One dot per team-season. Leafs in blue."""
    fig, ax = plt.subplots(figsize=(9, 8))
    other = t[t["team_id"] != TORONTO_ID]
    ax.scatter(other["defense"], other["goalie"], s=22, color="#9a9a9a", alpha=0.8, label="other teams")
    tor = t[t["team_id"] == TORONTO_ID]
    ax.errorbar(tor["defense"], tor["goalie"], yerr=[tor["goalie"] - tor["goalie_low"], tor["goalie_high"] - tor["goalie"]],
                fmt="o", color="#00205B", ms=9, lw=1.6, capsize=3, label="Leafs (bar = goalie luck range)", zorder=4)
    for _, r in tor.iterrows():
        ax.annotate(f"TOR {r['season']}-{str(r['season'] + 1)[2:]}", (r["defense"], r["goalie"]),
                    xytext=(8, 8), textcoords="offset points", color="#00205B", fontweight="bold")
    ax.axhline(0, color="#c0392b", ls="--", lw=1)
    ax.axvline(0, color="#c0392b", ls="--", lw=1)
    ax.set_xlabel("Defense: goals above average from shots allowed (volume + quality)\npositive = MORE goals against (worse)")
    ax.set_ylabel("Goalie: goals above what the shots predicted\npositive = MORE goals against (worse)")
    ax.set_title("Goals against above average, 2023-24 to 2025-26: defense vs goalie (one dot per team-season)")
    ax.text(0.01, 0.01, "good defense, good goalie", transform=ax.transAxes, color="#555", va="bottom")
    ax.text(0.99, 0.99, "bad defense, bad goalie", transform=ax.transAxes, color="#555", ha="right", va="top")
    ax.margins(y=0.12)  # headroom so the legend hides no dot
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left")
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main() -> None:
    preds = pd.read_parquet(OOS)
    t = build_split(preds)
    ab = team_abbrevs(sorted(t["season"].unique()))
    t["team"] = [ab[(s, i)] for s, i in zip(t["season"], t["team_id"])]
    for s, n in t.groupby("season").size().items():
        assert n == 32, f"{s}: {n} teams, expected 32"
    t.to_parquet(OUT, index=False)
    print(f"{len(t)} team-seasons, {t['season'].nunique()} seasons, 32 teams each. Pieces add up to the total on every row.")
    print("Goals above average (positive = MORE goals against = worse). Best 3 / worst 3 per season:")
    for season, h in t.groupby("season"):
        print(f"\n{season}-{str(season + 1)[2:]}")
        for c in PIECES:
            s = h.sort_values(c)
            fmt = lambda d: ", ".join(f"{r.team} {r[c]:+.1f}" for _, r in d.iterrows())
            print(f"  {c:8s} best: {fmt(s.head(3))} | worst: {fmt(s.tail(3).iloc[::-1])}")
    lf = leafs_rows(t)
    LEAFS_OUT.parent.mkdir(exist_ok=True)
    lf.to_csv(LEAFS_OUT, index=False)
    show = ["season", "N", "GA", "volume", "quality", "goalie", "goalie_low", "goalie_high", "total"]
    print("\nLeafs (goals above average; ranks out of 32, 1 = best):")
    print(lf[show + ["rank_volume", "rank_quality", "rank_goalie", "rank_total"]].round(1).to_string(index=False))
    split_plot(t)
    print(f"\nWrote {OUT}, {LEAFS_OUT} and {PLOT_OUT}")


if __name__ == "__main__":
    main()
