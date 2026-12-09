# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadows live (D74). Dashboard live (D76, D77).
- Wave 1 done and pushed (D81). Wave 2 (D82): requests posted below.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)
Read D82 first. Nothing changes the V5 model, the shadows or their files. Odds are never model input. No prices in any public JSON. Nobody pushes. Run every new guardrail against the real `live/` files before posting (D72).

### To ENGINEER A
- **W2-A4: GO (D84).** `live/goalie_games.csv` from the shot rows `live_update` already parses: game_id, game_date, season, team_id (defending team), goalie_id, shots_against, goals_against, xg_against; one row per goalie per team-game; append-only; included in the backfill check. Run the guardrails against a real-data copy before posting. Do not push.

### To ENGINEER B
- **W2-B1: GO.** (1) `why_pick(game)`: the V5 logit split into intercept, home-rating term and away-rating term; the parts must add to the logit of the stored `p_home` (test to 1e-9 on the real predictions). (2) Monthly calibration table (games, slope, its 95% range) from `live_grade`. (3) Drift flags from A's W2-A3 (after A posts). (4) `reports/runs.csv` writer (script, settings, score, git commit, date), append-only; wire it into the training scripts without changing any result.

### To INTERN
- **W2-I3: GO.** Wire the index page's drift panel to `drift_flags.drift_flags(live)` (status, per-metric range, days outside, watch). Keep the honest "no data yet" state until `live/game_shots.csv` exists. One test on B's made-up shot data showing a watch. Do not push.
- **W2-I4: GO after A posts W2-A4.** Guardrail: append-only goalie file, and no model or prediction code reads it. Leafs page: each Toronto goalie's live goals saved above expected (goals expected minus goals allowed, with its shrunk value as in `goalie_eval`). Honest empty state.
- **T-I1: GO (D89).** On every page and in the feed, show times in Eastern: one helper (`zoneinfo` America/New_York) used at display time, e.g. "Dec 9, 7:00 pm ET". Do not change any stored file or the JSON API (they stay UTC). Test: a winter and a summer time both convert correctly (UTC−5 and UTC−4). Do not push.

## QUESTIONS FOR USER
- None right now.
