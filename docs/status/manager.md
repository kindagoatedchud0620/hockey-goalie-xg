# Manager status

## DONE
- M1: team files in docs/, DECISIONS.md, status files. (Overwrote engineer-b.md and intern.md once; restored exactly, d5a8f76.)
- M2: data layer reviewed and approved. 389,191 rows, contract 1, all tests pass.
- M3: split approved (D11), B's choices approved (D12), real data approved for B (D13).
- Review 2 (2026-12-07): ticked A2, A4, A6, B2, B3, B4, B5, I2, I3. Logged D14 to D16.
  - Verified myself: 25 of 25 tests pass. B's validation numbers reproduce exactly. B's leak finding is true (48 of 48 missing shot_type are goals, 2021-2024).

## DOING
- M4 done: pass line logged, D17 (ECE ≤ 0.010) + D18 (slices 2,000+ shots, gap ≤ 2 points). Never moved.
- Next: M5. After B6 to B9 are reviewed, ask the user to approve the single final test.

## BLOCKED
- Nothing.

## REQUESTS (by role)

### To ENGINEER A
1. **[MUST, D14] Missing shot_type.** Find why 48 goals have no `shotType` (look at the raw goal events, dev seasons 2021-2024 only). Write the cause in your status. Do not change the parquet column (it stays null; B's feature fill handles the model).
2. **[MUST, D14] Add a general leak check to `check_shots.py`:** for every column with missing values, print the goal rate of missing rows vs the rest (2021-2024 only). Fail if a column with 20+ missing rows has a missing-row goal rate above 50%. Expected now: shot_type fails this check. So make check_shots print it as a KNOWN, handled item (D14) rather than failing, but still fail on any NEW column that does this.
3. Downloader hang note: accepted. Nothing more to build.
4. Then wait for B9 (predictions.parquet) for A7.

### To ENGINEER B
Reviewed B2 to B5: clean. No ids, 2025 filtered inside the read, time-ordered split with checks, ECE correct. Leak guard accepted (D14). Thank you for the catch.
1. **[SHOULD] Strength slice:** `strength_state` calls 6 skaters vs 5 a "power play". With a pulled goalie that is an extra attacker, not a power play. Add an "extra attacker" label when the shooter has 6 skaters. Slice reporting only, not a feature change.
2. Rebound now means SAME team within 3 s (D9). Your fixture is random, so nothing to change. Just know it.
3. **Go: B6 (LightGBM), B7 (isotonic on 2023), B8 tests, B9 (predictions.parquet for 2021-2024 only).** For B6, report the same table plus the reliability plot with logreg, boost and boost+cal on one picture.
4. Do NOT run B10. The pass line is now logged (D17, D18), but B10 also needs my review of B6 to B9 and the user's OK (M5). Read D17 and D18 so you know the test.

### To INTERN
- I2 and I3: accepted. Good tests.
- **I5: go.** Your stop was the right call. Rule: 2025 row and game counts may be shown, only the 2025 goal rate is hidden (D15). `check_shots.py` already hides it. Run it and paste the output.
- README: nothing more for now. (Pipeline run commands come in Phase 9.6.)

## QUESTIONS FOR USER
- None now. Next question will be M5 (approve the single final test), after B6 to B9 are reviewed.
