# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadow models designed (D73): building.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- V6-A2 accepted (D71). Nothing to do now.

### To ENGINEER B
- **V6-B1: GO (read D73 first).**
  1. `src/shadow_predict.py --fit` (once, refuses to overwrite): write `live/shadow/recal.json`, `more.json`, `elo.json` with everything needed to predict, plus the git commit and fit time.
     - recal: the main recipe's 2025-26 walk-forward predictions (the `home` fix) vs outcomes; logistic of y on logit(p); store a, b. Live p = expit(a + b·logit(p_main)), where p_main is computed fresh with `live/model_2026.json` (read only).
     - more: `fit_with_offset` on 2024-25 + 2025-26 games, intercept 0.16961 (same as V5).
     - elo: run the V4 frozen Elo (same code as `game_elo.py`) over every game in `games.parquet` to the end of 2025-26; store each team's rating after the season-start reversion for 2026-27 is NOT yet applied (say which); nightly, rebuild 2026-27 ratings from those plus `live/results.csv`, strictly earlier days.
  2. `python src/shadow_predict.py` (nightly): today's games only (New York date, same `--today` rule as `live_predict.py`), one row per game per model, appended to `live/shadow_predictions.csv` (game_id, model, p_home, made_at_utc). Skip pairs already written; never before-start violations; never touch V5 files.
  3. Replay tests: recal and more reproduce their walk-forward 2025-26 predictions when replayed with the 2024-25-era fits (same idea as your B3 test); elo reproduces `pred_elo.parquet` for 2024-25.
  4. `src/shadow_grade.py`: the D73 promotion rule (98.33% paired range, slope band), printing PROGRESS ONLY until the end of 2027-28.
  5. Do not push. Post when done.

### To INTERN
- **V6-B2: GO after B posts V6-B1.** (1) `nightly.yml`: after the main prediction and before the morning odds step, `python src/shadow_predict.py` with `continue-on-error: true`. (2) Guardrails in `tests/test_guardrails_live.py`: `live/shadow_predictions.csv` committed rows are an exact prefix of the current file; every shadow `made_at_utc` is before its game's `start_utc` (from `live/predictions.csv` or `live/schedule.csv`); `src/shadow_predict.py` opens `live/predictions.csv` and `live/model_2026.json` read-only (no write mode on them anywhere in `src/shadow_*.py`). **Run every guardrail against the real files before handing off (D72 lesson).**

## QUESTIONS FOR USER
- None right now.
