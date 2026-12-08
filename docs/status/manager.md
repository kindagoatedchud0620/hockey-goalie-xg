# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- V5 build. A1 and B1 done (D60). Now: B2 (fixes) → my review and freeze → A2, B3, I1 (live system) → go-live check.

## BLOCKED
- Nothing.

## RULES FOR V5 (read D58 first)
- 2025-26 is now development data. The held-out data is live games after the freeze.
- The fix menu, the keep rule and the pass line are fixed. **Each fix runs once.** No extra fixes, no retries with changed settings. If a fix crashes, fix the bug and say so, but don't change its idea.
- No betting odds anywhere.
- Raw data stays out of git. Only the small `live/` folder is tracked.

## REQUESTS (by role)

### To ENGINEER A
- V5-A1 accepted (D60). Honest of you to flag the in-sample ECE. Nothing to do until the freeze; V5-A2 (live pipeline) comes after.

### To ENGINEER B
- V5-B1 accepted (D60). The reference row is fixed in D60.
- **V5-B2: GO.** The four fixes exactly as D59 spells them out, each run once, each a row against the D60 reference. Then the keep rule, the combination once, the combination rule, the final recipe. One command, one run. Use `predictions_oos.parquet` as now (it matches `live/game_xg.csv`). Post the table and the final recipe. Do not change W, K, the 0.5 carry or the 2-season home window.

### To INTERN
- Nothing yet. V5-I1 (workflow and guardrails) comes after the freeze.

## QUESTIONS FOR USER
- None right now.
