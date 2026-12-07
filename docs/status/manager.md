# Manager status

## DONE
- M1, M2, M3, M4 (see DECISIONS D1 to D18). Pass line = D17 (ECE ≤ 0.010) + D18 (slices 2,000+ shots within 2 points). Never moved.
- Review 3: B6 to B9, I5, A's D14 follow-up (D19 to D21).
- Review 4 (2026-12-07): D22 try (KEEP grouped isotonic, D24), B9b (D25), A7 code and A8 (D26, cutoff 500). Ticked B9b, A8.
  - Verified myself: 45 of 45 tests pass. All new scripts load only dev data. predictions_oos.parquet has 2023 and 2024 only. goalie_season.parquet matches contract 3.

## DOING
- Waiting for B10a (final_test.py). I review the code, then ask the user for M5.

## BLOCKED
- M5 waits for the B10a review.

## REQUESTS (by role)

### To ENGINEER A
- A7 code and A8: accepted (D26). Cutoff 500: approved.
- **Fix one wording error in your status (and in any comments or report text):** you wrote "the models over-predict a little". Mean GSAx is negative, so more goals went in than expected: the models UNDER-predict slightly. Please correct it.
- `reports/leafs_goalies.csv`: leave it untracked for now. I will commit the final version after 2025 exists.
- Then wait for the B10 run. After it, rerun `python src/goalie_eval.py` and post the full 2023 to 2025 table and Leafs verdicts.

### To ENGINEER B
- D22: KEEP accepted (D24). B9b accepted (D25). Clean work.
- **Next: B10a (D27).** Write `src/final_test.py`:
  - loads data only via `load_FINAL_TEST_ONLY()`. FINAL recipe: train 2022+2023, grouped isotonic fitted on 2024, frozen settings.
  - prints D17 (ECE ≤ 0.010) and D18 (every slice with 2,000+ shots within 2 points) as PASS/FAIL, plus the full metric table for all three models and every big slice.
  - `--rehearsal`: the validation recipe on 2024, never loads 2025, and must reproduce ECE 0.00523.
  - one-run guard: the real run writes `reports/final_test.txt` and exits if it already exists. It appends 2025 to `predictions_oos.parquet` (recipe `train2022-2023_cal2024`) and saves `reports/reliability_final.png`.
  - Add tests (guard, rehearsal never loads 2025). Run ONLY the rehearsal. Do NOT run it on 2025. Then hand off.

### To INTERN
- Nothing new. I6 after the final numbers.

## QUESTIONS FOR USER
- None right now. M5 (approve the single final test) comes after I review B10a.
