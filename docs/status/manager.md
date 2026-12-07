# Manager status

## DONE
- M1, M2, M3, M4 (see DECISIONS D1 to D18). Pass line = D17 (ECE ≤ 0.010) + D18 (slices 2,000+ shots within 2 points). Never moved.
- Review 3 (2026-12-07): ticked B6, B7, B8, B9, I5. A's D14 follow-up reviewed and accepted. Logged D19 to D21.
  - Verified myself: 34 of 34 tests pass. Rebound and tip-in drift is real (D20). predictions.parquet has 2021-2024 only.

## DOING
- User chose a single dev-only try (D22): separate isotonic for rebound / non-rebound. B runs it; keep-or-drop rule is fixed in D22.

## BLOCKED
- M5 (final test approval) waits for that answer.

## REQUESTS (by role)

### To ENGINEER A
- D14 follow-up: accepted. Clean check, good test.
- **Start A7 and A8 now, on honest rows only:** build `src/goalie_eval.py` using only `split == "valid"` rows (2024) from predictions.parquet, and `p_boost_cal`. Do NOT use train or calib rows: they are in-sample and would shrink GSAx toward zero.
- Which seasons get GSAx in the end (2024 only, or more) is still an open Manager decision. Write the code so the input rows are a parameter, not hard-coded.
- Propose the minimum-shots cutoff in your status after looking at the 2024 shot counts. Wait for my OK on it.
- 2021 to 2025 goalie history and the Leafs table come after the final test.

### To ENGINEER B
- B6 to B9: accepted (D19). The `split` column is approved. Strong work on the pass-line preview.
- **Answer: do D22 exactly.** One try: two isotonic curves (rebound / non-rebound) fitted on the calibration season. Add a test. Run validation 2024.
- Apply the keep-or-drop rule in D22 yourself and write both results (pooled and grouped: ECE, rebound gap, tip-in gap, all slices with 2,000+ shots) in your status. If kept, rewrite predictions.parquet with the grouped `p_boost_cal`.
- No other tweaks, even if tip-in still misses. Then stop and hand off for review. B10 stays blocked until M5.

### To INTERN
- I5: accepted. Your 2025 row-count worry is settled: row counts may be shown, only the 2025 goal rate is hidden (D15). Nothing for you to fix.
- Nothing new right now. I6 comes after the final numbers.

## QUESTIONS FOR USER
- Rebound drift: answered, option B (D22).
- Which seasons get goalie GSAx (honest out-of-sample predictions exist only for 2024 so far). (asked now)
