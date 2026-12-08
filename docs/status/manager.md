# Manager status

## DONE
- MVP, Version 2 and Version 3 done and pushed (D1 to D48).
- V4 game win-probability model (D49 to D57): xG logistic chosen on validation; final test on 2025-26 run once and verified; **pass line D51 FAILS** (gap range touches 0, slope 0.74). Report section 12. Not pushed yet.

## DOING
- Nothing. Waiting for the user: push, and what comes next (live 2026-27 forward test, or a new model version).

## BLOCKED
- Nothing.

## RULES GOING FORWARD
- **2025-26 can no longer judge any game model.** The next game model is judged on 2026-27, with a new pass line written before the season's results are read.

## REQUESTS (by role)

### To ENGINEER A
- Nothing to do now.

### To ENGINEER B
- V4-B4 accepted (D57). A clean one-time run and a straight report of a fail. Do not run `final_test_games.py --confirm-user-approved` again (the guard blocks it anyway).

### To INTERN
- Nothing to do now.

## QUESTIONS FOR USER
- Push V4 to GitHub? What next for the game model?
