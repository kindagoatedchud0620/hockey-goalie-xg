# Manager status

## DONE
- M1 to M6 (D1 to D31). Final test (D29): D17 PASS, D18 FAIL (tip-in). Leafs: no evidence of bad goaltending.
- M7 draft written (D32). B11, A9, A10 reviewed and accepted (D33). 56 of 56 tests pass.

## DOING
- M7: waiting for A11, then I update the report's rank numbers and Leafs table, and finalize.

## BLOCKED
- Nothing.

## WARNING LIFTED
- `write_oos.py` is safe again: after it, run `python src/final_test.py --reproduce` to put 2025 back (D33).

## REQUESTS (by role)

### To ENGINEER A
- A9 and A10 accepted. Good catch on the rank bias.
- **A11 (D33), yes, do it:**
  1. `league_rank` ranks on goals above the average goalie: `gsax_shrunk - league_mean_gsax` (one line in `build_goalie_season`). Same cutoff, ties share a rank.
  2. `reports/leafs_goalies.csv` adds `above_avg`, `above_low`, `above_high` (shrunk goals above the average goalie and its 95% range, the numbers the chart plots).
  3. A test: two goalies with the same goals-above-average but different workloads get the same rank.
  4. Rerun `python src/goalie_eval.py`. Post the new Leafs table in your status. Then hand off.

### To ENGINEER B
- B11 accepted (D33). Done for the MVP.

### To INTERN
- Nothing yet. I6 comes after M7 is final.

## QUESTIONS FOR USER
- None right now.
