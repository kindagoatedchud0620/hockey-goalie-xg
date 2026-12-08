"""V4-B4 (D54, D55): the one-time game-model final test on the held-out season (2025-26), plus a rehearsal.

  python src/final_test_games.py --rehearsal             the SAME code with 2024-25 as the test season, fitted on
                                                         2023-24. Must reproduce the validation numbers. Safe to repeat.
  python src/final_test_games.py --confirm-user-approved the real run. Needs the line "D55 condition met" in
                                                         docs/DECISIONS.md. Runs once, ever (guard file).

Recipe (D54, frozen): xG logistic with W = 40, K = 20, ratings reset each season; past-game xG from predictions_oos.parquet
(2025 rows = the final shot recipe train2022-2023_cal2024); logistic refitted on all earlier fit seasons; every test-season
game predicted once. Elo (settings frozen from 2021-22 and 2022-23, carried through all earlier games) and Poisson (weekly
refits from 2023-24 on) run in the same pass and are REPORTED, not chosen. D51 pass line applies to the chosen rung.
Crash rule (as D28): if the real run dies before any result is printed or written, nothing was seen and the Manager may
allow one rerun after a logged fix; once any result is shown, there is no rerun.
"""
import argparse
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import game_elo
import game_eval as ev
import game_poisson as gp
import game_xg_logit as gx
from build_games import OUT as GAMES_PATH, load_games_dev

ROOT = Path(__file__).resolve().parent.parent
W, K = 40, 20                         # frozen (D54)
FIT_START_SEASON = 2023              # xG ratings, logistic and Poisson start here
HELD_OUT = 2025
REPORTS = ROOT / "reports"
GUARD_FILE = "final_test_games.txt"
DECISIONS = ROOT / "docs" / "DECISIONS.md"
PRED_OUT = ROOT / "data" / "processed" / "pred_final_games.parquet"
CHOSEN = "xG logistic (rung 2)"
SLOPE_BAND = (0.8, 1.2)               # D51
# Validation numbers (D54, 2024-25, five decimals). The rehearsal must reproduce them.
EXPECTED = {"Elo (rung 1)": dict(log_loss=0.67284, brier=0.24006, slope=0.77479),
            "xG logistic (rung 2)": dict(log_loss=0.66925, brier=0.23843, slope=0.85897),
            "Poisson (rung 3)": dict(log_loss=0.66777, brier=0.23765, slope=1.08620)}


def d55_condition_met(text: str) -> bool:
    """True if some line says "D55 condition met" outside quotation marks (the D55 entry itself quotes the phrase)."""
    return any("D55 condition met" in line and '"D55 condition met"' not in line for line in text.splitlines())


def load_final_games(path=GAMES_PATH):
    """All seasons, including the held-out one. ONLY the real run calls this."""
    return pd.read_parquet(path)


def predict_season(games, xg, test_season, fit_seasons, elo_settings, with_poisson=True, verbose=True):
    """The recipe. games: every season up to test_season (2021 on). xg: Series indexed (game_id, team) = xG against that team.
    Returns (test-season games with p_elo, p_xg, p_poisson; baseline rate)."""
    test = games[games["season"] == test_season].sort_values(["game_date", "game_id"]).copy()
    # rung 1: Elo, settings frozen, one pass through every earlier game, each predicted before its result is used
    g = games.sort_values(["game_date", "game_id"])
    p, _ = game_elo.run_elo(g, elo_settings["K"], elo_settings["HOME"], elo_settings["REVERT"])
    test["p_elo"] = pd.Series(p, index=g.index).loc[test.index].to_numpy()
    # rung 2: xG ratings (reset each season) + logistic fitted on the fit seasons only
    gxg = games[games["season"] >= FIT_START_SEASON]
    tg = gx.add_ratings(gx.team_games(gxg, xg), W, K)
    F = gx.features(gxg, tg)
    fit_games = gxg[gxg["season"].isin(fit_seasons)]
    model = gx.fit_logit(F.loc[fit_games["game_id"]], fit_games["home_win"])
    test["p_xg"] = model.predict_proba(F.loc[test["game_id"]])[:, 1]
    if verbose:
        print(f"xG logistic fitted on {len(fit_games)} games of seasons {list(fit_seasons)}: intercept {model.intercept_[0]:+.4f}, "
              f"home_exp {model.coef_[0][0]:+.4f}, away_exp {model.coef_[0][1]:+.4f}")
    # rung 3: Poisson, weekly refits on past games from 2023-24 on
    if with_poisson:
        pp, log = gp.weekly_predictions(gp.regulation_goals(gxg), test_season, verbose=verbose)
        test = test.merge(pp.rename(columns={"p_home": "p_poisson"}), on="game_id", how="left")
        assert test["p_poisson"].notna().all()
        test.attrs["poisson_fits_pass"] = (int(log["pass"].sum()), len(log))
    base = ev.baseline_rate(fit_games["home_win"])  # D54: the home-win rate of the games the recipe is fitted on
    return test, base


def score_table(test, base, with_poisson=True):
    y = test["home_win"].to_numpy(int)
    pb = np.full(len(y), base)
    rungs = [("Elo (rung 1)", "p_elo"), (CHOSEN, "p_xg")] + ([("Poisson (rung 3)", "p_poisson")] if with_poisson else [])
    rows = [{"model": f"baseline (always {base:.4f})", "log_loss": ev.log_loss(y, pb), "brier": ev.brier(y, pb),
             "slope": np.nan, "gap": 0.0, "gap_low": np.nan, "gap_high": np.nan}]
    for name, col in rungs:
        pr = test[col].to_numpy()
        gap, lo, hi = ev.bootstrap_gap(y, pr, pb)
        rows.append({"model": name, "log_loss": ev.log_loss(y, pr), "brier": ev.brier(y, pr),
                     "slope": ev.calibration_slope(y, pr), "gap": gap, "gap_low": lo, "gap_high": hi})
    return pd.DataFrame(rows)


def pass_line(table):
    """D51 on the chosen rung. 1: log loss below baseline AND the 95% range of the gap entirely above 0. 2: slope within the band."""
    r = table[table["model"] == CHOSEN].iloc[0]
    base_ll = table.iloc[0]["log_loss"]
    c1 = bool(r["log_loss"] < base_ll and r["gap_low"] > 0)
    c2 = bool(SLOPE_BAND[0] <= r["slope"] <= SLOPE_BAND[1])
    lines = [f"D51.1 beats the baseline: log loss {r['log_loss']:.5f} vs {base_ll:.5f}, gap {r['gap']:+.5f}, 95% range {r['gap_low']:+.5f} to {r['gap_high']:+.5f} -> {'PASS' if c1 else 'FAIL'}",
             f"D51.2 honest confidence: calibration slope {r['slope']:.3f} in {SLOPE_BAND} -> {'PASS' if c2 else 'FAIL'}",
             f"D51 PASS LINE ({CHOSEN}): {'PASS' if c1 and c2 else 'FAIL'}"]
    return lines, c1 and c2


def show(table):
    pd.set_option("display.width", 170)
    return table.round(5).to_string(index=False)


def rehearsal(games_path=GAMES_PATH, oos_path=gx.OOS, with_poisson=True, expected=EXPECTED):
    """2024-25 as the test season, fitted on 2023-24, through the very same predict_season(). Dev data only."""
    games = load_games_dev(games_path)
    xg = gx.load_xg(oos_path)  # seasons 2023 and 2024 only
    settings, _ = game_elo.fit_settings(games)
    test, base = predict_season(games, xg, 2024, (2023,), settings, with_poisson)
    table = score_table(test, base, with_poisson)
    print(f"\nREHEARSAL, test season 2024-25, {len(test)} games (this is NOT the final test)")
    print(show(table))
    print("\nD51 on the rehearsal, for information:")
    print("\n".join(pass_line(table)[0]))
    bad = []
    for name, want in expected.items():
        row = table[table["model"] == name]
        if row.empty:
            continue
        for k, v in want.items():
            got = float(row.iloc[0][k])
            if abs(round(got, 5) - v) > 1e-9:
                bad.append(f"{name} {k}: rebuilt {got:.5f}, validation {v}")
    if bad:
        sys.exit("REHEARSAL MISMATCH, do not run the final test:\n" + "\n".join(bad))
    print("\nREHEARSAL REPRODUCES the 2024-25 validation numbers (log loss, Brier, slope for every rung): OK")
    return table


def real_run(report_dir=REPORTS, games_path=GAMES_PATH, oos_path=gx.OOS, decisions=DECISIONS, pred_out=PRED_OUT,
             with_poisson=True, elo_settings=None):
    if not d55_condition_met(Path(decisions).read_text()):
        sys.exit('STOP: the line "D55 condition met" is not in DECISIONS.md. The user\'s condition is not confirmed. Not running.')
    guard = os.path.join(report_dir, GUARD_FILE)
    try:  # atomic create BEFORE any held-out data is loaded. A crash still leaves the file.
        f = open(guard, "x")
    except FileExistsError:
        sys.exit(f"STOP: {guard} exists. The final test runs exactly once. Not running again.")
    with f:
        f.write("GAME FINAL TEST STARTED. If this is the only line, the run crashed before results. Tell the Manager. Do NOT re-run.\n")
    games = load_final_games(games_path)
    xg = gx.load_xg(oos_path, seasons=(2023, 2024, HELD_OUT))
    elo_settings_given = elo_settings is not None  # tests on fake data pass their own settings (and fewer games)
    if elo_settings is None:
        elo_settings, _ = game_elo.fit_settings(games[games["season"] < HELD_OUT])  # fitted on 2021-22 and 2022-23 only
    test, base = predict_season(games, xg, HELD_OUT, (2023, 2024), elo_settings, with_poisson)
    assert len(test) == 1312 or elo_settings_given, "unexpected number of held-out games"
    table = score_table(test, base, with_poisson)
    lines = [f"GAME-MODEL FINAL TEST, held-out season 2025-26 (D54 recipe, D51 pass line), {len(test)} games",
             f"actual home-win rate {test['home_win'].mean():.4f}; baseline = 2023-26 fit-season rate {base:.4f}", "",
             show(table), ""]
    lines += pass_line(table)[0]
    if with_poisson:
        ok, n = test.attrs["poisson_fits_pass"]
        lines.append(f"Poisson weekly fits passing D41 checks: {ok} of {n}")
    text = "\n".join(lines)
    with open(guard, "w") as f:
        f.write(text + "\n")
    test[["game_id", "p_elo", "p_xg"] + (["p_poisson"] if with_poisson else [])].to_parquet(pred_out, index=False)
    print(text)
    print(f"\nwrote {guard} and {pred_out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--confirm-user-approved", action="store_true")
    a = ap.parse_args()
    if a.rehearsal == a.confirm_user_approved:
        sys.exit("Give exactly one of --rehearsal or --confirm-user-approved.")
    rehearsal() if a.rehearsal else real_run()
