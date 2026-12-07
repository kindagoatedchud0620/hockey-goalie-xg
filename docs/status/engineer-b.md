# Engineer B status

## DONE
- B1: split proposal, approved (D11-D13).
- B2: tests/fixtures/fake_shots.py (fake table, contract 1 columns, seasons 2021-2025).
- B3: src/features.py, src/split.py. `load_dev()` filters season<2025 INSIDE the parquet read. `load_FINAL_TEST_ONLY()` is separate and unused. `split_by_season` asserts no overlap and time order.
- B4: src/evaluate.py (log loss, Brier, AUC, ECE with 10 equal-count bins, reliability plot, slice table).
- B5: src/train_models.py logistic baseline. Run: `python src/train_models.py`.
- tests/test_model_split.py: 6 tests, all 25 repo tests pass.

## DONE (this round)
- B6 LightGBM, B7 isotonic (src/calibrate.py), B8 tests (32 pass), B9 predictions.parquet (2021-2024 only, 316,666 rows).
- Fix: strength label "extra attacker" when shooter_skaters == 6 (test added).
- One command: `python src/train_models.py` (needs `brew install libomp` once, for LightGBM on Mac; I installed it).
- LightGBM frozen (D12): 15 leaves, min_child 100, lr 0.03, 400 rounds, seed 42. Chosen inside TRAIN (fit 2021, early-stop on 2022). All 6 grid cells within 0.0005 log loss.

## VALIDATE 2024 (73,666 shots). Train 2021+22, calibrate 2023.
| model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logreg | 0.29219 | 0.08464 | 0.74117 | 0.01488 |
| boost | 0.28801 | 0.08344 | 0.75015 | 0.00808 |
| boost + isotonic | 0.28788 | 0.08338 | 0.74965 | 0.00502 |

Plot: reports/reliability_val.png (all three models).
Slice gaps for boost+isotonic (pred minus actual): worst are rebound +4.3 pts (20.7% vs 16.4%), short handed -1.8, distance 0-10 +1.5, 10-30 about -0.9, deflected +3.9 (n=1265), tip-in +2.6. Others within 1 pt. Tiny-n slices (bat, between-legs, cradle) are noise. "unknown" shot type = the 20 leak rows (100% goals).
Rebounds stay over-rated by every model. Likely drift: rebound goal rate is lower in 2024 than 2021-2023, or D9 rebound change. I did not investigate. Overall the model runs about 0.5 pt low (rising goal rate).

## FLAG FOR MANAGER
- predictions.parquet has ONE EXTRA COLUMN `split` (train/calib/valid) after the 9 contract columns. Reason: 2021-2022 rows are in-sample for all models, 2023 is in-sample for isotonic. Engineer A should use only `valid` (2024) rows, or else knows the risk. Contract 2 not changed otherwise. Approve or tell me to drop it.
- Caveat for A7: out-of-sample predictions exist only for 2024 so far. 2021-2023 GSAx would need out-of-time or cross-fit predictions. Manager decide if worth a later task.
- Pass-line hint: ECE of boost+isotonic is 0.005, logreg is 0.015. Slices with rebound are the weak spot.

## DOING
- Nothing. B10 waits for M4/M5.

## BLOCKED
- B10 (by design).

## QUESTIONS / FINDINGS FOR MANAGER
- DATA LEAK found (Engineer A's table). Every shot with missing `shot_type` is a goal: 48 of 48 in 2021-2024 (seasons: 1, 17, 10, 20). Missing type = answer visible. First run, my logreg gave these shots 99.8% goal chance. That is a leak.
  My guard: `features.py` fills missing shot_type with "wrist" (test added). Slice table still shows them as "unknown" (20 shots in 2024, 100% goals), so the report stays honest.
  Likely cause: goal events lack `shotType` in the feed. Possible fixes by A: re-read the type from the goal event, or drop these rows. Not urgent for me. Manager please route.
- Did not look at 2025 at all. Loader never reads it.

## REQUESTS
- Engineer A (via Manager): look at the missing shot_type on goals (above).
