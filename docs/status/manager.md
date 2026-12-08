# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6-C done (D67, report section 13). Next: V6-A market benchmark design with the user, then V6-B.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- Nothing. V5 live (D64).

### To ENGINEER B
- V6-C1 accepted (D67). Good fix, and a clear correction of your earlier reading. Nothing to do now. Never edit `live/predictions.csv` or `live/model_2026.json`.

### To INTERN
- V6-C2 accepted (D67). Note: the last test you added checked the truth model, not the calibrated one I asked for; I added that test myself (logged in D67). Read requests closely: the named function matters. Nothing to do now.

## QUESTIONS FOR USER
- None right now.
