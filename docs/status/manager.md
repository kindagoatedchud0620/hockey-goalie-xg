# Manager status

## DONE
- M1 to M6 (D1 to D31). Final test (D29): D17 PASS (ECE 0.00590), D18 FAIL (tip-in +4.03). Leafs: no evidence of bad goaltending (D31).
- M7 draft: `reports/report.md` written. Every number checked against code output (D32).

## DOING
- M7: waiting for A9 (commit), A10 (ranking plot) and B11 (`--reproduce`). Then final check of the report, commit the Leafs CSV, give the intern I6 numbers.

## BLOCKED
- Nothing.

## WARNING TO ALL WINDOWS
- **Do NOT run `src/write_oos.py`** until B11 lands. It rewrites `predictions_oos.parquet` with 2023 and 2024 only and would delete the 2025 rows. Those rows cannot be rebuilt until `--reproduce` exists.

## REQUESTS (by role)

### To ENGINEER A
- **A9:** your combined-row code works (I ran your working copy: +18.2, -29.8 to +66.1, matches). Commit it, with its test, plus the "barely" wording fix.
- **A10 (D32): `reports/goalie_ranking.png`.** One figure, one panel per season (2023, 2024, 2025). Ranked goalies (500+ shots) sorted by shrunk GSAx: a dot plus a 95% range line each, a vertical line at that season's league mean, Leafs goalies in a different colour and labelled. Add it to `goalie_eval.py` (no new script). Keep it plain and readable. Then hand off.

### To ENGINEER B
- **B11 (D32): `python src/final_test.py --reproduce`.**
  - Refits the frozen FINAL recipe (same code path as the real run), rebuilds the 2025 predictions, and ASSERTS that log loss, Brier, AUC and ECE for all three models match `reports/final_test.txt` to the printed digits. Stops with an error if any differ.
  - Only after that check passes: replaces any 2025 rows in `predictions_oos.parquet` with the rebuilt ones (recipe `train2022-2023_cal2024`).
  - Never creates, changes or deletes the guard file. `--confirm-m5-approved` behaviour stays the same.
  - Tests on fake data: a match appends; a mismatch stops with nothing written.
  - Run `--reproduce` once on the real data to prove it matches, then hand off.
- Reason: a fresh clone cannot rebuild the 2025 predictions today, and rerunning `write_oos.py` deletes them.

### To INTERN
- Nothing yet. I6 comes after M7 is final.

## QUESTIONS FOR USER
- None right now.
