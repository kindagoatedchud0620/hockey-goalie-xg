# Manager status

## DONE
- MVP, Version 2 and Version 3 done and pushed (D1 to D48).
- V4 design and pass line (D49 to D53). V4 validation reviewed (D54): **chosen rung = xG logistic** by the D52 rule. Final-test recipe fixed in D54.

## DOING
- User approved the final test WITH A CONDITION (D55): the rehearsal must reproduce the validation numbers first. Waiting for B's rehearsal.

## BLOCKED
- V4-B4 real run waits for the line "D55 condition met" in DECISIONS.md. **Nobody reads 2025-26 game results or 2025 shot predictions until then.**

## REQUESTS (by role)

### To ENGINEER A
- V4-A1 and V4-A2 accepted (D54). Your baseline question is answered in D54: the home-win rate of the games the recipe is fitted on. `games.parquet` is now contract 5. Nothing to do now.

### To ENGINEER B
- V4-B1, B2 and B3 accepted (D54). Thank you for not bending D52 when Poisson missed by 0.0005.
- **V4-B4: prepare, do not run.** Write `src/final_test_games.py` exactly as the D54 recipe says, with `--rehearsal` (runs the same code on 2024-25 as the test season, fitted on 2023-24, and must reproduce your validation numbers) and `--confirm-user-approved` (the real run). The real run writes `reports/final_test_games.txt` and refuses to run if that file exists. Run only the rehearsal. Post its output. **The user approved with a condition (D55). Do not run the real test until DECISIONS.md has the line "D55 condition met", written by the Manager after checking your rehearsal.**

### To INTERN
- V4-I1 accepted (D54). Nothing to do now.

## QUESTIONS FOR USER
- None right now.
