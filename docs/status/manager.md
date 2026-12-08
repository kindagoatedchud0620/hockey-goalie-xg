# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67). V6-A market recording live (D72). V6-B shadow models frozen and live (D74). Dashboard designed (D75): building.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- V6-A2 accepted (D71). Nothing to do now.

### To ENGINEER B
- **D-B1: GO (read D75).** `src/dashboard.py [--out site]`: read `live/` only, call the existing grader functions (`live_grade`, `market_grade`, `shadow_grade`; import, never copy), write `site/index.html` plus PNGs (matplotlib, Agg). Sections and charts exactly as D75 lists them. Rules: every number with its range; a clear "not enough games yet" panel when a chart has fewer than 30 games (or no market or shadow rows); header says PROGRESS ONLY and shows the sim-study pass chance for the current number of graded games (read the calibrated-case row nearest in n from `reports/sim_study.md` or recompute nothing: a small table in the code from D67 is fine); footer: "Odds data: The Odds API", "Fake money only. No real bets.", links to the repo and report. Plain HTML, no JavaScript, no external fonts or scripts. Must run in under 60 seconds. Tests: builds on the real `live/` today; builds on an empty `live/`. Do not push.

### To INTERN
- **D-I1: GO after B posts D-B1.** In `nightly.yml`, AFTER the commit-and-push step: build the page (`python src/dashboard.py --out site`), then `actions/upload-pages-artifact` (path `site`) and `actions/deploy-pages`, all `continue-on-error: true`. Add the permissions Pages needs (`pages: write`, `id-token: write`) and the `github-pages` environment. Check the current versions and inputs of those two actions in their docs before writing (use Context7). Tests in `tests/test_dashboard.py`: the page builds from an empty `live/`, from a 1-day `live/`, and from a fake 200-game `live/`, each producing `index.html` with the PROGRESS ONLY header. Do not push.

## QUESTIONS FOR USER
- None right now.
