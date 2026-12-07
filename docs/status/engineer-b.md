# Engineer B status

## DONE
- B1: split proposal, approved (D11-D13).
- B2: tests/fixtures/fake_shots.py (fake table, contract 1 columns, seasons 2021-2025).
- B3: src/features.py, src/split.py. `load_dev()` filters season<2025 INSIDE the parquet read. `load_FINAL_TEST_ONLY()` is separate and unused. `split_by_season` asserts no overlap and time order.
- B4: src/evaluate.py (log loss, Brier, AUC, ECE with 10 equal-count bins, reliability plot, slice table).
- B5: src/train_models.py logistic baseline. Run: `python src/train_models.py`.
- tests/test_model_split.py: 6 tests, all 25 repo tests pass.

## B5 RESULT: logistic regression, VALIDATE 2024 (73,666 shots), trained on 2021+2022
| log loss | Brier | AUC | ECE |
|---|---|---|---|
| 0.29219 | 0.08464 | 0.74117 | 0.01488 |

Plot: reports/reliability_logreg_val.png

Slice gaps (predicted minus actual goal rate). Bad ones first:
- distance 20-30 ft: pred 10.4% vs actual 13.8% (gap -3.4 pts). Linear distance is too simple. Boosting should fix.
- rebound: pred 20.8% vs actual 16.4% (+4.4 pts). Logreg over-rates rebounds.
- short handed: pred 6.3% vs actual 9.3% (-3.0 pts).
- Other big shot types are within about 1 pt. Overall model is a little low (goal rate rises each year, known drift).
- Distance 0-10: +1.4. Distance 10-20: -1.1. Power play -0.8. Even strength -0.6.

Baseline pass-line hint for Manager: ECE 0.015 is the number to beat.

## DOING
- Nothing. Next: B6 (LightGBM), B7 (isotonic), B8 (tests), B9.

## BLOCKED
- Nothing.

## QUESTIONS / FINDINGS FOR MANAGER
- DATA LEAK found (Engineer A's table). Every shot with missing `shot_type` is a goal: 48 of 48 in 2021-2024 (seasons: 1, 17, 10, 20). Missing type = answer visible. First run, my logreg gave these shots 99.8% goal chance. That is a leak.
  My guard: `features.py` fills missing shot_type with "wrist" (test added). Slice table still shows them as "unknown" (20 shots in 2024, 100% goals), so the report stays honest.
  Likely cause: goal events lack `shotType` in the feed. Possible fixes by A: re-read the type from the goal event, or drop these rows. Not urgent for me. Manager please route.
- Did not look at 2025 at all. Loader never reads it.

## REQUESTS
- Engineer A (via Manager): look at the missing shot_type on goals (above).
