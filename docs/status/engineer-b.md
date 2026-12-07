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

## D17/D18 PASS-LINE PREVIEW ON VALIDATION 2024 (dev data only, nothing from 2025)
Note: B6-B9 were already done in my last round (commit 55ca193). I did not redo them. This round: read D14-D18 and checked the final model against the pass line on validation.
- D17 (ECE <= 0.010): boost+isotonic = 0.00502. PASS on validation.
- D18 (slices with 2000+ shots within 2 pts): FAIL on validation. Two slices miss:
  - rebound: predicted 20.7% vs actual 16.4% (+4.3 pts, n=4,917)
  - tip-in: predicted 17.4% vs actual 14.8% (+2.6 pts, n=5,165)
  All other 13 big slices pass (worst: distance 0-10 at +1.5).
- Cause, from dev data only: goal rate of rebounds FALLS each season: 21.4% (2021), 18.3% (2022), 16.1% (2023), 16.4% (2024). Tip-ins fall too: 16.9, 15.9, 15.1, 14.8. Validation trains on 2021+22, the old high years, so it over-rates both. Isotonic is fitted on all shots pooled, so it cannot fix one group.
- Why the final test may do better: the D11 forward recipe trains on 2022+2023 and calibrates on 2024, so rebound training rates (18.3, 16.1) sit closer to 2024 (16.4). It is still a guess. If 2025 keeps falling, rebounds could still miss.
- So validation does NOT predict the final slice result well here (D11 hoped it would). I am not changing anything: settings stay frozen, line stays put (D18).

QUESTION for Manager (no code until you answer): before the final test, do you want a dev-only fix to try on validation (example: weight recent seasons more, or fit isotonic per rebound/non-rebound), or accept the risk and run as is? Any change must be logged in DECISIONS.md BEFORE B10, and is allowed only because 2025 is untouched. I recommend: try recency weighting on validation only, since drift is the cause. It adds no new feature.

## D22 ONE TRY: DONE. Verdict: KEEP grouped isotonic.
Same frozen LightGBM, train 2021+22, calibrate 2023, validate 2024. Grouped = two isotonic curves (rebound / non-rebound) fitted on 2023. Nothing else changed. Run once: `python src/try_grouped_isotonic.py`.
Rule (D22): KEEP only if rebound |gap| <= 2 pts AND ECE <= 0.010.
| | pooled | grouped |
|---|---|---|
| ECE | 0.00502 | 0.00523 |
| rebound gap (pred - actual) | +4.29 | +0.41 |
| no-rebound gap | -0.57 | -0.25 |
| tip-in gap (n=5,165) | +2.58 | +3.31 |
Grouped other big slices (all within 2 pts): backhand -0.62, slap -0.32, snap -0.37, wrist -0.68; distance 0-10 +0.96, 10-20 -0.74, 20-30 -0.54, 30-45 -0.13, 45-60 -0.44, 60+ -0.27; even -0.24, power play +0.17.
Pooled other big slices: backhand -0.07, slap -0.46, snap -0.57, wrist -0.64; distance 0-10 +1.50, 10-20 -0.93, 20-30 -0.94, 30-45 -0.23, 45-60 -0.43, 60+ -0.27; even -0.25, power play -0.04.
Full metrics, grouped p_boost_cal: log loss 0.28673, Brier 0.08314, AUC 0.75454, ECE 0.00523 (pooled: 0.28788, 0.08338, 0.74965, 0.00502).
Result on validation: D17 passes, D18 now misses ONLY tip-in (+3.3 pts, got worse). Per D22, no other tweak, no second try. Tip-in may fail the final test too. That is honest.
What changed: `GROUPED_CAL = True` in src/train_models.py (frozen; forward recipe uses it unchanged), grouped functions in src/calibrate.py, src/try_grouped_isotonic.py, 2 new tests (36 pass), predictions.parquet rewritten (316,666 rows, 2021-2024 only) with grouped p_boost_cal. reports/reliability_val.png regenerated.

## B9b: DONE. predictions_oos.parquet written (contract 4, D23)
`python src/write_oos.py` -> data/processed/predictions_oos.parquet, 152,660 rows, seasons 2023 and 2024 only. Columns: the 9 contract-2 columns + `recipe`. shot_id unique.
- 2023 shots (78,994): recipe `train2021_cal2022` (train 2021, calibrate 2022).
- 2024 shots (73,666): recipe `train2021-2022_cal2023` (the validation recipe).
Frozen LightGBM (D12) and grouped isotonic (D22) for both. 2025 is not loaded and not in the file. B10 appends it.
For the record (not pass/fail), 2023 with only one training season:
| 2023 | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logreg | 0.28334 | 0.08180 | 0.74826 | 0.01420 |
| boost | 0.28143 | 0.08124 | 0.75125 | 0.00947 |
| boost + grouped isotonic | 0.28112 | 0.08104 | 0.75271 | 0.00517 |
2024 row reproduces the validation numbers exactly (ECE 0.00523, log loss 0.28673). The 2023 model is not much noisier by these numbers. Slice checks for 2023 were not run (not asked).
Note: D22 try was NOT run a second time. It ran once (previous round): KEEP.
Tests: 38 pass (2 new: recipes use only earlier seasons; real oos file has right seasons and columns).

## B10a: DONE. src/final_test.py written. Only the rehearsal was run. 2025 NOT touched.
- `python src/final_test.py --rehearsal`: validation recipe on 2024, uses `load_dev()` only (2025 filtered inside the parquet read). Prints all 3 models, D17 and D18 as PASS/FAIL, every slice with 2000+ shots. Asserts ECE == 0.00523 (+-0.000005), else stops: "recipe changed".
  Rehearsal result: ECE 0.00523 reproduced OK. log loss 0.28673, Brier 0.08314, AUC 0.75454. D17 PASS. D18 FAIL (tip-in +3.31 pts only; rebound +0.41 now passes). Same as D24. Plot: reports/reliability_rehearsal.png.
- `python src/final_test.py --confirm-m5-approved`: the real run. Needs that long flag on purpose, so nobody runs it by accident. Steps: (1) atomically create reports/final_test.txt BEFORE loading anything; if it exists, exit with STOP. A crash mid-run leaves the file, so there is no second try even then. (2) `load_FINAL_TEST_ONLY()`, FINAL recipe (train 2022+2023, grouped isotonic on 2024, frozen settings). (3) print and save metrics + D17 + D18 + big slices into final_test.txt, plot reports/reliability_final.png. (4) append 2025 rows to predictions_oos.parquet, recipe `train2022-2023_cal2024` (refuses if 2025 already there).
- Nothing in the script is chosen from data. Pass-line numbers (0.010, 2 pts, 2000 shots) are constants copied from D17 and D18.
- Tests (tests/test_model_final_test.py, 5): rehearsal never calls the final loader and never arms the guard; the real path runs once end to end on FAKE data, appends only 2025 rows, and the second run is refused with nothing appended; guard stops before any data load; pass-line logic fails a bad model; CLI needs exactly one mode. 50 tests pass in the repo.
- Review hint: the real path has only been exercised on fake data (tmp dirs), never on real 2025.
- If the run crashes: final_test.txt will say STARTED only. Do not delete it on my own. Manager decides.
- B10 has now been run (see above).

## B10: DONE. FINAL TEST RUN ONCE on 2025. DO NOT RE-RUN. (guard file exists)
Command: `python src/final_test.py --confirm-m5-approved`, exit 0, one run. Full output saved: reports/final_test.txt. Plot: reports/reliability_final.png.
Recipe (D11 forward): train 2022+2023, grouped isotonic on 2024, frozen LightGBM. 72,525 shots.
| 2025 | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logreg | 0.30269 | 0.08826 | 0.73121 | 0.01560 |
| boost | 0.29271 | 0.08540 | 0.75747 | 0.00426 |
| boost + grouped isotonic (final model) | 0.29242 | 0.08528 | 0.75888 | 0.00590 |
- D17 (ECE <= 0.010): 0.00590 -> PASS.
- D18 (slices with 2000+ shots within 2 pts): FAIL. One miss: tip-in, predicted 17.3% vs actual 13.3%, +4.03 pts (n=5,426). It was +3.31 on validation. Same miss the rehearsal warned about.
- FULL PASS LINE: FAIL (D17 pass, D18 fail on tip-in). Reported as is. No retune, no rerun, line not moved.
- Passing big slices (gap, pred minus actual, pts): backhand -0.75, slap -0.21, snap +0.65, wrist -0.26; distance 0-10 +1.62, 10-20 +0.50, 20-30 +0.14, 30-45 +0.07, 45-60 -0.37, 60+ +0.01; no rebound +0.31, rebound +0.49 (the D22 fix held); even +0.19, power play +1.11.
- Honest notes for the report: (1) plain boost has LOWER ECE than the final model (0.00426 vs 0.00590). Calibration step helped on validation and 2023 but not in the final test; log loss and AUC still slightly better with it. (2) Logistic ECE 0.0156 and boost AUC 0.757 vs 0.731 show the ladder still helps. (3) Tip-in over-prediction is drift: tip-in goal rate keeps falling (16.9, 15.9, 15.1, 14.8% in 2021-24, and 13.3% here).
- predictions_oos.parquet now has 2025 rows (recipe `train2022-2023_cal2024`), 225,185 rows total. Engineer A can rerun goalie_eval.py.
- Test fix: test_real_oos_file now allows 2025 in the oos file. 

## B11: DONE. `python src/final_test.py --reproduce` (D32)
- Reads the 12 metrics (log loss, Brier, AUC, ECE x 3 models) from reports/final_test.txt. Refits the frozen FINAL recipe through the same `score()` code as the real run (plot skipped). Compares each metric to the printed digits (5 decimals). Any difference: stops with the list, writes NOTHING.
- Only after all 12 match: replaces the 2025 rows in predictions_oos.parquet with the rebuilt ones (recipe `train2022-2023_cal2024`). Safe to repeat: no duplicates.
- Never creates, edits or deletes reports/final_test.txt (it needs that file to exist; if missing it stops). `--confirm-m5-approved` and `--rehearsal` behave as before. CLI now needs exactly one of the three flags.
- Tests on fake data (3 new, 55 pass in repo): match restores 2025 and leaves the guard file byte-identical; tampered record stops with nothing written; no record stops and does not create a guard.
- Real run, once, on real data: "all 12 metrics match". predictions_oos.parquet 225,185 rows (2023: 78,994, 2024: 73,666, 2025: 72,525). Guard file md5 unchanged. I backed up the file first: the rebuilt 2025 rows are IDENTICAL to the ones the real run wrote (max difference 0.0 on all three probability columns), so the replay is exactly deterministic on this machine.
- Fresh-clone order for the README/Manager: `python src/write_oos.py` (2023, 2024; this drops 2025) then `python src/final_test.py --reproduce` (puts 2025 back), then `python src/goalie_eval.py`. A mismatch on another machine (different library builds) would stop the run by design.
- Note: the WARNING in manager.md about write_oos.py can be lifted now. write_oos.py itself is unchanged (not asked).
- This was a replay of the already-logged final test, not a new look at 2025. No new 2025 numbers were produced or used.

## DOING
- Nothing. B tasks all done. Waiting for Manager review.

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
