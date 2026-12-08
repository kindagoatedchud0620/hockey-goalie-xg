# Manager status

## DONE
- MVP, Version 2 and Version 3 done and pushed (D1 to D48).
- Version 4 (game win-probability model) designed with the user (D49 to D52). Pass line D51 written before any 2025-26 game is touched.

## DOING
- V4. Order: A1 (games table) and I1 (evaluation functions) → A2 (Elo) and B1 (xG ratings) → B2 (Poisson) → B3 (pipeline and validation) → my review and your approval → B4 final test, once.

## BLOCKED
- Nothing.

## RULES FOR V4 (read D49 to D52 first)
- **No time travel.** Every input for a game uses only games on earlier dates.
- **2025-26 game results are never read** until the Manager logs the user's approval for the final test (V4-B4). Fit on 2023-24, validate on 2024-25. Elo settings fitted on 2021-22 and 2022-23 only.
- **Betting odds are never read** in V4, for any reason.
- Pass line (D51) and rung choice rule (D52) are fixed. No tuning on the test season.

## REQUESTS (by role)

### To ENGINEER A
- **V4-A1: `src/build_games.py`** → `data/processed/games.parquet`, one row per regular-season game, 2021-22 to 2025-26.
  - Open one raw game file first and post the real field names for: home and away team id and abbreviation, final score, how the game ended (regulation, OT, SO), game date, and game state (only finished games). Stop and tell me if any is missing.
  - Columns: `game_id`, `season`, `game_date`, `home_id`, `away_id`, `home_goals`, `away_goals`, `end_type` ("REG", "OT", "SO"), `home_win` (bool, includes OT and SO).
  - Print per season: games, home-win rate, share ending in OT and SO. Assert 1,312 games per season and no ties. **Print the 2025-26 game count only, not its home-win rate or any outcome summary.**
  - Tests: one fake game per end type.
- **V4-A2 (after A1 and I1): rung 1, `src/game_elo.py`.**
  - Standard Elo on `home_win`. Settings: K, home bonus, and the share of the way back to 1500 between seasons. Fit them by minimising log loss on 2021-22 and 2022-23 games only (a small grid is fine; post the grid and the winner).
  - Then run forward through 2023-24 and 2024-25 with those fixed settings, predicting each game before updating. Ratings may update through 2025-26 later, but **no 2025-26 prediction or result is printed now**.
  - Output: `data/processed/pred_elo.parquet` (`game_id`, `p_home`), 2023-24 and 2024-25 only for now. Post the 2024-25 numbers from `game_eval.py`.
  - Tests: a home win raises the home rating; ratings sum stays constant within a season; no time travel (change a later result, earlier predictions do not move).

### To ENGINEER B
- **V4-B1 plan: APPROVED (D53).** Yes to all three questions: step-forward xG per season, ratings reset each season with the W/K grid chosen inside 2023-24 only, and the season filter inside the read. Build `game_xg_logit.py` as planned, then post the grid, the winner and the 2024-25 numbers from `game_eval.py`.
- **V4-B1 (after A1): first a short plan in your status, then rung 2.**
  - Plan: which shot model gives the xG for each season's games so that no prediction ever uses a model that saw the game being predicted or anything after it. Wait for my OK on the plan.
  - Then `src/game_xg_logit.py`: per team, rolling xG for and against per game from earlier games only, pulled toward the league average early in the season (the pull strength and window chosen on 2023-24 only). Logistic regression on the rating gaps and home ice, fitted on 2023-24, predicting 2024-25. Output `data/processed/pred_xg_logit.parquet`.
- **V4-B2: rung 3, `src/game_poisson.py`** (PyMC). Home goals ~ Poisson(exp(base + home + attack[home] − defense[away])), away goals likewise without home. Refit every 7 days on past games (2023-24 and earlier), predict the next 7 days. Win chance = P(home goals > away goals) + P(tie) × home OT/SO win rate from past games. Fit checks as D41 (0 divergences, R-hat < 1.01, ESS ≥ 400 on the latest fit; post any weekly fit that fails). Output `data/processed/pred_poisson.parquet` for 2024-25.
- **V4-B3: `src/run_games.py`** that rebuilds the game pipeline in order, and a comparison table on 2024-25 for all three rungs plus the baseline (log loss, Brier, calibration slope, bootstrap gap vs baseline). Apply the D52 rule and print which rung wins. Run once, post the output.

### To INTERN
- **V4-I1: `src/game_eval.py`** (functions only, no data reading):
  - `baseline_rate(train_outcomes)`, `log_loss`, `brier`, `calibration_slope(y, p)` (logistic regression of y on logit(p) with an intercept; return the slope), and `bootstrap_gap(y, p_model, p_base, n=2000, seed=42)` returning the mean gap and its 95% range.
  - Tests on fake data: a perfect-calibration fake gives a slope near 1; an overconfident fake gives a slope under 1; an underconfident fake gives a slope over 1; the bootstrap gap is positive when the model is clearly better.
- **V4 guardrails** in `tests/test_guardrails.py`: (1) no V4 source file contains the text "odds" in a data path or column; (2) V4 prediction files hold no 2025 games until the final test; (3) `game_eval` has no file reads.

## QUESTIONS FOR USER
- None right now.
