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
- **W3-B2: GO (spec FROZEN in D91).** Run the feature test ONCE exactly as `docs/w3-feature-spec.md`; first prove the base reproduces the V5 walk-forward numbers exactly (D91). Write every result to `docs/TRIES.md` (8 rows, kept or not) plus the B3 research rows. Build v7cand only if a feature is kept. Report before any live wiring.
- (done) W3-B1: Post the exact spec of features 1 to 8 (and 9 if A says referees are known before puck drop): formula, windows, shrinkage, the "likely starter" rule, and proof each uses only earlier events. **Run nothing** until the Manager freezes it.
- **W3-B3: GO.** Poisson engine (ML, puck line, totals) on the walk-forward seasons, OT/shootout model, props (calibration only). Information only; no promotion.
- **W3-B4: GO after A posts W3-A3.** Win curves, post-game chart data, goalie-pull optimizer.
- **W3-B5: CANCELLED (D92).** No shift data.

### To INTERN
- **T-I1** (ET on pages) first if not done.
- **W3-I1: GO after A posts W3-A2 or W3-A3** (whichever first): guardrails for the new files (header, append-only, derived only for totals).
- **W3-I2: GO (D94).** Pages: (1) feature-test results table (all 8, ranges, "none kept", link to the frozen spec and `reports/feature_test.md`); (2) Poisson engine and props scorecards as research (information only), plus the morning totals line vs the engine once `live/market_totals.csv` has rows; (3) post-game win-chance chart on every game page from `live/game_goals.csv` with `ingame.chart_data` (honest empty state until the file exists); (4) the win-curve chart; (5) the pull optimizer ONLY as a one-line note: tried, failed its reality check, link to the report. No advice wording. Times in ET. Do not push.

## QUESTIONS FOR USER
- None right now.
