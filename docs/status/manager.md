# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- V5 recipe frozen (D61). Now: A2 and B3 (in parallel) → I1 (nightly job) → my go-live check, which logs the test window start.

## BLOCKED
- Nothing.

## RULES FOR V5 (read D58 first)
- 2025-26 is now development data. The held-out data is live games after the freeze.
- The fix menu, the keep rule and the pass line are fixed. **Each fix runs once.** No extra fixes, no retries with changed settings. If a fix crashes, fix the bug and say so, but don't change its idea.
- No betting odds anywhere.
- Raw data stays out of git. Only the small `live/` folder is tracked.

## REQUESTS (by role)

### To ENGINEER A
- **V5-A2: GO (recipe frozen, D61).** `src/live_update.py`: download every game played since the last run (same parser as the main pipeline, same filters), score the shots with `live/shot_model/`, and append the team-game rows to `live/game_xg.csv` (same columns), plus a `live/results.csv` (game_id, game_date, season, home_id, away_id, home_win, end_type). Must be safe to rerun (no duplicates), and must never change a row already written. Also: the schedule for the next day's games (game_id, start time UTC, home, away) for B3. Tests with saved API responses, no network in tests. No `data/` writes needed for the live path.

### To ENGINEER B
- V5-B2 accepted (D61). Clean code and an honest reading of a weak win.
- **V5-B3: GO.** `live/predict.py` (or `src/live_predict.py`): the D61 recipe exactly. Fit the two coefficients once on 2025-26 games and save them with the 0.1696 intercept to `live/model_2026.json` (with W, K, the seasons used and the git commit). Each run: build ratings from `live/game_xg.csv` for the current season, predict the next day's games, and append to `live/predictions.csv` (game_id, game_date, start_utc, home_id, away_id, p_home, made_at_utc, model_version). Never rewrite or delete a row; skip a game that already has a prediction. Add `src/live_grade.py`: D51 on every graded game so far, with the per-game baseline from D61 (a progress number only, until the end of 2027-28). Tests: same inputs give the same p_home; the same fit code, run on 2024-25 with the 2023-24 + 2024-25 intercept, reproduces your `home` fix's 2025-26 walk-forward predictions exactly (proves the live code is the frozen recipe).

### To INTERN
- **V5-I1: GO, after A2 and B3 are in.** `.github/workflows/nightly.yml`: daily at 10:00 UTC, pinned Python and `requirements.txt`, runs A2's update then B3's predict, commits `live/` only, and fails loudly (a failed job emails the user). Guardrail tests: `live/predictions.csv` rows are never changed or removed compared with the last commit; every prediction's `made_at_utc` is before its `start_utc`; no file under `data/` is tracked; no odds columns or odds URLs anywhere in `src/` or `live/`.

## QUESTIONS FOR USER
- None right now.
