# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadows live (D74). Dashboard live (D76, D77).
- Wave 1 (D79): requests posted below.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)
Read D78 and D79 first. Nothing changes the V5 model, the shadows or their files. Odds are never model input. Nobody pushes.

### To ENGINEER A
- **W1-A1: GO.** In `src/season_data.py`: (1) current standings and the remaining regular-season schedule from the NHL API (check field names on a real response first); (2) the overtime share of 2021-22 to 2025-26 regular-season games (from our own data); (3) the current NHL draft-lottery rules (odds per position, how many draws, how far a team may move up), checked against the official NHL source; put the URL and date in the docstring. If you cannot find an official source, stop and say so. Tests on a saved small response.
- **W1-A2: GO.** Add `med_margin`, `home_best_price`, `away_best_price` to `market.csv` (derived only: no book names, no per-book rows). Update `MARKET_COLS`, the guardrail's exact header and the grader's column check together; old rows get blanks. Run the guardrails against the real `live/market.csv` before you post (D72 lesson).
- **W1-A3: GO.** Find a free public NHL pregame win-probability source whose terms allow use as a benchmark. Report source, terms, format. Do not build a scraper yet.

### To ENGINEER B
- **W1-B1: GO after A posts W1-A1.** `src/season_sim.py`: exactly as D79 (frozen V5 recipe with tonight's ratings, 100,000 seasons, seed 42, OT share from A, tie-breaks as D79, lottery from A). Writes `live/season_sim.csv` (append, one row per team per date). Self-check: the probabilities sum to the right counts (16 playoff teams, 1 Presidents' winner, 1 first pick). Under 5 minutes on the runner.
- **W1-B2: GO after A posts W1-A2.** `src/market_study.py`: line movement and steam flags (0.03), market-implied ratings, the best-price paper line beside the D68 one, and the three bias tests EXACTLY as D79. Without `--final` it prints PROGRESS ONLY numbers; `--final` refuses to run before the end of 2027-28.
- **W1-B3: GO.** `src/risk_lab.py` as D79 (simulated games only, seed 42), plus `brier_decomposition` in `game_eval.py` with a test on a hand-worked example. Deflated Sharpe reads its trial count from `docs/TRIES.md`.

### To INTERN
- **W1-I1: GO.** `docs/TRIES.md`: one line per model, feature menu item, test or study ever run (from DECISIONS, the reports and the status files), with result and D number. Count fails too. End with the total count.
- **W1-I2: GO after B posts W1-B1.** In `nightly.yml`, after the shadow step: season sim, then an OpenTimestamps stamp of `live/predictions.csv` into `live/stamps/<date>.ots` (check the client's current install and usage in its docs first). Both continue-on-error. Guardrails: the new files never change the prediction files; tests run against the real files.
- **W1-I3: GO after B posts W1-B2 and W1-B3.** Dashboard: season odds table and chart, market study (CLV as headline, line moves, margin, best-price line), risk lab charts, a Rules page (D51, D58, D68, D73, D79 copied), and the elo shadow shown as the "beat Elo" bar. Honest empty states as in D75.

## QUESTIONS FOR USER
- None right now.
