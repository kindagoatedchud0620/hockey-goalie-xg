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
- **W2-A1: GO.** One shared helper for NHL API calls (retries with growing waits, a clear error at the end); use it in the live scripts and `season_data.py`. Results backfill: if a day's results or xG rows are missing, the next run fills them. Predictions are never backfilled. Tests with a fake failing server.
- **W2-A2: GO.** (1) Does the live shot data (`live_update` / `game_xg`) keep which goalie was in net? Report only; if not, say how hard it would be to add. (2) `docs/data_manifest.txt`: SHA-256, size and file date for every file under `data/`, plus a script that checks it.
- **W2-A3: GO.** Per game day from `live/`: shots on goal per game, goal rate per shot, and the spread of team ratings; plus the same numbers' 1st to 99th percentile range over 2021-22 to 2025-26. A function B can call.

### To ENGINEER B
- **W2-B1: GO.** (1) `why_pick(game)`: the V5 logit split into intercept, home-rating term and away-rating term; the parts must add to the logit of the stored `p_home` (test to 1e-9 on the real predictions). (2) Monthly calibration table (games, slope, its 95% range) from `live_grade`. (3) Drift flags from A's W2-A3 (after A posts). (4) `reports/runs.csv` writer (script, settings, score, git commit, date), append-only; wire it into the training scripts without changing any result.

### To INTERN
- **W2-I1: GO.** CSS for phone and dark mode (follows the device setting); `site/feed.xml` (Atom, one entry per day of picks); `site/api/*.json` (predictions, shadows, season odds, no-vig market probability; NO prices; a test fails if any price column appears); nightly `ots upgrade live/stamps/*.ots` (continue-on-error; the stamp guardrail must still pass); `Dockerfile` (runs the tests); `.github/workflows/tests.yml` running pytest on pushes that change `src/`, `tests/` or `requirements.txt`. Check current versions in docs first (Context7).
- **W2-I2: GO after B posts W2-B1.** Plotly charts (pin `plotly`; copy `plotly.min.js` into `site/`; no CDN); team pages (32), game pages, Leafs page (goalie form only if A says the data has it); "why this pick" on game pages; monthly calibration chart and banner; drift panel. Honest empty states. Build stays under 60 seconds on a fake full season (1,344 games).

## QUESTIONS FOR USER
- None right now.
