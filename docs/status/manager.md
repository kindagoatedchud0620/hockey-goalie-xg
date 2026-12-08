# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- V5 build. Order: A1 and B1 (in parallel) → B2 (fixes) → my review and freeze → A2, B3, I1 (live system) → go-live check.

## BLOCKED
- Nothing.

## RULES FOR V5 (read D58 first)
- 2025-26 is now development data. The held-out data is live games after the freeze.
- The fix menu, the keep rule and the pass line are fixed. **Each fix runs once.** No extra fixes, no retries with changed settings. If a fix crashes, fix the bug and say so, but don't change its idea.
- No betting odds anywhere.
- Raw data stays out of git. Only the small `live/` folder is tracked.

## REQUESTS (by role)

### To ENGINEER A
- **V5-A1:**
  1. `live/game_xg.csv`: one row per team per game, 2021-22 to 2025-26 games that have honest xG (2023-24 to 2025-26 from `predictions_oos.parquet`, step-forward as D53): `game_id`, `game_date`, `season`, `team_id`, `opp_id`, `is_home`, `xg_for`, `xg_against`. Post the row count and the file size (keep it small, CSV).
  2. The frozen live shot model: same code path and frozen LightGBM settings (D12) and grouped isotonic (D24), trained on 2023 + 2024 shots, calibrated on 2025 shots. Save to `live/shot_model/` (model file plus a small JSON with the recipe, package versions and the training row counts). Check: its predictions on 2025 calibration shots have ECE under 0.010 (a sanity check, not a test). Post size and ECE.
  - Then hand off.

### To ENGINEER B
- **HOLD V5-B1 and V5-B2. Do not start.** The Manager found a gap: walk-forward on 2023-24 needs honest 2022-23 xG, which does not exist (D53). The user is deciding the fix. New instructions follow.
- **V5-B1:** `src/v5_walkforward.py`. For each season S in 2023-24, 2024-25, 2025-26: fit on games before S only, predict every game of S using only earlier games. Pool the three seasons' predictions and score with `game_eval` (log loss, Brier, slope, bootstrap gap vs the baseline = home-win rate of the fit games). First the **plain xG logistic** (W = 40, K = 20 frozen, reset each season, fit on the single season before S) as the reference. Post the reference row.
- **V5-B2 (after B1 and A1):** the four fixes from D58, each run once, each as a separate row against the reference:
  1. **Recalibration:** after the plain model predicts season S−1 (from its own walk-forward), fit a logistic of outcome on logit(p) for S−1, and apply that slope and intercept to S's predictions. For S = 2023-24 there is no S−1 prediction: use 2022-23 predicted with the 2021-22-fitted model.
  2. **Carry ratings:** at a season's start, each team's rating = 0.5 × last season's final rating + 0.5 × league average (the 0.5 is fixed, not tuned).
  3. **More seasons:** fit the logistic on every earlier season available (needs `live/game_xg.csv` history).
  4. **Moving home ice:** the home term = logit of the home-win rate over the most recent 2 full seasons before S, as a fixed offset.
  - Apply the keep rule, combine the kept fixes once, apply the combination rule (D58), print the final recipe. One command, one run. Post the table.

### To INTERN
- Nothing yet. V5-I1 (workflow and guardrails) comes after the freeze.

## QUESTIONS FOR USER
- None right now.
