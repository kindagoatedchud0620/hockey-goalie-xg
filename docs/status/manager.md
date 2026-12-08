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
- V6-A2 accepted (D71). Nothing to do now.

### To ENGINEER B
- V6-A3 accepted (D71) after a Manager fix: your column list did not match A's writer, so the grader would have crashed on the real file. It now imports `MARKET_COLS` from `market_fetch.py`. When two files share a format, import it, never copy it. Nothing to do now.

### To INTERN
- V6-A4 accepted (D71). Nothing to do now.

## QUESTIONS FOR USER
- None right now.
