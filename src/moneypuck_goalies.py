"""Goalie-level MoneyPuck comparison (V2-A3, D39). Report-only; benchmark, never training input.

Runs build_goalie_season UNCHANGED twice on the same matched shots (2023, 2024): once with our
p_boost_cal, once with B's converted MoneyPuck number (p_moneypuck). Then compares the two.

Usage: python src/moneypuck_goalies.py   (needs compare_moneypuck.py to have written the converted file)
"""
from pathlib import Path

import pandas as pd

import goalie_eval as ge

ROOT = Path(__file__).resolve().parent.parent
CONVERTED = ROOT / "data" / "processed" / "moneypuck_converted.parquet"
OUT = ROOT / "reports" / "moneypuck_goalies_leafs.csv"
BIG_MOVE = 15  # places, D39


def compare_ranks(ours: pd.DataFrame, theirs: pd.DataFrame, big_move: int = BIG_MOVE):
    """Ranked goalies only. Returns the merged frame and, per season, Spearman and the big movers."""
    keep = ["goalie_id", "season", "shots_faced", "above_avg", "above_low", "above_high", "league_rank"]
    a, b = (x[x["league_rank"].notna()][keep] for x in (ours, theirs))
    m = a.merge(b, on=["goalie_id", "season", "shots_faced"], suffixes=("_ours", "_mp"), validate="one_to_one")
    m["move"] = (m["league_rank_mp"] - m["league_rank_ours"]).astype(int)  # + = MoneyPuck ranks them worse
    summary = m.groupby("season").apply(lambda h: pd.Series({
        "ranked": len(h), "spearman": h["above_avg_ours"].corr(h["above_avg_mp"], method="spearman"),
        "moved_15_plus": int((h["move"].abs() >= big_move).sum())}), include_groups=False)
    return m, summary


def main() -> None:
    m = pd.read_parquet(CONVERTED)
    assert set(m["season"]) <= {2023, 2024}, "the held-out season must never be here"
    ours = ge.build_goalie_season(m)  # P_COL is p_boost_cal
    theirs = ge.build_goalie_season(m.drop(columns="p_boost_cal").rename(columns={"p_moneypuck": "p_boost_cal"}))
    print(f"Same {len(m):,} matched shots both ways. Ranked = {ge.MIN_SHOTS}+ matched shots in the season.")
    for name, g in (("ours", ours), ("MoneyPuck converted", theirs)):
        print(f"  {name}: league mean GSAx per 100 shots " +
              ", ".join(f"{s} {100 * h['mu'].iloc[0]:+.3f}" for s, h in g.groupby("season")) +
              "; true-skill sd per 100 shots " +
              ", ".join(f"{s} {100 * h['tau2'].iloc[0] ** 0.5:.3f}" for s, h in g.groupby("season")))
    moved, summary = compare_ranks(ours, theirs)
    print("\nRank agreement on goals above the average goalie:\n", summary.round(3).to_string())

    big = moved[moved["move"].abs() >= BIG_MOVE].sort_values(["season", "move"])
    names = ge.goalie_names(set(big["goalie_id"]), sorted(big["season"].unique()))
    big.insert(0, "name", big["goalie_id"].map(names))
    print(f"\nGoalies who move {BIG_MOVE}+ places (move > 0 = MoneyPuck ranks them worse):\n",
          big[["name", "season", "shots_faced", "league_rank_ours", "league_rank_mp", "move",
               "above_avg_ours", "above_avg_mp"]].round(1).to_string(index=False))

    lt = [ge.leafs_table(g, m, ge.MIN_SHOTS) for g in (ours, theirs)]
    cols = ["name", "season", "tor_shots", "shots_faced", "above_avg", "above_low", "above_high", "league_rank", "verdict"]
    both = lt[0][cols].merge(lt[1][cols], on=["name", "season", "tor_shots", "shots_faced"],
                             suffixes=("_ours", "_mp")).sort_values(["season", "name"])
    both["verdict_changed"] = both["verdict_ours"] != both["verdict_mp"]
    OUT.parent.mkdir(exist_ok=True)
    both.to_csv(OUT, index=False)
    print("\nLeafs goalies under both (above_avg in goals, 95% range, rank, verdict):\n",
          both.round(1).to_string(index=False))
    print(f"\nLeafs verdicts that change: {int(both['verdict_changed'].sum())} of {len(both)}. Wrote {OUT}")


if __name__ == "__main__":
    main()
