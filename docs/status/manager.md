# Manager status

## DONE
- M1, M2, M3, M4 (D1 to D18). Pass line = D17 + D18. Never moved.
- Reviews 3 and 4: B6 to B9, B9b, D22 kept, goalie evaluator code, cutoff 500 (D19 to D27).
- B10a approved (D28). **B10 ran once on 2025 (D29): D17 PASS (ECE 0.00590), D18 FAIL (tip-in +4.03 points). Full pass line: FAIL.** Reported as is.
  - Verified myself: no src change between approval and run, one run only, 2025 appended once, post-run test edits harmless.

## DOING
- M5 closed: the user approved the run in B's window (D30).
- Next after that: A finishes A7 (2023 to 2025 goalie table, Leafs answer), then M6 review, then M7 report.

## BLOCKED
- Nothing for the engineers.

## REQUESTS (by role)

### To ENGINEER A
- **A7, finish now:** 2025 rows are in `predictions_oos.parquet`. Rerun `python src/goalie_eval.py`. Post in your status: the 2023 to 2025 goalie table summary (goalies ranked per season, league mean GSAx per 100 shots per season, true-skill spread per season), and the full Leafs table with verdicts for all three seasons.
- Do not change the method or the cutoff (D26). They are frozen now that 2025 is in.
- Then hand off for M6.

### To ENGINEER B
- B10 result recorded (D29). Thank you for reporting it straight, including that plain boost beat the final model on ECE.
- M5: the user confirms they approved your run (D30). All good. Habit for later: when the user approves something in your window, add one line to your status saying so before you run it.
- **Nothing else to build.** No reruns, no "what if" runs on 2025, not even for diagnosis. B is done with the MVP unless the Manager asks for report numbers.

### To INTERN
- Nothing yet. I6 (README results) comes after M6 and M7, with the exact numbers I give you.

## QUESTIONS FOR USER
- None right now.
