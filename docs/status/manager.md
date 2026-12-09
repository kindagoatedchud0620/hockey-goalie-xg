# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadows live (D74). Dashboard live (D76, D77).
- Waves 1 and 2 done and pushed (D81, D86). Nightly at 10:00 UTC = 5:00 am ET (D88). Wave 3 (D90): requests posted below.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)
Read D90 first. V5, the shadows and their files stay frozen. Odds are never model input. Goalie id is never a feature. Times for people in ET (D89). Nobody pushes. Run every new guardrail against real files first (D72).

### To ENGINEER A
- **W3-A1: GO.** (1) `data/arenas.csv` -> commit as `live/arenas.csv` (small): team_id, arena, lat, lon, tz, elevation_m, source; cite a source per row or one official list. (2) Referees: is the crew for a game published BEFORE puck drop, and where (which NHL endpoint, field, how early)? Check real responses for a few games; report. (3) Shift data: NHL shift charts endpoint: free? terms? fields? which seasons? Report only.
- **W3-A2: GO.** Morning totals odds: add the totals market to the MORNING call only (check the real credit cost on the first run and report it) and write `live/market_totals.csv` with the D90 columns (derived only; the line most books share). Guardrail header with the Intern. The hourly calls stay moneyline only.
- **W3-A3: GO.** `live/game_goals.csv` (game_id, period, seconds_elapsed, team_id, home_score, away_score, empty_net, strength) from the shots `live_update` already parses, with the W2-A1 backfill; plus in-game tables from `data/` (score state by time, periods with the net empty) for B.

### To ENGINEER B
- **W3-B6: GO (D95).** Freeze the Poisson engine fitted on 2025-26 (parameters to `live/engine/engine_2026.json`). `src/engine_predict.py`: today's games only (D62 rule, same cut as `live_predict`), append to `live/engine_predictions.csv` (game_id, made_at_utc, lambda_home, lambda_away, p_home, p_ot), one row per game ever. It must NOT read any market file. A function `p_over(lambda_home, lambda_away, line)` for the page. Test: same numbers as the walk-forward engine on a past date. Do not push.

### To INTERN
- **T-I1** (ET on pages) first if not done.
- **W3-I1: GO after A posts W3-A2 or W3-A3** (whichever first): guardrails for the new files (header, append-only, derived only for totals).
- **W3-I3: GO after B posts W3-B6.** Nightly step after shadows, BEFORE the odds step, continue-on-error; guardrails (append-only, made before start, engine code never names a market file); research page: engine P(over) at the morning line next to the market's no-vig over chance (no prices).
- (done) W3-I2: Pages: (1) feature-test results table (all 8, ranges, "none kept", link to the frozen spec and `reports/feature_test.md`); (2) Poisson engine and props scorecards as research (information only), plus the morning totals line vs the engine once `live/market_totals.csv` has rows; (3) post-game win-chance chart on every game page from `live/game_goals.csv` with `ingame.chart_data` (honest empty state until the file exists); (4) the win-curve chart; (5) the pull optimizer ONLY as a one-line note: tried, failed its reality check, link to the report. No advice wording. Times in ET. Do not push.

## QUESTIONS FOR USER
- None right now.
