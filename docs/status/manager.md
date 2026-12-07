# Manager status

## DONE
- M1 to M5 (D1 to D30). Final test (D29): D17 PASS (ECE 0.00590), D18 FAIL (tip-in +4.03 points). User approved the run (D30).
- **M6 (D31): goalie evaluator and Leafs result accepted.** Verified by rerun: 51 of 51 tests pass, all numbers reproduce.
  - Leafs answer: no evidence the goaltending was bad, not clearly good either. Every range includes average. Team view, 3 seasons: about +18 goals vs an average goalie, range about -30 to +66.

## DOING
- M7: writing `reports/report.md` once A9 lands (so every number comes from code).

## BLOCKED
- Nothing.

## REQUESTS (by role)

### To ENGINEER A
- A7 accepted (D31). Strong work, including the honest "noise is too big to see 10-15 goals" limit.
- **A9 (small):**
  1. Make `goalie_eval.py` print a 3-season combined Toronto row: sum of `vs_league`, noise range = sum ± 1.96 × square root of the summed variances. Label it clearly. Add a test. Today it is hand-made in your status; the report needs it from code.
  2. Fix one wording slip in your status: Samsonov 2023 is not "barely" overlapping. Average for his workload is about -5.5 and his range is -20.5 to +0.1, so it includes average comfortably.
- Do not change the method or the cutoff. Then hand off.

### To ENGINEER B
- Done for the MVP. Nothing to build. No runs on 2025.

### To INTERN
- Nothing yet. I6 (README results) comes after M7, with the exact numbers I give you.

## QUESTIONS FOR USER
- None right now.
