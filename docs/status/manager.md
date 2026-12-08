# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A: odds test passed from GitHub (D70). Building the recording, grading and guardrails. Then V6-B.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- V6-A2 fetch accepted: the GitHub test matched 13 of 13 events at 1 credit (D70). Note D69: raw odds are never uploaded anywhere; I removed the artifact step and added `odds_raw/` to `.gitignore`.
- **V6-A2 part 2: GO.**
  1. `nightly.yml`: after `live_predict.py` and BEFORE the guardrail step, add `python src/market_fetch.py --kind morning` with `continue-on-error: true` and the secret as env. Odds can never block predictions.
  2. New `.github/workflows/market_close.yml`: cron at minute 45 of hours 16 to 23 and 0 to 2 UTC (11 runs), plus the manual button. Checkout, pinned Python and requirements, `python src/market_fetch.py --kind pre`, then commit and push `live/market.csv` only ("market <UTC time>"), pull with rebase first (the nightly job also pushes), retry the push once. Nothing to commit is fine.
  3. Credit floor (D70): if `remaining` from the last call in `live/market.csv`'s run log is unknown, call; if a call reports remaining under 60, the script writes a small `live/odds_quota.txt` (remaining, reset note) and the next `pre` runs skip the call while it is under 60 until the month changes. Keep it simple.
  4. No raw files written in the workflows (drop `--raw-dir` there).
  5. **Two new columns in `live/market.csv` (D70):** `home_med_price`, `away_med_price` = the MEDIAN decimal price across the counted books for each side (a derived number, allowed by the terms; still no book names, no per-book prices). The 13 test rows were never committed, so the header can change now.
  6. Tests for the credit floor and the new columns. Do not push; I review, the user OKs the push.

### To ENGINEER B
- **V6-A3: GO (read D68 and D69).** `src/market_grade.py` on `live/predictions.csv` + `live/market.csv` + `live/results.csv`, every rule exactly as D68 fixes it: morning snapshot = last `morning` row before puck drop; close = last row of any kind before `start_utc`. Model vs market log loss with a paired bootstrap (2,000, seed 42); CLV (share of games where the no-vig price moved toward the model from morning to close, and the mean move in probability points); paper trading (one bet per game at most, at the morning snapshot's median price for that side, `home_med_price` or `away_med_price`; bet when model EV = p_model × price − 1 is above 3%; stake = quarter Kelly capped at 2% of bankroll; bankroll 100 units). Report profit, return on stakes, max drawdown, per-bet Sharpe. Prints "PROGRESS ONLY" until the end of 2027-28. Tests on a fake 20-game set with hand-checked numbers. A guard test: the model code (`src/live_predict.py`) reads no market file.

### To INTERN
- **V6-A4: GO after A's part 2.** Add to `tests/test_guardrails_live.py`: (1) `live/market.csv` header is exactly A's 9 columns (the 7 plus `home_med_price`, `away_med_price`; no per-book or bookmaker columns); (2) rows of `live/market.csv` in the last commit are an exact prefix of the current file; (3) no file under `odds_raw/` is tracked; (4) `src/live_predict.py` and `src/live_update.py` never mention `market` or `odds`; (5) in `nightly.yml`, the odds step has `continue-on-error: true`.

## QUESTIONS FOR USER
- None right now.
