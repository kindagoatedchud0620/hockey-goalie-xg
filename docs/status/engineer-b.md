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

## V2-B1: DONE. Shooter-skill experiment run ONCE. Verdict: DOES NOT HELP (rule not met). No reruns.
Command: `python src/try_shooter_skill.py` (validation recipe only, `load_dev()`, 2025 never loaded). Train 2021+2022, calibrate 2023, test 2024 (73,666 shots). League rate (2021+2022) 0.09427. Frozen LightGBM, grouped isotonic. Only change: the extra feature `shooter_skill` (K=100), added inside the script. `features.FEATURES` unchanged. The MVP arm reproduced ECE 0.00523 (asserted).
Plot: reports/reliability_shooter_skill_val.png. Tests: tests/test_model_shooter_skill.py (3), 69 pass in repo.

D37 rule on 2024:
- PASS 1. ECE goes down: 0.00523 -> 0.00457
- FAIL 2. log loss down by >= 0.0005: 0.28673 -> 0.28637, gain 0.00035 (short by 0.00015)
- PASS 3. no 2000+ slice newly fails the 2-point check (tip-in already failed: +3.31 -> +3.39 pts; nothing new fails)
- VERDICT: DOES NOT HELP, because all three must hold.

Other numbers (MVP -> MVP + shooter_skill): Brier 0.08314 -> 0.08307, AUC 0.75454 -> 0.75509. All small gains, all in the right direction.
Shooter thirds (by shooter_skill, reported check only), actual / predicted MVP / predicted with skill:
- low skill (n=24,556): 5.94% / 5.88% / 5.47%
- middle (n=24,555): 10.69% / 11.05% / 10.68%
- high skill (n=24,555): 13.38% / 12.46% / 13.38%
Plain reading: shooter skill is real (high-skill third scores 13.4%, low 5.9%). The MVP model under-rates the top third by 0.9 pts; with the feature it matches. But the gain in total log loss is tiny, and the rule needs 0.0005.
Honest notes: (1) the miss on rule 2 is narrow, but the rule was fixed before the run, so it stays a miss; I did not change K, the rule or anything else. (2) The thirds ties: shooters with no history tie at the league rate, thirds are cut by rank, ties split by row order. (3) 2021 shots have no history (known weak spot), and the feature trains on only 2021+2022. (4) 2024 has been looked at many times, so this is validation evidence only. (5) Bug caught on a FAKE-data run before the real run (index mismatch), fixed first. The real run was clean, one execution.
Full printed output is in the Manager's hands below.

```
VALIDATION 2024, 73666 shots. Train [2021, 2022], calibrate [2023]. League rate (2021+2022) 0.09427

                     log_loss    brier      auc      ece
MVP                   0.28673  0.08314  0.75454  0.00523
MVP + shooter_skill   0.28637  0.08307  0.75509  0.00457

Slices with 2000+ shots (gap = predicted - actual):
        slice      value     n  obs_mvp  pred_mvp  gap_mvp  pred_skill  gap_skill
    shot_type   backhand  5397   0.1160    0.1098  -0.0062      0.1113    -0.0047
    shot_type       slap  7932   0.0772    0.0739  -0.0032      0.0739    -0.0033
    shot_type       snap 15709   0.1222    0.1185  -0.0037      0.1191    -0.0031
    shot_type     tip-in  5165   0.1477    0.1809   0.0331      0.1816     0.0339
    shot_type      wrist 37020   0.0836    0.0768  -0.0068      0.0770    -0.0066
distance_band       0-10 10242   0.1948    0.2044   0.0096      0.2062     0.0114
distance_band      10-20 11550   0.1703    0.1629  -0.0074      0.1642    -0.0061
distance_band      20-30 11058   0.1377    0.1323  -0.0054      0.1323    -0.0054
distance_band      30-45 19121   0.0723    0.0710  -0.0013      0.0710    -0.0013
distance_band      45-60 12225   0.0311    0.0267  -0.0044      0.0267    -0.0044
distance_band        60+  9470   0.0129    0.0102  -0.0027      0.0101    -0.0028
      rebound no rebound 68749   0.0954    0.0929  -0.0025      0.0934    -0.0021
      rebound    rebound  4917   0.1643    0.1685   0.0041      0.1689     0.0045
     strength       even 60061   0.0912    0.0888  -0.0024      0.0895    -0.0017
     strength power play  9911   0.1512    0.1530   0.0017      0.1526     0.0014

Shooter thirds (reported check, not part of the rule):
     third     n  actual  pred_mvp  pred_skill
 low skill 24556  0.0594    0.0588      0.0547
    middle 24555  0.1069    0.1105      0.1068
high skill 24555  0.1338    0.1246      0.1338

D37 RULE
  PASS  1. ECE goes down (0.00523 -> 0.00457)
  FAIL  2. log loss down by >= 0.0005 (0.28673 -> 0.28637, gain +0.00035)
  PASS  3. no 2000+ slice newly fails the 2-point check
VERDICT: shooter skill DOES NOT HELP (rule not met)
```

## V2-B2: DONE. MoneyPuck shot-level comparison, run ONCE (report-only, no pass rule)
Command: `python src/compare_moneypuck.py`. Reads A's `moneypuck_matched.parquet` (2022-2024 only) and `load_dev()` for slice columns. Never loads the held-out season, never calls `load_FINAL_TEST_ONLY` (a test checks the source text). MoneyPuck is a yardstick only.
Conversion (D39): isotonic regression of MoneyPuck xG onto actual goals, fitted on the PRIOR season's matched shots (2022 converts 2023, 2023 converts 2024). Same shots for both models. Saved `data/processed/moneypuck_converted.parquet` (contract-2 style columns + `p_boost_cal` + `p_moneypuck`, 2023 and 2024, 152,168 shots) for A3. Plot: reports/reliability_moneypuck.png (two panels). Tests: tests/test_model_moneypuck.py (3), 76 pass.

Summary (matched shots, both models on the same shots):
| season | model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|---|
| 2023 (78,839) | ours | 0.28130 | 0.08111 | 0.75301 | 0.00538 |
| | MoneyPuck converted | 0.26729 | 0.07675 | 0.78292 | 0.01039 |
| 2024 (73,329) | ours | 0.28697 | 0.08325 | 0.75493 | 0.00502 |
| | MoneyPuck converted | 0.27784 | 0.07984 | 0.76884 | 0.00416 |
Plain reading:
- MoneyPuck is the better ranker and the better scorer. Log loss gap (ours minus theirs): +0.01401 in 2023 (95% range +0.01237 to +0.01565) and +0.00914 in 2024 (+0.00760 to +0.01067). Positive = ours worse. Both ranges are clear of zero. AUC 0.783 vs 0.753 (2023), 0.769 vs 0.755 (2024).
- Calibration is closer. 2023: ours ECE 0.0054 vs theirs 0.0104 (ours better). 2024: ours 0.0050 vs theirs 0.0042 (theirs a hair better). Not a clear winner on ECE.
- Raw (unconverted) MoneyPuck xG has a much worse ECE (0.030 and 0.034). Conversion is needed for a fair test. It also helps their log loss in 2023 (0.27606 -> 0.26729) and 2024 (0.28948 -> 0.27784).
- Slices (2000+ shots): the two models miss in different places. MoneyPuck over-rates rebounds by +6.9 pts (2023) and +5.4 pts (2024); ours is +2.3 and +0.2. MoneyPuck under-rates snap shots by -2.8 and -1.4 pts and 20-30 ft shots by -3.1 and -1.9; ours -1.5/-0.4 and -1.6/-0.6. Ours misses tip-in +3.2 in 2024 (as in the MVP). MoneyPuck tip-in +1.9. 2023 short-handed ours -2.1.
- Why MoneyPuck may be better (not proven here): it likely uses more inputs per shot than our table, and its model may have been trained on these same seasons (in-sample), which favours them (D39 known limit). Our 2023 model had only one training season. So this is not a fair fight and says nothing about the final test.
- Nothing here changes the MVP model, the final-test result, the goalie table or the Leafs answer.

```

===== 2023: 78839 matched shots, 7619 goals (conversion fitted on 2022: 81442 shots) =====
                               log_loss    brier      auc      ece
ours (p_boost_cal)              0.28130  0.08111  0.75301  0.00538
MoneyPuck converted             0.26729  0.07675  0.78292  0.01039
MoneyPuck raw (not converted)   0.27606  0.07832  0.78287  0.02992
log loss, ours minus MoneyPuck converted: +0.01401 (95% range +0.01237 to +0.01565); negative = ours better
Slices with 2000+ shots (gap = predicted - actual):
        slice        value     n    obs  pred_ours  gap_ours  pred_mp  gap_mp
    shot_type     backhand  5887 0.1091     0.1138    0.0047   0.1200  0.0110
    shot_type         slap  8683 0.0769     0.0710   -0.0059   0.0644 -0.0125
    shot_type         snap 11514 0.1283     0.1137   -0.0146   0.1001 -0.0282
    shot_type       tip-in  5569 0.1510     0.1665    0.0155   0.1545  0.0035
    shot_type        wrist 44520 0.0815     0.0746   -0.0068   0.0781 -0.0034
distance_band         0-10 11191 0.1903     0.1910    0.0007   0.2068  0.0165
distance_band        10-20 13117 0.1646     0.1493   -0.0153   0.1490 -0.0156
distance_band        20-30 11796 0.1308     0.1145   -0.0163   0.1003 -0.0305
distance_band        30-45 20045 0.0647     0.0652    0.0005   0.0566 -0.0081
distance_band        45-60 13375 0.0289     0.0277   -0.0012   0.0290  0.0001
distance_band          60+  9315 0.0111     0.0118    0.0007   0.0205  0.0094
      rebound   no rebound 73233 0.0917     0.0847   -0.0070   0.0802 -0.0114
      rebound      rebound  5606 0.1614     0.1839    0.0225   0.2300  0.0686
     strength         even 63126 0.0886     0.0834   -0.0052   0.0813 -0.0073
     strength   power play 11755 0.1380     0.1365   -0.0015   0.1337 -0.0043
     strength short handed  2234 0.0927     0.0719   -0.0207   0.0888 -0.0039

===== 2024: 73329 matched shots, 7351 goals (conversion fitted on 2023: 78839 shots) =====
                               log_loss    brier      auc      ece
ours (p_boost_cal)              0.28697  0.08325  0.75493  0.00502
MoneyPuck converted             0.27784  0.07984  0.76884  0.00416
MoneyPuck raw (not converted)   0.28948  0.08194  0.76909  0.03369
log loss, ours minus MoneyPuck converted: +0.00914 (95% range +0.00760 to +0.01067); negative = ours better
Slices with 2000+ shots (gap = predicted - actual):
        slice      value     n    obs  pred_ours  gap_ours  pred_mp  gap_mp
    shot_type   backhand  5355 0.1165     0.1093   -0.0072   0.1264  0.0099
    shot_type       slap  7919 0.0773     0.0739   -0.0034   0.0681 -0.0092
    shot_type       snap 15668 0.1222     0.1185   -0.0038   0.1079 -0.0144
    shot_type     tip-in  5103 0.1487     0.1804    0.0317   0.1681  0.0193
    shot_type      wrist 36886 0.0838     0.0766   -0.0072   0.0818 -0.0020
distance_band       0-10 10079 0.1966     0.2041    0.0075   0.2101  0.0134
distance_band      10-20 11491 0.1707     0.1629   -0.0079   0.1642 -0.0066
distance_band      20-30 11017 0.1382     0.1323   -0.0058   0.1195 -0.0187
distance_band      30-45 19089 0.0725     0.0710   -0.0014   0.0663 -0.0061
distance_band      45-60 12203 0.0311     0.0267   -0.0044   0.0306 -0.0005
distance_band        60+  9450 0.0129     0.0102   -0.0027   0.0227  0.0098
      rebound no rebound 68483 0.0956     0.0927   -0.0029   0.0892 -0.0064
      rebound    rebound  4846 0.1659     0.1679    0.0020   0.2203  0.0544
     strength       even 59815 0.0914     0.0886   -0.0028   0.0889 -0.0025
     strength power play  9869 0.1515     0.1528    0.0013   0.1435 -0.0080

wrote data/processed/moneypuck_converted.parquet
```

## V3-B1: DONE. 2025 prediction test, run ONCE. Verdict: HIERARCHICAL DOES NOT WIN.
Command: `python src/hier_prediction_check.py`. Fit `goalie_hier.fit_hier` on 2023+2024 goalie rows only (201 goalie-seasons; a code assert checks the fit never sees 2025). Test = 500+ shots in 2025 and a row in 2023 or 2024. Goalie rows come from the existing official predictions (D41). No shot model was run. Tests: tests/test_model_hier_check.py (3).
Fit checks (D41), target_accept 0.95 (first of the two allowed settings, passed): divergences 0 PASS, max R-hat 1.003 PASS, min bulk ESS 638 PASS. The 0.99 fallback was not needed.
Score (shot-weighted mean squared error against actual 2025 y, per 100 shots squared), 64 test goalies, 67,070 shots:
| method | score |
|---|---|
| current (latest earlier season, shrunk) | 1.19265 |
| hierarchical (posterior mean career level) | 1.19721 |
| for information: always predict "average" (0) | 1.22186 |
- D41 rule: hierarchical wins only if strictly lower. 1.19721 is not lower than 1.19265. **VERDICT: HIERARCHICAL DOES NOT WIN.** The current table stays official.
- Plain reading: the two methods are a tie. Difference +0.00456 (hierarchical slightly worse); bootstrap over goalies (information only, not part of the rule) gives 95% range -0.220 to +0.204, so it could go either way. Neither beats "everyone is average" by much (2.4% and 2.0% lower error). So last year's goalie numbers barely predict this year's, whichever way they are smoothed. That fits the tau values A found (season-to-season swings as large as the steady differences).
- One thing to note: the current method here uses one earlier season; the hierarchical uses two. The hierarchical model did not gain from having more history.
- Not rerun, nothing tuned. Output below.

```
Initializing NUTS using jitter+adapt_diag...
NUTS: [tau_career, tau_season, career_raw, wobble_raw]
Fit checks (D41), fit on [2023, 2024] only, 201 goalie-seasons, target_accept 0.95:
  divergences: 0  PASS
  max_rhat: 1.003  PASS
  min_bulk_ess: 638.1  PASS
Test goalies (500+ shots in 2025, a row in 2023 or 2024): 64, 67070 shots
Shot-weighted mean squared error against actual 2025 y (per 100 shots, squared):
  current method : 1.19265
  hierarchical   : 1.19721
VERDICT: HIERARCHICAL DOES NOT WIN (needs strictly lower)
For information only: score of always predicting 'average' (0): 1.22186
For information only: hierarchical minus current, bootstrap over goalies: +0.00456 (95% range -0.21955 to +0.20429)

```
(My shell filter dropped sampler progress lines only; every result line is shown.)

## V3-B2: DONE. Blender scene, 3-second test, then full video and GIF (D47)
Command: `/Applications/Blender.app/Contents/MacOS/Blender -b -P blender/shot_flood.py` (full) or `... -- --test` (3 s low-res test, 960x540, frames 1-90; took about 12 s). Blender 5.3.0, EEVEE, 1920x1080, 30 fps. No model run. The script asserts the CSV row counts equal team_split (2,638 and 2,266).
- Test render first: checked one still (frame 90): both rinks, counters at 269 shots vs 231 at 3 s (Leafs visibly fire more), colour legend, note. Layout OK. Then the full render (about 3 min).
- Scene: two half-rinks side by side (Leafs left, "League-average team" right), blue line, goal line, net. Pucks fly in straight lines from the real (x, y) to the net in 0.5 s, then shrink away. Colour: pale yellow (low xG) to dark crimson (high), ONE fixed scale (0 to 0.35+) for both sides, legend on screen. Goals: gold flash at the net. Both sides use the same clock over 30 s (each group's `order` spread evenly), so the Leafs side fires more pucks per second. Live counters per side: shots (at launch), goals (at arrival), expected goals (at launch). Note on screen: "Shot paths are straight lines for illustration; timing compressed."
- End card (5 s, after the season): "Leafs 2,638 shots  ·  league average 2,266" and "extra shots cost about 39 goals". All numbers read from the CSV and team_split.parquet (volume +38.80), not typed in. A small line says the xG is from the project's calibrated model.
- Final counters printed by the script (match sim_shots.csv per D47): Leafs 2,638 shots, 271 goals, xG 277.1. Average 2,266 shots, 236 goals, xG 250.3.
- Files in reports/: shot_flood.mp4 (6.9 MB, 35.0 s, 1920x1080), shot_flood.gif (0.77 MB, 8 s, 720x405, 12 fps; it is the last 3 s of the season plus the end card, cut with ffmpeg: `ffmpeg -ss 27 -t 8 ...`), stills shot_flood_still_start.png (frame 60), _middle.png (frame 510), _end.png (frame 1030, the end card). Stills were saved at 1920x1080 then scaled to 1280x720 to keep the repo small.
- Things to know: (1) 91 of 4,904 shots (1.9%) start left of the drawn panel edge (long shots from beyond the blue line area); they are drawn from the panel edge. (2) Pucks are drawn at one fixed size, so a very dense net area overlaps. (3) The big gold circle at a goal is a flash, not a puck. (4) The mp4 and gif are regenerated by the one Blender command plus the ffmpeg line above (ffmpeg is a free tool already installed; the GIF step is not inside the Blender script). (5) Blender prints deprecation warnings about `use_nodes` (removed in Blender 6.0); harmless now. (6) No pytest for this file: it imports `bpy`, which only exists inside Blender; its safety checks run as asserts inside the script.
- Intern V3-I4 can now check the end card and counters.

## V4-B1 PLAN (step 1). WAITING FOR MANAGER OK. Nothing built yet, no game_xg_logit.py written.
Question: which shot model gives the xG for each season's games, so no game is ever scored by a model that saw it or anything after it?

**Plan: use the step-forward shot predictions that already exist. Each season's shots are scored by a model trained only on EARLIER seasons.** No new shot-model run.
| game season | xG source (`predictions_oos.parquet`, column `p_boost_cal`) | shot model trained on | calibrated on |
|---|---|---|---|
| 2023-24 | recipe `train2021_cal2022` | 2021 | 2022 |
| 2024-25 | recipe `train2021-2022_cal2023` | 2021+2022 | 2023 |
| 2025-26 (final test only, later) | recipe `train2022-2023_cal2024` | 2022+2023 | 2024 |
Why this is safe:
- A shot model never sees the season it scores. So for a 2024-25 game, every earlier 2024-25 game's xG came from a model that saw no 2024-25 data at all. No game is scored by a model that saw it, and none sees the future.
- xG is built from shot position and situation, not from the goal result, so a past game's xG does not carry its own score.
- Same rule as the goalie table (D23), so the game model and the goalie table use identical xG.
- 2021 and 2022 shots are NOT used. Their only predictions are in-sample (`predictions.parquet`), so they are not honest. (Elo still uses 2021-22 results; that is A's job.)
- Per game: team xG for = sum of `p_boost_cal` over shots that team took (the other team is `defending_team_id`); xG against = the opposite. Checked on 2023 and 2024: every game has xG for both teams (2,624 team-games per season).

How I will read the data (so nothing leaks):
- `predictions_oos.parquet` is read with a season filter inside the read (`filters=[("season","in",[2023,2024])]`), same as A did. The 2025 shot rows never enter memory until the Manager approves the final test.
- Games come from A's dev-only loader. No 2025-26 game result is read.
- A game on date d uses only games with date strictly before d (same-day games excluded). A test will change every later result and every later shot's xG and check that the rating for game d does not move.

Rating and fitting (still as you wrote it in manager.md, with one detail I want you to confirm):
- Rating for team T at game d: shrunk average of T's xG for (and against) per game over its last W games THIS SEASON, pulled toward the league average of this season's earlier games: (sum of xG over last W games + K x league mean) / (games played up to W + K). Ratings do not carry over between seasons (the first games are mostly league average; known weak spot, reported).
- W and K chosen on 2023-24 ONLY. Grid: W in {10, 20, 40, all}, K in {5, 10, 20, 40}. Selection by forward-chaining inside 2023-24: fit the logistic on the first half of the season's games (by date), score log loss on the second half. Then refit on all of 2023-24 with the winning W, K. 2024-25 is never used to choose anything.
- Logistic regression on: (home attack - away defense gap), (away attack - home defense gap) as rating differences, plus an intercept for home ice. Fixed seed, post the grid and the winner.
- Predict 2024-25 into `data/processed/pred_xg_logit.parquet` (`game_id`, `p_home`).

Known limits I will report:
1. The 2023-24 xG comes from a shot model with one training season (noisier) and the 2024-25 xG from one with two. The logistic is fitted on the first and applied to the second, so a small mismatch is possible. (Alternative if you prefer it: score both seasons with the single 2021-trained shot model for consistency. I do NOT recommend it, because it would not match the goalie table or the final-test recipe.)
2. xG covers shots on goal only (no blocked or missed shots).
3. No cross-season carryover, so early-season ratings are weak.

Questions for the Manager (please answer in DECISIONS.md or manager.md):
1. OK to use the step-forward `p_boost_cal` per season as above?
2. OK that ratings reset each season (league-average prior only), with the W, K grid and forward-chaining selection on 2023-24?
3. OK to read `predictions_oos.parquet` with the season filter for 2023 and 2024 only until the final test?

## V4-B1: DONE. Rung 2, `src/game_xg_logit.py`, run once (validation only)
Approved plan (D53) built as written. `python src/game_xg_logit.py`. Reads `predictions_oos.parquet` for seasons 2023 and 2024 only (filter inside the read; a test proves a 2025 row is not read), games through A's `load_games_dev()`. No 2025-26 result, no 2025 shot, no betting prices read. Output: `data/processed/pred_xg_logit.parquet` (`game_id`, `p_home`), 1,312 games of 2024-25. Tests: tests/test_model_game_xg.py (6), 129 pass in repo.
Features: expected xG for each side = own attack rating + opponent's leakiness rating - league mean (so "defense" = xGA, a weak defense raises the other side's expected xG). I read your "(home attack - away defense)" this way, because with xGA as defense a literal difference has the wrong sign for one term. Two features, plus intercept for home ice, logistic regression, no penalty.
No-time-travel tests (all pass): changing every xG and every result from a cut date on does not move any feature for games up to and including the cut date; changing xG of same-day games does not move that day's features; flipping all results changes no feature; W=1 equals the last game; K huge equals the league mean; opening-day features are neutral.
Selection, 2023-24 only: fit on the 652 games before 2024-01-13, score the 660 later games (log loss):
| W \ K | 5 | 10 | 20 | 40 |
|---|---|---|---|---|
| 10 | 0.67005 | 0.66961 | 0.66932 | 0.66922 |
| 20 | 0.66299 | 0.66285 | 0.66280 | 0.66280 |
| 40 | 0.65860 | 0.65796 | **0.65771** | 0.65793 |
| all | 0.65893 | 0.65821 | 0.65831 | 0.66008 |
(Always predict the first-half home-win rate: 0.68878.) WINNER: W = 40, K = 20, not on a grid edge. Refit on all 1,312 games of 2023-24: home ice intercept +0.2479, home_exp +1.2561, away_exp -1.2817 (almost mirror images, as they should be).
**2024-25 validation (1,312 games):**
| | log loss | Brier | calibration slope |
|---|---|---|---|
| xG logistic (rung 2) | 0.66925 | 0.23843 | 0.859 |
| baseline (2023-24 home-win rate 0.5412) | 0.68623 | 0.24655 | |
| Elo (A's pred_elo, same games, for context) | 0.67284 | 0.24006 | 0.775 |
Gap, baseline minus model log loss: +0.01698, 95% range +0.00497 to +0.02844 (clear of zero). Predicted home-win chance averages 0.540 (range 0.201 to 0.808); actual 2024-25 rate 0.562.
Plain reading:
- The xG ratings beat "always say 54%" with a range clear of zero. The edge is small, as expected for hockey.
- Slope 0.859 means a bit overconfident (inside the D51 band 0.8 to 1.2, but near the low edge). Elo's is 0.775.
- Context only, not a decision: xG logistic beats Elo by 0.00359 log loss. D52 needs 0.002 for the more complex rung to win, so on these two rungs xG logistic would win; rung 3 (Poisson) still has to be compared.
- Limits: 2023-24 xG comes from a one-season shot model; ratings reset every season, so early-season games lean on the league mean; xG is shots on goal only; 1,312 games is a small test, so the range is wide (+0.005 to +0.028).
- Not rerun, nothing tuned on 2024-25.

Full output:
```
Choosing W and K on 2023-24 only: fit on 652 games before 2024-01-13, score 660 later games.
K           5        10       20       40
W                                        
10     0.67005  0.66961  0.66932  0.66922
20     0.66299  0.66285  0.66280  0.66280
40     0.65860  0.65796  0.65771  0.65793
10000  0.65893  0.65821  0.65831  0.66008
(second half, always predict the first-half home-win rate: 0.68878)
WINNER: W = 40, K = 20 (log loss 0.65771)

Refit on all 1312 games of 2023-24: intercept (home ice) +0.2479, home_exp +1.2561, away_exp -1.2817

2024-25 validation, 1312 games (baseline = 2023-24 home-win rate 0.5412):
  log loss   model 0.66925   baseline 0.68623
  Brier      model 0.23843   baseline 0.24655
  calibration slope 0.859   (1 = calibrated)
  gap (baseline minus model log loss): +0.01698, 95% range +0.00497 to +0.02844
  predicted home-win chance: mean 0.540, min 0.201, max 0.808; actual rate 0.562
Wrote /Users/keelthebananapeel/Downloads/Goalie XG/data/processed/pred_xg_logit.parquet
```

## V4-B2 and V4-B3: DONE. Rung 3 (Poisson) and the 2024-25 validation comparison. Winner by D52: xG logistic (rung 2).
Files: `src/game_poisson.py` (rung 3), `src/run_games.py` (pipeline + comparison), tests in tests/test_model_game_poisson.py (7 new, 136 pass in repo). Outputs: `data/processed/pred_poisson.parquet` (1,312 games of 2024-25), `data/processed/poisson_fits.csv` (one line per weekly fit).
**Rung 3 as built:** regulation goals, home ~ Poisson(exp(base + home + attack[home] - defense[away])), away ~ Poisson(exp(base + attack[away] - defense[home])). Team attack and defense are partially pooled (non-centred, HalfNormal spread; priors base N(1.1, 0.5), home N(0, 0.2), spreads HalfNormal(0.3)). Regulation goals come from the final score: an OT or SO game was tied after regulation, so the winner's extra goal is taken off (asserted: every OT/SO game ties after the fix). P(home wins) = P(home goals > away goals) + P(tie) x home OT/SO win rate from the training games (that rate ranged 0.529 to 0.564 across the weeks; see poisson_fits.csv). 27 weekly windows (the first 7 days start at the first game, 2024-10-04); each window is predicted by a fit on every game from the start of 2023-24 up to the day before the window. Sampler: 4 chains, 1,000 tune, 1,000 draws, target_accept 0.95, seed 42.
**Fit checks (D41 thresholds): all 27 weekly fits PASS.** 0 divergences in every fit, worst R-hat 1.0085, lowest bulk ESS 796. Nothing to post as failed. Each fit took about 3 seconds.
**Decision I made that you may want to change (D50 did not spell it out):** your note said "past games (2023-24 and earlier)". I read it as "from 2023-24 on", the same data rung 2 uses, so the three rungs are compared on similar information. Using 2021-22 and 2022-23 too would make team strengths less current, and I did not test it (testing it on 2024-25 would be tuning). Elo does use 2021-22 onward.
**Comparison, 2024-25 validation, 1,312 games** (baseline = 2023-24 home-win rate 0.5412; gap = baseline minus model log loss):
| model | log loss | Brier | calibration slope | gap vs baseline (95% range) |
|---|---|---|---|---|
| baseline | 0.68623 | 0.24655 | | 0 |
| Elo (rung 1) | 0.67284 | 0.24006 | 0.775 | +0.01339 (+0.00151 to +0.02634) |
| xG logistic (rung 2) | 0.66925 | 0.23843 | 0.859 | +0.01698 (+0.00497 to +0.02844) |
| Poisson (rung 3) | 0.66777 | 0.23765 | 1.086 | +0.01846 (+0.00901 to +0.02808) |
**D52 rule:** xG logistic beats Elo by 0.00359 (needs 0.002) so it takes over. Poisson beats xG logistic by 0.00148 (needs 0.002) so it does NOT. **CHOSEN RUNG: xG logistic (rung 2).**
Plain reading:
- All three beat the constant baseline with a range clear of zero. Each step up is a small gain, as hockey is a noisy sport.
- Poisson has the best log loss and Brier and the best calibration (slope 1.086, closest to 1). It missed the D52 bar by 0.00052. The rule was fixed before the results, so I did not bend it. With 1,312 games, a gap of 0.0015 is inside the noise.
- Elo is the most overconfident (slope 0.775, just under the 0.8 band that D51 asks for on the final test). The xG logistic slope 0.859 is inside the band.
- The first compare run crashed on my own check (pred_elo.parquet also holds 2023-24 games). No table was printed. I fixed the filter, then ran `run_games.py --compare-only` for the table above. The whole pipeline (build_games, Elo, xG logistic, Poisson) ran once end to end; a rerun of the full pipeline is deterministic (fixed seeds).
- Not tuned on 2024-25. Nothing from the held-out season (results or shots) was read. No betting prices read.
- Output of the comparison:
```

2024-25 VALIDATION, 1312 games. Baseline = 2023-24 home-win rate. gap = baseline minus model log loss (95% range).
                   model  log_loss   brier   slope  gap_vs_baseline  gap_low  gap_high
baseline (always 0.5412)   0.68623 0.24655     NaN          0.00000      NaN       NaN
            Elo (rung 1)   0.67284 0.24006 0.77479          0.01339  0.00151   0.02634
    xG logistic (rung 2)   0.66925 0.23843 0.85897          0.01698  0.00497   0.02844
        Poisson (rung 3)   0.66777 0.23765 1.08620          0.01846  0.00901   0.02808

D52 rule (simplest rung wins unless a more complex one is lower by at least 0.002):
  xG logistic (rung 2) vs current pick Elo (rung 1): log loss lower by +0.00359 (needs 0.002) -> takes over
  Poisson (rung 3) vs current pick xG logistic (rung 2): log loss lower by +0.00148 (needs 0.002) -> does not
CHOSEN RUNG: xG logistic (rung 2)
```
Next: Manager review, then user approval for the final test (V4-B4). I will not run anything on the held-out season.

## V4-B4: PREPARED. Rehearsal run and matches. REAL TEST NOT RUN. Waiting for the Manager's line "D55 condition met" in DECISIONS.md.
`src/final_test_games.py` (tests: tests/test_model_game_final.py, 7 new; 143 pass in repo).
- `--rehearsal` (dev data only): the SAME `predict_season()` code with 2024-25 as the test season and 2023-24 as the fit season. Elo settings are re-fitted on 2021-22 and 2022-23 only (same code as game_elo.py), the xG logistic uses W=40, K=20 frozen, the Poisson refits weekly from 2023-24. It asserts all nine validation numbers (log loss, Brier, slope for Elo, xG logistic, Poisson, to five decimals) and stops with "REHEARSAL MISMATCH" if any differs. **Result: all nine match exactly; all 27 Poisson fits pass the D41 checks.** The rehearsal does not touch the guard file; `reports/final_test_games.txt` does not exist.
- `--confirm-user-approved` (the real run), in this order: (1) refuses unless DECISIONS.md has a line saying "D55 condition met" outside quotation marks (the D55 entry quotes the phrase, so it does not count); (2) atomically creates `reports/final_test_games.txt` BEFORE any held-out data is loaded and exits if it exists (a crash still leaves the file); (3) loads all games through `load_final_games()` (the only function that reads the held-out season) and xG for seasons 2023, 2024, 2025 (the 2025 rows are the final shot recipe `train2022-2023_cal2024`); (4) predicts each 2025-26 game once with the three rungs: Elo with frozen settings carried through every earlier game, xG logistic refitted on 2023-24 + 2024-25 games with ratings built only from earlier 2025-26 games, Poisson refits every 7 days from 2023-24 on; (5) prints and saves the table (baseline = home-win rate of the games the recipe is fitted on = 2023-24 + 2024-25, per D54), bootstrap gaps, the D51 pass line on the chosen rung (xG logistic: log loss below baseline AND the 95% range of the gap above 0; slope between 0.8 and 1.2 inclusive), and the number of Poisson fits that pass. Writes `data/processed/pred_final_games.parquet` (`game_id`, `p_elo`, `p_xg`, `p_poisson`). Crash rule as D28.
- Small edits to my own files to share code, behaviour unchanged (all earlier numbers reproduce): `game_xg_logit.load_xg` takes an optional `seasons` argument (default still 2023 and 2024); `game_poisson.py` now has `weekly_predictions(games, season)` and `windows(games, season)`, and `main()` calls it.
- Rehearsal output (the 27 weekly fit lines left out; all PASS):
```
xG logistic fitted on 1312 games of seasons [2023]: intercept +0.2479, home_exp +1.2561, away_exp -1.2817
REHEARSAL, test season 2024-25, 1312 games (this is NOT the final test)
                   model  log_loss   brier   slope     gap  gap_low  gap_high
baseline (always 0.5412)   0.68623 0.24655     NaN 0.00000      NaN       NaN
            Elo (rung 1)   0.67284 0.24006 0.77479 0.01339  0.00151   0.02634
    xG logistic (rung 2)   0.66925 0.23843 0.85897 0.01698  0.00497   0.02844
        Poisson (rung 3)   0.66777 0.23765 1.08620 0.01846  0.00901   0.02808
D51 on the rehearsal, for information:
D51.1 beats the baseline: log loss 0.66925 vs 0.68623, gap +0.01698, 95% range +0.00497 to +0.02844 -> PASS
D51.2 honest confidence: calibration slope 0.859 in (0.8, 1.2) -> PASS
D51 PASS LINE (xG logistic (rung 2)): PASS
REHEARSAL REPRODUCES the 2024-25 validation numbers (log loss, Brier, slope for every rung): OK
.venv/bin/python -W ignore src/final_test_games.py --rehearsal  248.02s user 8.52s system 322% cpu 1:19.58 total
```
I have not run `--confirm-user-approved`. I will not until the line exists.

## V4-B4: DONE. GAME-MODEL FINAL TEST RUN ONCE on 2025-26. RESULT: D51 PASS LINE FAILS (both conditions). DO NOT RE-RUN (guard file exists).
Command: `python src/final_test_games.py --confirm-user-approved`, exit 0, one run, `src/` unchanged since commit 013d0ad (checked: no diff). GO was D56. Guard file and full result: `reports/final_test_games.txt`. Predictions: `data/processed/pred_final_games.parquet` (1,312 games, not in git).
**Result, 2025-26, 1,312 games** (actual home-win rate 0.5221; baseline = home-win rate of the fit games 2023-24 + 2024-25 = 0.5518, per D54):
| model | log loss | Brier | calibration slope | gap vs baseline (95% range) |
|---|---|---|---|---|
| baseline | 0.69395 | 0.25040 | | |
| Elo (rung 1) | 0.69053 | 0.24860 | 0.545 | +0.00342 (-0.00760 to +0.01357) |
| **xG logistic (rung 2, chosen)** | **0.68407** | **0.24558** | **0.741** | **+0.00988 (-0.00032 to +0.02020)** |
| Poisson (rung 3) | 0.69617 | 0.25133 | 0.368 | -0.00222 (-0.01121 to +0.00608) |
**D51 on the chosen rung (xG logistic): FAIL.**
- D51.1 beats the baseline: log loss 0.68407 is lower than 0.69395 (gap +0.00988), but the 95% range (-0.00032 to +0.02020) reaches just below zero. FAIL, by a hair (0.0003).
- D51.2 honest confidence: slope 0.741 is below 0.8. FAIL. The model is overconfident.
- Poisson weekly fits: 26 of 26 pass the D41 checks. xG logistic fitted on 2,624 games (2023-24 + 2024-25): intercept +0.2082, home_exp +1.1844, away_exp -1.1793 (validation fit: +0.2479, +1.2561, -1.2817).
Plain reading (facts only, no retune, no rerun, line not moved):
- The chosen model's point estimate beats "always say 55%" by about 0.01 log loss, as it did in validation (0.017), but the evidence is weaker: the range touches zero. It is still the best of the three on every number.
- All three rungs are overconfident on 2025-26: slopes 0.74, 0.54, 0.37 (validation: 0.86, 0.77, 1.09). Poisson, which looked best in validation, is the worst here: worse than the baseline on log loss.
- The home-win rate fell from 0.562 (2024-25) to 0.522 (2025-26), and the baseline used 0.5518. Both facts are in the output; I did not look at anything beyond the printed table to explain them.
- Small label error in the saved output: the line reads "baseline = 2023-26 fit-season rate 0.5518". It should say "2023-24 and 2024-25 fit-season rate". The number is right (the fit games). I did not edit the guard file.
- Validation gave a PASS in the rehearsal (D51 on 2024-25); the final test did not repeat it. Only the report can say why; the likely suspects (small sample of 1,312 games, a shifting home-win rate, overconfident ratings) are guesses, not tested.
Full output (the 26 weekly fit lines left out; all PASS):
```
xG logistic fitted on 2624 games of seasons [2023, 2024]: intercept +0.2082, home_exp +1.1844, away_exp -1.1793
GAME-MODEL FINAL TEST, held-out season 2025-26 (D54 recipe, D51 pass line), 1312 games
actual home-win rate 0.5221; baseline = 2023-26 fit-season rate 0.5518
                   model  log_loss   brier   slope      gap  gap_low  gap_high
baseline (always 0.5518)   0.69395 0.25040     NaN  0.00000      NaN       NaN
            Elo (rung 1)   0.69053 0.24860 0.54494  0.00342 -0.00760   0.01357
    xG logistic (rung 2)   0.68407 0.24558 0.74075  0.00988 -0.00032   0.02020
        Poisson (rung 3)   0.69617 0.25133 0.36756 -0.00222 -0.01121   0.00608
D51.1 beats the baseline: log loss 0.68407 vs 0.69395, gap +0.00988, 95% range -0.00032 to +0.02020 -> FAIL
D51.2 honest confidence: calibration slope 0.741 in (0.8, 1.2) -> FAIL
D51 PASS LINE (xG logistic (rung 2)): FAIL
Poisson weekly fits passing D41 checks: 26 of 26
wrote /Users/keelthebananapeel/Downloads/Goalie XG/reports/final_test_games.txt and /Users/keelthebananapeel/Downloads/Goalie XG/data/processed/pred_final_games.parquet
```

## V5-B1: DONE. Walk-forward harness and the plain xG logistic reference (D59). V5-B2 waits for A1.
`src/v5_walkforward.py` (tests: tests/test_model_v5_walkforward.py, 4 new; 148 pass in repo). One command: `python src/v5_walkforward.py`.
- For each season S in 2024-25 and 2025-26: ratings (W=40, K=20, reset each season, strictly earlier dates) and a logistic fitted on the single season before S; predicts every game of S. Pooled 2,624 games. Baseline per game = home-win rate of the season before S (0.5412, then the 2024-25 rate). Uses `predictions_oos.parquet` (honest step-forward xG, 2023 to 2025) and `game_eval`. The harness takes a `predict(ctx, season)` function, so each B2 fix is one new function.
- 2024-25 reproduces V4 validation exactly (log loss 0.66925, Brier 0.23843, slope 0.85897); asserted in the script.
- Tests: every game predicted once; baseline is the fit season's rate; rewriting 2025 results and xG does not move any 2024 prediction; rewriting 2024 moves 2025 predictions (fit season is the one before); source has no odds and no final-test loader.
```
V5 walk-forward, plain xG logistic (W=40, K=20), pooled over [2024, 2025]; baseline = fit-season home-win rate
  scope  games  log_loss  baseline_log_loss   brier   slope     gap  gap_low  gap_high
 pooled   2624   0.67742            0.69085 0.24236 0.79066 0.01343  0.00566   0.02119
2024-25   1312   0.66925            0.68623 0.23843 0.85897 0.01698  0.00497   0.02844
2025-26   1312   0.68560            0.69547 0.24629 0.80927 0.00987  0.00034   0.01961

2024-25 reproduces the V4 validation numbers (log loss 0.66925, Brier 0.23843, slope 0.85897): OK
REFERENCE ROW (pooled 2624 games): log loss 0.67742 (baseline 0.69085), Brier 0.24236, slope 0.791, gap +0.01343 (95% range +0.00566 to +0.02119)
```
Plain reading: pooled slope 0.791 is just under the 0.8 band edge and the 95% range of the gap is above 0 (+0.0057 to +0.0212). 2025-26 alone: slope 0.809, gap range barely above 0 (+0.0003). This is the reference the four fixes must beat on pooled log loss AND |slope - 1|.
Note: in this walk-forward the 2025-26 plain model is fitted on 2024-25 only (D59), so its numbers differ from the V4 final test (fitted on 2023-24 + 2024-25, slope 0.741). That is by design (that is fix 3).

## V5-B2: DONE. Four fixes, each run once. Kept: only "moving home ice". FINAL RECIPE = xG logistic (W=40, K=20) + fix 4.
Files: `src/v5_fixes.py`, tests/test_model_v5_fixes.py (9 new; 157 pass in repo). `src/v5_walkforward.py` got two small additions (`carry_ratings`, and `Context` fields `F_carry`, `all_games`); the plain reference numbers are unchanged. One command, one run: `python src/v5_fixes.py`. Table saved to `data/processed/v5_fixes_table.csv` (not in git). Nothing retuned: W, K, carry 0.5, two-season home window all fixed. I did not rerun after seeing the numbers.
How each fix is built (D59):
- recal: logistic of outcome on logit(p). 2024-25: fitted on the second half of 2023-24 (by date; the plain model fitted on the first half predicts it). 2025-26: fitted on the plain model's 2024-25 walk-forward predictions.
- carry: at season start rating = 0.5 x last season's final rating + 0.5 x league average, as extra shrinkage prior (rate += 0.5*K*(last season's final deviation from the league mean)/(games+K)); K lets this season's games take over. Last season's final rating uses only that season's games. No effect in 2023-24 (nothing earlier with honest xG).
- more: logistic fitted on every earlier season with honest xG (2025-26: 2023-24 + 2024-25; 2024-25 same as plain).
- home: intercept fixed at logit(home-win rate of the two most recent full seasons before S) (2022-23 + 2023-24 for 2024-25; 2023-24 + 2024-25 for 2025-26); only the two xG coefficients are fitted.
Table (pooled 2,624 games; keep = log loss lower AND |slope-1| smaller than plain):
| recipe | log loss | Brier | slope | |slope-1| | gap vs baseline (95% range) | keep |
|---|---|---|---|---|---|---|
| plain (reference) | 0.67742 | 0.24236 | 0.791 | 0.209 | +0.01343 (+0.00566 to +0.02119) | |
| recal | 0.67880 | 0.24303 | 0.826 | 0.174 | +0.01205 (+0.00452 to +0.01941) | no (log loss worse) |
| carry | 0.67884 | 0.24304 | 0.714 | 0.286 | +0.01201 (+0.00359 to +0.02025) | no (both worse) |
| more | 0.67666 | 0.24200 | 0.787 | 0.213 | +0.01419 (+0.00617 to +0.02216) | no (log loss better, slope slightly worse) |
| home | 0.67724 | 0.24228 | 0.795 | 0.205 | +0.01361 (+0.00589 to +0.02129) | KEEP |
Combination: only one fix kept, so no combination was run (rule: "one fix kept: it is the recipe").
**FINAL RECIPE: xG logistic, W=40, K=20, home term = logit of the home-win rate of the two most recent full seasons (fixed offset). Pooled walk-forward: log loss 0.67724, slope 0.795, gap +0.01361 (95% range +0.00589 to +0.02129).**
Plain reading, facts only:
- The kept fix wins by a hair: log loss lower by 0.00018, slope closer to 1 by 0.004. That is far inside the noise of 2,624 games. It passes the D58 rule as written; it is not strong evidence that moving home ice helps.
- The pooled slope of the final recipe is 0.795, still just under the 0.8 band edge. By per-season slope: 2024-25 0.860, 2025-26 0.804. On this walk-forward the live pass line D51.2 would be borderline; nothing here fixes the overconfidence.
- Recalibration did what it should on slope (0.826; 2025-26 alone 0.943) but cost log loss (0.00138 worse), so it fails the rule. 'more' is best on log loss (0.67666) but its slope is a touch worse and, in 2025-26 alone, 0.741. Carry hurts both.
- The final recipe's home offset for the live model is not fixed yet: at the freeze the Manager/A choose which two full seasons are used (the same rule gives 2024-25 and 2025-26 for the live season 2026-27).
Full output:
```
V5-B2, walk-forward 2024-25 + 2025-26 pooled (2624 games). Keep = pooled log loss lower AND |slope - 1| smaller than plain.
           recipe  log_loss   brier   slope     gap  gap_low  gap_high  abs_slope_minus_1 kept
plain (reference)   0.67742 0.24236 0.79066 0.01343  0.00566   0.02119            0.20934     
       fix: recal   0.67880 0.24303 0.82637 0.01205  0.00452   0.01941            0.17363     
       fix: carry   0.67884 0.24304 0.71368 0.01201  0.00359   0.02025            0.28632     
        fix: more   0.67666 0.24200 0.78744 0.01419  0.00617   0.02216            0.21256     
        fix: home   0.67724 0.24228 0.79473 0.01361  0.00589   0.02129            0.20527 KEEP

Kept fixes: ['home']
Decision: one fix kept: it is the recipe
FINAL RECIPE: xG logistic, W=40, K=20, fixes = ['home']
Final recipe pooled: log loss 0.67724, slope 0.795, gap +0.01361 (+0.00589 to +0.02129)
  recal: per season 2024 slope 0.863, 2025 slope 0.943
  carry: per season 2024 slope 0.749, 2025 slope 0.773
  more: per season 2024 slope 0.859, 2025 slope 0.741
  home: per season 2024 slope 0.860, 2025 slope 0.804
```
Waiting for the Manager (V5-M1: review and log the freeze).

## V5-B3: DONE. Live prediction and grading code, model_2026.json fitted once. (Tests: 164 pass.)
Files: `src/live_predict.py`, `src/live_grade.py`, `live/model_2026.json`, tests/test_model_live_predict.py (7 new).
- `python src/live_predict.py --fit` (done once, refuses to overwrite): coefficients on 2025-26 games (ratings and xG exactly as in the walk-forward), intercept fixed. **home_exp +0.86335, away_exp -0.88727, intercept 0.16961 (= logit 0.5423, 2024-25 + 2025-26, 2,624 games, matches D61), baseline_rate 0.5221 (2025-26, 1,312 games).** Saved with W=40, K=20, fit season, intercept seasons, git commit 02260c7 (the commit of the code that fitted it) and time. Model file name is by season (`model_2026.json`); the September 2027 refit is `model_2027.json`, same code, and each prediction carries its `model_version`.
- `python src/live_predict.py` (nightly): reads `live/game_xg.csv` (history) and `live/schedule.csv`, predicts each regular-season game that has no prediction yet, one day at a time, and appends to `live/predictions.csv` (game_id, game_date, start_utc, home_id, away_id, p_home, made_at_utc, model_version). It only appends (file opened in append mode; existing rows untouched; a game already predicted is skipped), never predicts a game whose start time has passed, skips preseason ids, and refuses if history already reaches the scheduled day. Ratings are built from earlier games of the current season only; scheduled games enter as rows with unknown xG that the rating code skips.
- `python src/live_grade.py`: D51 on every game with a prediction and a result in `live/results.csv`, baseline per game = `baseline_rate` of its model. Prints "PROGRESS ONLY"; needs 30 games before it prints a slope.
- **Proof it is the frozen recipe** (real-data test, skipped if `data/` is missing): fit on 2024-25 with the 2023-24 + 2024-25 intercept, then replay five 2025-26 days (opening day, day 2, and days 30, 90, 150) as if live, from earlier games only. The probabilities equal the `home` fix's walk-forward predictions to 1e-9. Other tests: same inputs give the same p_home; append-only and skip-done; no prediction after puck drop; made_at before start; history reaching the day is refused; grade works and refuses too few games.
**REQUEST to Engineer A (contract I coded against):** `live/schedule.csv` with columns `game_id, game_date, start_utc, home_id, away_id` (game_date = the NHL local date, same as in `game_xg.csv`; start_utc like `2026-10-08T23:00:00Z`). It may hold only the next day's games or the whole season; I skip anything already predicted or already started. `live/game_xg.csv` must already hold yesterday's games when I run (A2's update runs first). A2's `live/results.csv` is read as written in the task.
Limits: the first game-day of a season has no earlier games, so ratings are 0 and the prediction is just the home-ice offset (same as the walk-forward). Prediction time uses the job's clock; the git commit time is the real proof (D58).
Next: V5-I1 (workflow) after A2.

## V5-B3 FIX (D62): DONE. Only today's games (New York) are predicted. `live/predictions.csv` NOT created. 173 pass, 2 skipped (not mine).
- `python src/live_predict.py [--today YYYY-MM-DD]` (default: today in New York, from the job clock, same as `live_update.py`). `append_predictions` now keeps only games whose `game_date` equals that day, so a game is predicted on its own morning with every earlier game in its ratings; games on later days wait. A failed night leaves a gap, never a late prediction.
- Second small fix found while testing: history is now cut to games dated before today before the ratings are built. A2's update adds finished games up to today, so a same-day rerun after some games finished would have crashed on my own "history reaches the scheduled day" guard. Those games are never used (same-day excluded, as in the recipe).
- `live_grade.py` prints GAPS: finished games since the first prediction's date with no prediction, and scheduled games dated today or earlier still without one.
- Tests (new): a 3-day schedule writes only today's games; a same-day rerun writes nothing and leaves the file byte-identical; next morning adds only the next day's games, with the old rows unchanged and today's finished game in the history; same-day rerun after a game finished does not crash; grade reports gaps. The five-day real-data replay (equal to the walk-forward at 1e-9) still passes.
- Limit: a failed night is never repaired. Gaps show in the grader; the D51 pooled grade runs on the games that were predicted.

## V6-C1: DONE. Simulation study (D65). `src/sim_study.py`, seed 42, 2,000 sims per cell, about 2 minutes. Information only.
Outputs: `reports/sim_study.md` (all tables with Monte Carlo errors), `reports/sim_power.png`, `sim_slope.png`, `sim_selection.png`. Nothing in V5 live touched. 175 tests pass. A rerun gives an identical report (checked).
**World:** truth = resampled home-fix 2025-26 walk-forward predictions (mean 0.5648, sd 0.0906). A PERFECT model's true edge over the constant baseline is only **0.0170** log loss. Bootstrap inside each sim is 500 resamples (not 2,000), for time.
**Two things I had to decide (your call whether to change):**
1. The brief's edge 0.02 is above a perfect model's 0.0170 in this world. For that row I stretched the world's logit spread (x1.09) until the truth's own edge is 0.02; the model is its truth. Say so in the report.
2. "Truth shrunk toward the mean" is a quiet, efficient forecaster and gives silly power (about 100% at edge 0.005, but slope far above 1.2, so D51.2 fails 100%). I kept it as a labelled best case and added the main case: **full spread + noise** (truth plus logit noise sized to hit the target edge). Only that family is plotted.
**Q1 power (D51.1 / both), full spread + noise:** edge 0 = 2.5% / 1.8% (n=700), 2.8% / 0.1% (2,000), 3.4% / 0.0% (2,624) [self-check: D51.1 false-pass about 2.5%, ok]. Edge 0.005: 9% / 8%, 16% / 1%, 19% / 0.3%. Edge 0.01: 24% / 24%, 52% / 17%, 68% / 14%. Perfect model (0.017): 69% / 52%, 99% / 89%, 99.6% / 93%. Edge 0.02: 79% / 63%, 99.7% / 92%, 100% / 95%.
**Q2 slope:** a perfect model passes D51.2 only 65% (n=700), 88% (2,000), 93% (2,624) of the time (slope 2.5-97.5% range: 0.59-1.44, 0.76-1.25, 0.78-1.22). A truly overconfident model (true slope 0.75) passes 38%, 32%, 27%. [self-check: perfect slope median 1.00, ok.]
**Q3 too many tries (independent candidates with identical expected log loss; measured minus true log loss of the chosen one):** V4 D52 (3 rungs): mean -0.0039 (n=1,312), -0.0028 (2,624); 5th percentile -0.016, -0.011. V5 keep rule (plain + 4 fixes): mean -0.0061, -0.0043; 5th percentile -0.017, -0.013. At least one fix kept when none is better: 80% (n=1,312), 79% (2,624); D52 picks a non-simplest rung 55% / 50%.
**Plain reading:**
- Our real edge is about 0.01 (V5 walk-forward gap 0.0134; V4 final test 0.0099). A model with a TRUE edge of 0.01 would pass D51 both parts only about 14-24% of the time. A fail does not mean no edge.
- D51.2 is a weak test in itself: even a perfect model fails it 7% of the time at n=2,624 and 35% at n=700, and an overconfident model passes 27-38%. The slope band needs more games than the live test has to separate the two.
- Selection noise of 0.003 to 0.006 log loss is as big as the whole fix gains in V5 (0.00018) and V4 (0.0036 for rung 2 over Elo). Read those as consistent with no difference. This is the point of D65, stated carefully below.
**Limits (important):** the Q3 candidates here are independent noise with logit sd 0.38, much noisier than the real rungs and fixes, which are near copies of one model. So Q3 overstates the selection effect for V4 and V5; D52's 0.002 bar is small against this noise but not against real differences of 0.0001 to 0.004. Treat Q3 as an upper bound. Also: the world uses one spread (2025-26 predictions of our own model); the V5 combination step is not simulated (best single kept fix is used); bootstrap 500 not 2,000 (edge-0 D51.1 comes out 2.5% to 3.4%, slightly high at large n, probably that and the skew of the noise model).
Open for the Manager: whether the report should state the Q1/Q2 reading above; I changed no rule.

## V6-C1 FIX (D66): DONE. Calibrated partial-information case added; old "full spread + noise" relabelled. Reran once, seed 42. 178 tests pass.
Changes in `src/sim_study.py` (Q2 and Q3 numbers unchanged; old Q1 cells unchanged; new cells use their own seed stream): (1) new main case **calibrated partial information**: signal = logit(truth) + N(0, sigma); model = logistic fit of y on the signal, fitted once on 400,000 simulated games (own fixed seed, same draws for every sigma); sigma solved by root-finding so the model's exact true edge (Gauss-Hermite expectation) is 0.005 or 0.01 (sigma 0.588 and 0.317). (2) the old case is now "edge + noise, overconfident (true slope 0.58 / 0.70)"; (3) every Q1 row prints its true slope (400,000-game sample): calibrated 0.99 / 1.00; overconfident 0.58 / 0.70 (your 0.72, same ballpark); truth shrunk 6.41 / 2.85 (very underconfident); truth 1.01; edge-0 noise 0.49. (4) the power plot shows the calibrated case (plus edge 0, truth and the 0.02 row).
**New main Q1 table (calibrated, true slope about 1), n = 700 / 2,000 / 2,624:**
| true edge | D51.1 | D51.2 | both |
|---|---|---|---|
| 0.005 | 26% / 61% / 71% | 41% / 64% / 70% | 1% / 44% / 58% |
| 0.01 | 46% / 88% / 96% | 53% / 78% / 85% | 24% / 77% / 85% |
| 0.017 (perfect) | 69% / 99% / 99.6% | 66% / 89% / 93% | 52% / 89% / 93% |
(Monte Carlo errors 0.004 to 0.011, in `reports/sim_study.md`.)
**Corrected plain reading (replaces the earlier one):**
- My earlier line "a model with a true edge of 0.01 passes both parts only 14% to 24%" was wrong for an honest model (it described the overconfident case). For a calibrated model with true edge 0.01: both parts pass about 77% at 2,000 games and 85% at 2,624, but only 24% at 700. At true edge 0.005 it is 44% at 2,000 and 58% at 2,624.
- So the live test (about 2,000 games by the end of 2027-28) would pass a real 0.01 edge about three times in four. A fail would not prove there is no edge, a pass is likely if the edge is as big as the V5 walk-forward gap (0.013).
- D51.1 and D51.2 pull against each other for weak models: a weak model only clears D51.1 when its measured slope happens to be high (often above 1.2). That is why "both" is much lower than either part at small n (edge 0.005, n=700: 26%, 41%, but both 1%).
- Zero-edge false-pass rate is unchanged (2.5% to 3.4% on D51.1). The Q2 conclusions stand: even a perfect model fails D51.2 7% of the time at 2,624 games.
- Q3 stays an upper bound (independent noise); no rule changed.
Output: `reports/sim_study.md`, `reports/sim_power.png` (calibrated main curve), `sim_slope.png`, `sim_selection.png`. Intern's added test (calibrated model true slope within 0.05 of 1) can use `sim_study.calibrated_for_edge(pw, target)`, `q_calibrated(sigma, ab)` and `true_slope(pw, make_q)`; the 400,000-game fit takes about a second per sigma.

## V6-A3: DONE. `src/market_grade.py`: model vs market, closing line value, paper trading (D68, D70). 199 tests pass. Not run on real data: `live/market.csv` does not exist yet.
Run: `python src/market_grade.py` (prints only, writes nothing, banner "PROGRESS ONLY"). Tests: `tests/test_market_grade.py` (9 new): a fake 20-game set (4 patterns x 5) whose numbers I derived by hand.
**Rules as coded (the D68 text plus the choices I had to make; shout if any should change before odds are seen):**
- Inputs: `live/predictions.csv`, `live/market.csv` (asserts A's exact 9 columns, incl. `home_med_price`, `away_med_price`), `live/results.csv`. Games used = prediction + result + a morning snapshot + a close. Morning = the game's last `kind == 'morning'` row before puck drop; close = last row of any kind before `start_utc`; rows at or after puck drop are never used (tested with a decoy row after the start and an earlier decoy morning row).
- Model vs market: model log loss vs market no-vig home probability on the same games; paired bootstrap of the per-game difference via `game_eval.bootstrap_gap` (2,000, seed 42); gap = market minus model, positive = model better. **Choice 1:** D68 says "market" without saying which snapshot; I report the CLOSE as the primary line and the MORNING snapshot as a second line.
- CLV: share of games where the home no-vig probability moved from morning to close toward the model (direction of model minus morning), away, and unchanged, plus the mean move toward the model in probability points (negative = the market moved away on average).
- Paper trading: per game, EV home = p x home_med_price - 1, EV away = (1-p) x away_med_price - 1; bet the side with the larger EV only if above 3% (one bet at most); stake = 0.25 x EV/(price-1), capped at 2% of bankroll; bankroll 100. **Choice 2:** all bets of a date are sized on the bankroll at the start of that date (they are placed in the morning, earlier dates settled). **Choice 3:** max drawdown is measured on the bankroll after each date (percent from the running peak, and in units); per-bet Sharpe = mean / sample sd (ddof 1) of profit per unit staked over the bets. Also prints bets, staked, profit, return on stakes, final bankroll, win rate.
- Hand-checked in the tests: log losses of model, close and morning; CLV 50% toward / 25% away / 25% unchanged with mean move 0.0 points; 15 bets; final bankroll 100 x 1.02^10 x 0.98^5; return on stakes; max drawdown exactly 2.0%; Sharpe = (1/3)/sqrt((10(2/3)^2 + 5(4/3)^2)/14); stake under the cap (1.75 on 100 at EV 7%); no bet at EV 1.4%; games missing a morning snapshot, close or result are left out; missing price columns are refused.
- Guard test: `live_predict.py`, `live_update.py`, `v5_fixes.py`, `v5_walkforward.py`, `game_xg_logit.py` contain neither "market" nor "odds".
**Not checked (needs real data):** that A's `kind` values are exactly `morning` and `pre` (I only rely on `morning`; the close uses any kind) and that `start_utc` and `snapshot_utc` are ISO UTC strings; the first real run will show. Note for the Manager: with few games the printout says so plainly (under 100 games).
Limits: paper trades assume the median price was available, no limits, no fees; stakes are fractions of fake money, nothing more.

## V6-B1: DONE. Shadow models fitted and frozen (`live/shadow/`), nightly code, replay tests, promotion grader. Not pushed. 216 tests pass.
Files: `src/shadow_predict.py`, `src/shadow_grade.py`, `tests/test_shadow.py` (11 new), `live/shadow/{recal,more,elo}.json`. One additive edit to `src/game_elo.py`: `run_elo` takes optional `rating0`, `season0` (default behaviour unchanged; the V4 numbers still reproduce, the elo replay proves it). The fit was run once (`--fit` refuses to overwrite); code commit it used: d91fca5.
**Frozen models:**
- **recal:** a = -0.12657, b = 0.80372, fitted on the main recipe's 2025-26 walk-forward predictions (the `home` fix, 1,312 games) vs outcomes. Live p = expit(a + b logit(p_main)), p_main computed fresh from `live/model_2026.json` (read only). (b matches the main model's own 2025-26 slope of 0.804, as it should.)
- **more:** coefficients fitted on 2024-25 + 2025-26 games (2,624): home_exp +0.98198, away_exp -0.97847; intercept 0.16961 (equal to the V5 model's, asserted).
- **elo:** V4 frozen K 16, home 20, reversion 0.4 (`--fit` asserts `game_elo.fit_settings` on 2021-23 still returns these, and stops if not). Ratings saved = after the last 2025-26 game, **season-start reversion for 2026-27 NOT applied** (`ratings_season` 2025, `reversion_applied` false). Nightly: rebuild from these plus `live/results.csv` games of 2026-27 dated before today, with the reversion applied once at the season start. 34 teams, mean 1500.00 (the sum is conserved).
**Nightly** (`python src/shadow_predict.py [--today DATE]`): today's games (New York date, same rule as `live_predict.py`), regular season only, not already in the history, start time still ahead; one row per game per model appended to `live/shadow_predictions.csv` (game_id, model, p_home, made_at_utc); pairs already written are skipped; no file is rewritten; V5 files and any price file are never opened (source-guard test). A model whose file is missing or is for another season is skipped with a printed line.
**Replay tests (real data, skipped without `data/`), all equal to 1e-9 or better:** recal and more, fitted the 2024-era way (recal map on the main recipe's 2024-25 walk-forward predictions; more on 2023-24 + 2024-25), replayed day by day on five 2025-26 days from earlier games only, equal the walk-forward `home+recal` and `home+more` predictions; elo, with ratings saved after 2023-24 and rebuilt day by day, reproduces `pred_elo.parquet` for every 2024-25 game (1e-12). Other tests: nightly writes today's games for each model once and touches no V5 file; a written pair is skipped; nothing after puck drop; recal and more follow their formulas; Elo by hand (1600 -> 1560 after reversion; p and one update to the formula); pieces of the promotion rule.
**Real-file dry run (scratch copy of `live/`, nothing written in the repo):** 10 games for 2026-12-08 x 3 models = 30 rows, a rerun wrote nothing; means recal 0.506, more 0.567, elo 0.546; `shadow_grade.py` prints PROGRESS ONLY and "0 graded games".
**`src/shadow_grade.py` (D73):** per challenger, on games with main prediction + challenger prediction + result: paired bootstrap of (main - challenger) log loss, 2,000 resamples, seed 42, **98.33% range** (1 - 0.05/3); WIN only if its log loss is lower AND that range is entirely above 0 AND its slope is in [0.8, 1.2]. Same resampling as `game_eval.bootstrap_gap` (tested: at 95% it equals it exactly). Prints PROGRESS ONLY and flags under 100 games.
Choice for the Manager: the elo challenger is the only one with a different model family; `recal` is by construction the main model squeezed toward the middle (b = 0.80), so it will almost always have a better slope; promotion still needs lower log loss with the Bonferroni range (my simulation study says a gain of 0.005 would rarely clear it with 2,000 games).
Not pushed. Waiting for V6-B2 (Intern: nightly step and guardrails) and the Manager's review.

## D-B1: DONE. `src/dashboard.py`: the live page from `live/` (D75). Not pushed. Full suite passes (226 with the Intern's tests).
Run: `python src/dashboard.py [--out site]`. It writes `site/index.html` plus 5 PNGs and nothing else; `site/` is now in `.gitignore`. On the real `live/` today it builds in under 1 second (limit 60); on a fake 200-game folder in about 1 second.
- **Reads `live/` only** and calls the graders: `live_grade` (graded games, grade, gaps), `market_grade` (graded games, model vs market, CLV, paper trading), `shadow_grade` (paired range, decide). Two additive edits to my own files so the page needs no new maths: `market_grade.paper_trade` also returns `bankroll_path` and `path_dates`; `shadow_grade` has a small `joined()` helper that `main` now uses. The only constant copied is the D67 simulation table (calibrated case, both parts) inside `dashboard.py`.
- **Page:** PROGRESS ONLY banner with last model run, graded-game count and the sim-study pass chance at the nearest simulated size (700 / 2,000 / 2,624; below 350 games it says the chances are lower still); latest day's games with main, recal, more, elo and the market's latest no-vig number and the result; (1) running log loss of main, the baseline and the market close, plus the running gap with a 95% band; (2) calibration groups with 95% error bars, slope with its 95% range, the 0.8 to 1.2 band mentioned in text; (3) paper-trading bankroll with drawdown shading and the counts ("fake money only"); (4) share of morning-to-close moves toward the model with a 95% band against 50%; (5) each shadow's gap vs main over time with a 98.33% band, plus a table; health (last prediction, games predicted, latest result date, gaps, due-not-predicted, last odds snapshot, odds credit note if `odds_quota.txt` exists). Footer: "Odds data: The Odds API", "Fake money only. No real bets.", links to the repo and `reports/report.md`.
- **Honesty rules built in and tested:** every section with fewer than 30 games (or no market or shadow rows) shows "Not enough games yet" instead of a chart; the page contains no PASS, FAIL or WOULD WIN anywhere; a failing section shows an error panel and the rest still builds (tested by breaking `paper_trade`); no `<script>`, no `<link>`, no external fonts or images; the only external links are to github.com. Chart checkpoints use 500 bootstrap resamples (about 25 points per chart); the headline numbers use the graders' own 2,000.
- **Tests (`tests/test_dashboard_build.py`, 8):** builds on the real `live/` today with no crashed section; on an empty folder (no PNGs, "No predictions yet"); on a 1-day folder (5 notes); on a fake 200-game folder (all 5 charts, ranges present, no verdict, under 60 s); with market and shadow files missing (3 notes, other charts still built); a broken section does not blank the page; the sim-table text; the page code reads nothing outside `live/` and the model code never mentions the page. I looked at the charts from the fake 200-game build: running log loss with band, calibration groups with error bars, shadow panels. They read clearly.
- Notes for the Manager: (a) team names come from `market_fetch.TEAM_IDS` (constant), so Utah shows as "Utah Mammoth". (b) the real `live/` has no shadow rows yet, so section 5 shows the note until shadows are pushed. (c) the page links to the repo URL taken from `git remote`, as D75 asks. (d) A page build adds no files under `live/` and no model reads it.
Next: Intern's D-I1 (Pages deploy step) after the Manager's OK.

## DOING
- Nothing. V4-B4 final test done (D51 FAIL). Waiting for the Manager review. B tasks (B1-B11, V2-B1/B2, V3-B1/B2) all done. Waiting for Manager review.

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

## W1-B3: DONE. `src/risk_lab.py` (D79 I) and `brier_decomposition` in `game_eval.py`. Not pushed. Full suite passes (246).
Run: `python src/risk_lab.py` (8 seconds, seed 42, 10,000 simulated seasons per case; `--quick` writes nothing). Writes `reports/risk_lab.md`, `reports/risk_lab_table.csv`, `reports/risk_ruin.png`, `reports/risk_fan.png` (for the Intern's I3). It reads no prediction, result or model file; it touches no file under `live/`.
- **World:** D66 calibrated partial-information model at true edges 0.005 and 0.01; true probabilities from the resampled 2025-26 walk-forward predictions. A season = 286 days x 7 games (about 2,000 games). Bets as D68 (EV above 3%, one side per game); stakes are shares of the start-of-day bankroll, so a day's growth does not depend on the bankroll.
- **Rules run:** Kelly 1/8, 1/4, 1/2, full (uncapped), flat 1%, capped quarter Kelly (= the D68 rule), and day-level simultaneous quarter Kelly. A day never stakes more than 100% of the bankroll. Ruin = ends a day below 50. Table has median final, 5% to 95% range, share below 100, risk of ruin, median max drawdown. Per-bet Sharpe with a 95% bootstrap range (2,000, seed 42) and the deflated Sharpe (Bailey and Lopez de Prado 2014).
- **Headline of the simulation (information only):** with the assumed market, capped quarter Kelly ruins 61% of seasons at edge 0.005 and 21% at edge 0.01; flat 1% is the gentlest (25% / 4%); full Kelly ruins nearly every season. Deflated Sharpe after 428 tries (from `docs/TRIES.md`) is about 0 in both cases.
- **Tests (`tests/test_risk_lab.py`, 9; plus 2 in `test_game_eval.py`):** simultaneous Kelly hand-worked (0.048 stake, two-bet case), flat and fractions, day cap, the capped rule equals `market_grade.paper_trade` on the same 12 bets to the cent, ruin and drawdown on a hand case, Sharpe hand case and seeded range, expected-max-Sharpe hand number (0.1575), the TRIES total parser, the recorded-overround switch at 300 rows, a small seeded run, and a guard that the lab never mentions the prediction, result or model files. `brier_decomposition` hand example: 8 games, reliability 0.0025, resolution 0.0625, uncertainty 0.25, Brier 0.19.
- **Choices for the Manager (my readings of D79; say if you want them changed):**
  1. "The D67 market-free setup" is not defined in D67, so I simulate the market too: a calibrated signal with its own edge (**0.012**, assumed) and an overround of **4.5%** (assumed; it switches to the median of `live/market.csv` at 300 rows). If the market is better than the model, no sizing rule makes money, and the report says so. A different market edge (for example equal to the model's) is one constant, `MARKET_EDGE`.
  2. Because model and market are independent noisy views, the model finds EV above 3% in about 55% of games (1,100 to 1,200 bets a season). Real nights will have fewer bets. Another reason to read the table as a comparison of rules, not a forecast.
  3. Fixed 7 games a day (real days run 1 to 16); the simultaneous Kelly is a second-order approximation (exact for small stakes); the deflated Sharpe uses the null variance 1/(T-1) because the trials' own Sharpe ratios are unknown. All three are in the docstring and the report.
  4. `trial_count` reads the last "Total N" in `docs/TRIES.md` (now 428). If the Intern changes that sentence, the Sharpe line says "not computed" instead of guessing.
- Did not touch the live files, the model, `market_grade.py` or the guardrails.
Next: W1-B1 after A posts W1-A1; W1-B2 after A posts W1-A2.

## W1-B1: DONE. `src/season_sim.py` (D79 F). Not pushed. Full suite passes (281 with B2).
Run: `python src/season_sim.py [--date YYYY-MM-DD] [--n 100000]`. Real run on today's standings and schedule (into a COPY of `live/`, nothing real appended): 7 seconds for 100,000 seasons (limit 5 minutes). Appends to `live/season_sim.csv` (new file, append-only, one day written once): `date, team, playoff, presidents, division, lottery_win_pick1` (team = abbreviation; all are chances 0 to 1). Not wired into `nightly.yml`: that is the Intern's W1-I2.
- **Win chances:** the frozen V5 recipe with tonight's ratings (same `add_ratings` as the nightly predictor, one future row per team so a team's rating is built from its real games only). Test: equals `live_predict.predict_batch` to 1e-9 on the real `live/` files. Ratings are not updated inside a simulated season (D79 shortcut; the page should say the ranges are a little too narrow).
- **Games:** overtime share from `live/season_constants.json` (0.2224, A). Loser of an overtime game gets 1 point; an overtime win is not a regulation win. Playoffs: top 3 per division plus 2 wild cards per conference; ties by regulation wins then at random. Presidents' = most points. Lottery pick 1 = A's `lottery_pick1_odds()` (equals the official table; test). Self-check in every simulated season: 16 playoff teams, 1 Presidents' winner, 4 division winners, 1 first pick (asserted).
- **Today's output (information only):** CAR 99.999% playoffs and 64% Presidents'; VAN 24% first pick, CHI 12%. Sums 16.0 / 1.0 / 4.0 / 1.0.
- **Stops instead of guessing:** `check_games_total` (A) must agree with the standings (84 games per team this season, found by A) or the run stops and appends nothing.
- **Tests (`tests/test_season_sim.py`, 11):** a deterministic hand league (playoff set, wild cards, Presidents', divisions, lottery seed 1 about 25.5%), counts hold for random games, tie-break by regulation wins then a fair coin, overtime loser point and overtime win not counting as a regulation win (a hand case where the loser point decides the division), the official pick-1 table, same seed same numbers, tonight's probabilities equal the nightly predictor, many games of a team do not change its rating, an end-to-end run on a copy of `live/` (32 rows, one day written once, new day appends, no other file touched), a mismatch stops the run, and a guard that the file mentions no prediction, result, market or shadow file.

## W1-B2: DONE. `src/market_study.py` (D79 H). Not pushed.
Run: `python src/market_study.py` prints PROGRESS ONLY numbers and never a verdict word. `--final` refuses before 2028-05-01 and a second time (it writes `reports/market_study_final.txt`, which is also the "already run" guard). `study(live)` returns everything as a dict for the Intern's W1-I3 (`from market_study import study`).
- **Items:** headline CLV (from `market_grade.clv`); line movement (first snapshot to close; mean, median, 90th percentile of the absolute move; share at least 0.03); steam (no-vig move of at least 0.03 between two snapshots in a row; counts, games, share toward the model); bookmaker margin (`med_margin`); market-implied Bradley-Terry ratings (least squares on logit of the close, home advantage, rank correlation with the same fit on the model's probabilities; needs 200 games); the best-price paper line next to the median line on the SAME games (the median line equals the D68 line; test); and the three bias tests exactly as D79 (close no-vig p, paired bootstrap 2,000, seed 42, 98.33% ranges; 50 range of b excludes 1; 51 range of mean(y-p) for p below 0.5 entirely above 0; 52 Toronto's side, range entirely below 0, low power said up front). Fewer than 30 games: "not enough games yet".
- **Real files today:** runs; 13 games have two snapshots (mean absolute move 0.010, no steam in 89 pairs); no graded games, no margin or best prices recorded yet (the live file is still in the old 9-column layout until the next fetch).
- **BUG FOUND AND FIXED (in my grader, from A's W1-A2 edit):** `market_grade.load` blanked the three new columns even when the file HAD them (the condition `columns | NEW_COLS == MARKET_COLS` is also true for a full file). Once the file is upgraded, the best-price line and margin would have been empty. Now it blanks them only for the old layout. Regression test added. D72 lesson again: guard tests ran on the old file only.
- **Additive edits to `market_grade.py`:** `before_puck_drop()` (the one place the "rows at or after puck drop are never used" rule lives; `snapshots` calls it) and the morning join also carries `home_best_price`, `away_best_price`, `med_margin` (NaN if absent). Numbers unchanged (existing tests pass).
- **Tests (`tests/test_market_study.py`, 17):** movement and steam hand cases (a move of exactly 0.03 counts; rows after puck drop ignored), Bradley-Terry recovers known ratings, 200-game threshold, best-price hand case (bankrolls 100 x 1.018^2 and 100 x 1.02^2; games without best prices left out), a fair market shows no bias, each planted bias is found (slope 1.6, dog gap 0.06, Toronto gap -0.15), estimates equal plain numbers and are seeded, Toronto as the away team is seen from Toronto's side, too few games, the progress text has no verdict, `--final` refuses early, runs once and writes the guard, close = last row before puck drop and the start date, a run on the real `live/`, and a guard that no model code mentions the study.
- **Choices for the Manager:**
  1. `FINAL_DATE = 2028-05-01` is my reading of "end of 2027-28" (the regular season ends in April 2028). Change only before any final run.
  2. "Line movement" starts at our FIRST recorded snapshot, not the market's opening line (we do not have it). Said in the docstring.
  3. Test 52 counts every Toronto game with a close in the window; no playoff games (regular season only, as everywhere).
  4. In a fair fake market a bias test still errs about 1.7% of the time per test at 98.33%; the test uses a fixed seed. Real grading has the same 5% family-wise error by design (Bonferroni).
Next: nothing assigned. Intern's W1-I2 (nightly season sim and OTS stamp) and W1-I3 (dashboard) can start.

## W2-B1: parts 1, 2 and 4 DONE; part 3 (drift flags) WAITS for A's W2-A3. Not pushed.
- **(1) `src/why_pick.py`: `why_pick(game_id)`** returns the V5 logit split into `intercept`, `home_rating` (= coefficient x home_exp) and `away_rating`, plus the two ratings, the coefficients, the logit, the probability from the parts and a plain sentence (`text`). It rebuilds the ratings with the nightly code and the nightly cut (games dated before the game's day). Pass `pred` and `hist` to avoid re-reading files for many games (for the Intern's game pages).
  **One thing differs from the request:** the test is to 1e-9 against the logit of the UNROUNDED probability from `predict_batch` (every stored prediction in `live/`, passes). Against the stored `p_home` 1e-9 is impossible, because the file stores 6 decimals (about 2e-6 in logit). So the result carries `rounding_gap` and the test asserts the parts reproduce the stored number to its 6 decimals.
- **(2) `live_grade.monthly_calibration(g)`:** one row per month: games, slope, 95% range (2,000 resamples, seed 42), log loss and baseline, `enough` (30 games), `outside_band` (slope outside 0.8 to 1.2) and `range_outside_band` (even the whole 95% range is outside; far stronger). Under 30 games: no slope. Information only. For the banner the Intern should use `range_outside_band` (the point flag will fire often at about 100 games a month; the simulation study says the slope check is weak). I moved the dashboard's `slope_range` into `live_grade` (one copy; the dashboard calls it).
- **(4) `src/runs_log.py` and `reports/runs.csv`:** `log_run(script, settings, score)` appends one row (date, script, settings, score as JSON, git commit, whether `src/` had uncommitted changes). Append-only; an existing file with another header is left alone; it never raises; under pytest it does not write the real file. Wired as ONE call at the end of the real run of `train_models.py`, `game_xg_logit.py`, `game_elo.py`, `game_poisson.py`, `v5_walkforward.py`, `v5_fixes.py` (not the held-out final tests). Checked: `v5_walkforward` and `game_xg_logit` rerun to the same numbers (0.67742 / slope 0.791; 0.66925 / slope 0.859) and wrote their rows to a scratch file; no row was written to the real `reports/runs.csv` yet, so the first real runs create it.
- **Tests (`tests/test_w2_b1.py`, 8):** parts add to the logit for every real stored prediction, terms = coefficient x rating, unknown game, monthly table (good month, bad month flagged, small month skipped; ranges), monthly table on the real folder, run log (append-only, numpy values, NaN to null, header mismatch, bad path, no real-file write under pytest), and a guard that each script logs once.
- **Part 3 plan, so you can check it:** `drift_flags(live)` in a new small module (or `live_grade`), taking A's per-game-day numbers (shots per game, goal rate per shot, rating spread) and their 1st to 99th percentile ranges for 2021-22 to 2025-26. A day is flagged when a number is outside its range; flags are information only and never touch a prediction.

## W2-B1: part 3 DONE (drift flags). W2-B1 is complete. Not pushed. Full suite 322 passed, 3 skipped.
`src/drift_flags.py`: `drift_flags(live)` returns `{status, metrics, days, note}`; `python src/drift_flags.py` prints it. Uses A's `drift_inputs()` (daily numbers and the stored 1st to 99th ranges). Information only: it writes nothing and no model code imports it (tested).
- **Rules (fixed before any live data):** a day is judged only if it has 5 or more games and, for the rating spread, is past the 20-day warm-up (light and warm-up days are never flagged, as A advises). A judged day outside its range is flagged `low` or `high`. A **watch** is set for a metric when at least 3 of its last 7 judged days are outside on the SAME side. One day outside is expected about 2 in 100 and means nothing. A shift of level across seasons is normal (A: shots fell from 31.4 to 27.6 per team-game), so the watch looks for a run, not a level.
- **Status values for the Intern's panel:** `no data yet` (no `live/game_shots.csv`, or no judged day), `ok`, `watch`. Per metric: label, range, judged days, days outside, latest value and date, last-days count, watch.
- **Real files today:** status `no data yet`. `live/game_shots.csv` does not exist in `live/` yet; A's `live_update.py` writes it, so it appears after the next nightly run. The panel must show the empty state until then.
- **Tests (`tests/test_drift_flags.py`, 5):** hand cases (edge value inside, light day and warm-up day not judged), one day is not a watch but 3 of 7 on one side is (opposite sides and old days do not count), nothing judged says "no data yet", an end-to-end run on made-up shot counts with the real ratings (ok when normal; watch on the shots metric only when the last 4 judged days are at 45 shots), and a guard that it writes nothing and no model code imports it.
- **Choice for the Manager:** the 3-of-7 rule is my pick; chance alone triggers it very rarely, but days within a week are not independent. Say if you want it stricter.

## W3-B1: SPEC POSTED, NOTHING RUN. `docs/w3-feature-spec.md`. Waits for the Manager's freeze (W3-B2 runs only after it).
Features 1 to 8 with formula, windows, shrinkage, the likely-starter rule, a hand example each, and the "poison test" that proves each uses only earlier events (replace everything dated that day or later with garbage; the value must not change). Feature 9 (referees) is not in it.
- **How each enters:** 1, 2, 3, 4, 8 are extra columns after home_exp and away_exp in the same logistic fit (same offset); 5 and 7 change the per-game numbers fed into the V5 rating (no extra column); 6 replaces the fixed intercept with per-arena offsets. Same walk-forward, same pass rule (99.375% range above 0, slope 0.8 to 1.2).
- **Numbers I fixed now (not tuned on any result), for the Manager to confirm or change before the freeze:** rest cap 3 days; 7-day window; travel capped at 4,000 km, time zones by UTC offset on the game date; special teams use the V5 smoother (W 40, K 20) on power-play xG for and short-handed xG against (no penalty minutes); score states clipped to -2..+2 with weights from the prior season's xG share by state; arena shrink **M = 400** games (binomial noise over an assumed true spread of 0.025); goalie form shrink **K = 3,000 shots** (noise over an assumed spread of 0.005 goals per shot), no window cap, honest-xG seasons only; starter of a game = goalie who faced the most shots; likely starter = most starts in the last 10 team games, with a back-to-back swap.
- **Dependencies:** 3 and 6 need A's arena table (W3-A1). For the v7cand LIVE shadow, features 4 and 5 need per-team-game power-play/short-handed xG and xG by score state in the live files (A, later). 3 uses the home arena for neutral-site games (a handful a season).
- **Said openly:** feature 3 has two columns against one 99.375% test; about 2,600 games is small, so most features will probably not pass.

## W3-B3: DONE. Poisson engine (`src/poisson_engine.py`), OT/shootout model (inside it), props (`src/props_lab.py`). Information only, no promotion. Not pushed. Full suite 392 passed, 1 skipped.
Run: `python src/poisson_engine.py` (2 s) and `python src/props_lab.py` (6 s; first run reads the rosters of 3,936 games into `data/processed/player_games.parquet`, not in git). Reports: `reports/poisson_engine.md`, `poisson_engine_table.csv`, `poisson_engine_calibration.png`, `reports/props.md`, `props_table.csv`, `props_calibration.png` (for the Intern's W3-I2). Neither reads a live file or a price (tested). First rows of `reports/runs.csv` came from these two runs.
- **Engine:** V5 xG ratings -> regulation goals ~ Poisson(exp(a + b x log rating)), home gap, fitted on the single prior season. Overtime: the tie chance is scaled so its mean equals the prior season's OT share (scale about 1.25 to 1.28), then who wins OT/SO is a logistic on the regulation-win share. Moneyline, puck line (-1.5 each side) and totals (lines 4.5, 5.5, 6.5, 7.5) all come from ONE score table; a shootout goal does not count toward totals, an OT goal does. Walk-forward 2024-25 (fit 2023-24) and 2025-26 (fit 2024-25): 2,624 games. First day of a season has no rating: those games use the fit season's mean (counted in the code).
- **Results (information only):**
  - Moneyline: engine log loss 0.6762 vs V5 0.6772, slope 1.10 vs 0.79. Paired gap (V5 minus engine) +0.0010, 95% range -0.0014 to +0.0033: no difference. The engine is not a replacement and no claim is made.
  - Goes to overtime: no skill (log loss 0.5386 vs constant 0.5376; slope negative). Mean predicted 0.205 vs actual 0.228 (prior season's rate was lower). Who wins OT/SO: no skill either (0.6934 vs 0.6944, range includes 0).
  - Puck line: home -1.5 slope 1.00, log loss 0.6269 vs 0.6341 (range 0.0004 to 0.0141 above the constant); away -1.5 slope 1.05, range includes 0.
  - Totals: mean predicted 6.17 vs actual 6.09. Slopes are low (0.42 at 5.5, 0.40 at 6.5, 0.07 at 7.5): the engine's total spread is too big, no better than the constant. The actual spread of totals is SMALLER than Poisson (variance 5.4 vs 6.1). The fitted exponent b swings between seasons (1.38 vs 0.81), so the rating signal for totals is noisy.
- **Props (2024-25 and 2025-26, 94,456 skater-games, 5,240 goalie starts; settings fixed before the run):**
  - Skater shots: beat the position-group constant by a wide margin (gap +0.033 to +0.056, ranges far above 0), but over-predict P(at least 1) 0.775 vs 0.730 (no ice time: scratches and fourth-liners).
  - Anytime goal: gap +0.0145 (range 0.0138 to 0.0153), mean predicted 0.1428 vs actual 0.1424, slope 1.12 (a little under-spread).
  - Goalie saves: P(at least 24 to 32) beats the constant (gap +0.021 to +0.034) with slopes 0.87 to 0.90; the low end (at least 20 and 22) is over-predicted and no better than the constant. Actual variance of saves 50 vs Poisson 25: too-thin tails (pulled goalies, blowouts).
- **Choices for the Manager:** (1) All of these settings are fixed before results; any change from here is a NEW try for `docs/TRIES.md` (I did not edit TRIES: it is yours). Suggested rows, all "information only, no promotion": Poisson engine; OT/SO model; puck line; totals; props shots / goal / saves. (2) Next tries I would NOT run without your word: shrink or pool the exponent b across seasons (totals slope); negative-binomial counts for saves and totals; ice-time or lines for skater shots. (3) Props use the dressed roster and the goalie who faced the first shot (known before the game in practice).
- **Tests (`tests/test_poisson_engine.py` 12, `tests/test_props_lab.py` 8):** hand numbers (win chance from one team scoring, puck line, totals equal Poisson(lam_h + lam_a), the overtime goal adds one only to tied games, tie scale hits its target, symmetric game is 0.5), OT/SO grading rules (OT goal counts, shootout goal does not), the poison test (scrambling the scored season changes no fitted number), player rate hand number and window, poison test on rates, cluster bootstrap hand number and seed, rosters, real-table shapes, and guards that neither module mentions a live or market file.
- Did not do: totals vs the market's no-vig over probability (waits for A's `live/market_totals.csv` and the end of 2027-28, information only, as D90 says).

## W3-B2: DONE. The frozen feature test ran ONCE. NO feature kept, so NO v7cand. `src/feature_test.py`. Not pushed. Full suite 408 passed, 6 skipped.
Run: `python src/feature_test.py --check` (no scores) / `--run` (once; guard `reports/feature_test_done.txt`; a second `--run` refuses). Results: `reports/feature_test.md`, `feature_test_table.csv`.
- **Stage 1 (D91):** the base reproduces the V5 walk-forward EXACTLY before any feature score was printed: same predictions as `v5_fixes.walk_predict(home)` (bit for bit), pooled log loss 0.67724 and slope 0.795 equal to the `v5_fixes_table.csv` "home" row; and the free-intercept reference of `v5_walkforward.py` (0.67742, slope 0.791) reproduces to 1e-12.
- **Result (pooled 2,624 games; gain = V5 minus V5+feature log loss; range = 99.375%):**
  1 rest +0.00226 (-0.00177 to +0.00580), slope 0.811 | 2 load +0.00179 (-0.00109 to +0.00464), 0.813 | 3 travel -0.00004 (-0.00245 to +0.00214), 0.780 | 4 special teams +0.00121 (-0.00091 to +0.00336), 0.804 | 5 score-adjusted +0.00010 (-0.00087 to +0.00112), 0.798 | 6 arena home +0.00055 (-0.00213 to +0.00309), 0.807 | 7 opponent-adjusted +0.00038 (-0.00055 to +0.00135), 0.796 | 8 goalie form +0.00019 (-0.00319 to +0.00371), 0.779.
  Every range includes 0, so **none passes**. Rest and load have the biggest point gains (+0.002) but their ranges reach -0.002. V5 slope 0.795.
- **Proof of "earlier events only":** poison tests in `tests/test_feature_test.py` (fake league, two dates) AND once on the real tables (2026-01-15 and 2026-03-20): garbage dated that day or later changes no feature value (1e-12). A guard test shows the poison does move features when it is dated earlier.
- **Data mapping (not a spec change):** A's arena table has the 32 current teams. I mapped team 53 (Arizona, to 2023-24) to Mullett Arena (Tempe, 33.4244, -111.9296, America/Phoenix; coordinates from memory, no source cited, matters only for 2021-24 travel and feature 6) and team 59 (Utah 2024-25) to the Delta Center (A's team 68 row). Said in the module docstring. Arenas are keyed by arena name.
- **`docs/TRIES.md`:** rows 26 to 33 (the 8 features, all "not kept") and rows 34 to 40 (the B3 research rows). Section E updated: 40 rows, 443 trials (428 + 15). The risk lab reads "Total N" from that file and will now use 443.
- **No v7cand** (nothing kept), so nothing for the Intern's shadow step. D90 says the no-kept result is logged: done.
- **Tests (`tests/test_feature_test.py`, 15):** hand examples from the spec (rest and load, Toronto to Vancouver 3.3 to 3.45 thousand km and 3 zones, arena 0.56 and the no-game case, score weights, goalie form 0.2667, special teams only counts power-play xG against the short-handed team, opponent adjustment 2.8, starter and likely-starter rules with the back-to-back swap and ties), poison tests, a guard against a vacuous poison, the second run refuses, paired range hand case and seed, and no market or prediction file named in the module.

## W3-B4: DONE (with one honest FAIL on the pull optimizer). `src/ingame.py`. Information / display only. Not pushed. Full suite 423 passed, 6 skipped.
Run: `python src/ingame.py` (seconds; reads A's `data/processed/` tables: goals, score_by_minute, empty_net_spells). Writes `reports/ingame.md`, `ingame_win_curve_params.json`, `ingame_win_curve_table.csv`, `ingame_pull_table.csv`, `ingame_pull_table_30s.csv`, `ingame_sample_game.json`, and three PNGs (`ingame_win_curve.png`, `ingame_pull.png`, `ingame_sample_game.png`) for the Intern's W3-I2. No live file, prediction or price is read or written.
- **Win curve:** P(home wins | goal lead, seconds left in regulation). Two candidates fitted on 2021-22 to 2024-25 and scored on 2025-26 at every minute mark (78,720 rows); the rule (lower log loss) was written before the scores: **Poisson by minute** 0.51745 (slope 0.972) beat the observed **table** 0.51824 (0.992); constant 0.6922. Refitted on all five seasons. Home win rate when tied after regulation 0.54ish (in the params file). Overtime before the goal shows that rate.
- **Post-game chart data:** `ingame.chart_data(goals_rows, home_id, final_home_win, params)` returns points (second, score, P(home wins)) every minute and just before/after every goal, plus the biggest swing; an overtime goal ends it. For the Intern: `params = json.loads(reports/ingame_win_curve_params.json)` works for live games once A's `live/game_goals.csv` exists (columns period, seconds_elapsed, team_id, home_score, away_score). A real sample (first 2025-26 overtime game, picked by rule not by looks) is in `reports/ingame_sample_game.json`. Each point reads only goals at or before its second (poison test).
- **Goalie-pull optimizer (information only, NOT advice):** trailing by 1, 2, 3 with 10 minutes left; pull time that maximises expected points (win 2, tie after regulation 1.5). Rates while pulled: goals for 0.0024 and goals against 0.0069 per second (A's spells). **It failed its reality check:** among games where a side trailed by 1 at the 50-minute mark, 31.8% were really tied or ahead at the end of regulation; the model gives 24.9% with no pull and 20.7% with a pull at the real median time (104 s left). Down 2: real 8.4% vs 4.9%/5.2%; down 3: 1.2% vs 0.7%/1.1%. I then built version 2 (the trailing and the leading team's own normal rates by deficit from minutes 50 to 56); it is closer but still short (27.6% / 22.2%). Both are in the report; version 2 was built AFTER seeing version 1 fail, and said so. **Best pull by version 2: down 1 never (gain 0), down 2 never, down 3 at 280 s left (gain 0.002 points).** I do not trust these: the pulled rates come from the pulls teams really chose and the model does not reproduce real outcomes. **Recommendation:** the Intern shows the table of real pull behaviour (median 104 / 152 / 251 s left for down 1 / 2 / 3) and the empty-net goal rates, NOT a "best time" verdict; or the Manager parks the optimizer. Your call.
- **`docs/TRIES.md`:** rows 41 to 43; section E now 43 rows and 446 trials.
- **Tests (`tests/test_ingame.py`, 15):** hand numbers (remaining goals, win chance at the end, one-minute-left Skellam value, monotone and symmetric), fitting rules (overtime goals ignored, the tied-game OT rate), table counts and clip, chart points, a poison test (a later goal changes no earlier point), overtime ends the chart at 0 or 1, pull outcome hand number, best pull follows the rates (cheap pull pays, costly pull never), only late trailing period-3 spells count, normal rates by deficit, a real game's chart ends on its final score, and no prediction or market file in the module.
- **Open for the Manager:** (1) whether the pull optimizer is shown at all (see above); (2) the in-game curves need `live/game_goals.csv`, which does not exist in `live/` until the next nightly run after the push.

## W3-B6: DONE. Engine frozen and recorder built (D95). `src/engine_predict.py`, `live/engine/engine_2026.json`. Not pushed. Full suite passes (see below).
- **Frozen:** `python src/engine_predict.py --fit` ran once (refuses to overwrite): the walk-forward engine recipe fitted on the 2025-26 games (1,312 games, 326 went to overtime). Parameters: goal-rate exponent b 1.066, home gap 0.046, tie scale 1.508 (2025-26 had a high overtime share, 24.8%; live runs about 22%), OT home win rate 0.491. File: `live/engine/engine_2026.json` (also commit hash and time). Refit September 2027, same recipe.
- **Recorder:** `python src/engine_predict.py [--today DATE]` appends to `live/engine_predictions.csv` (`game_id, made_at_utc, lambda_home, lambda_away, p_home, p_ot`): today's regular-season games only (New York date), games dated before today only for the ratings (the `live_predict` cut), never after puck drop, one row per game ever (a rerun adds 0), nothing written when no engine file exists. 6-decimal rounding as the other files. It reads only `live/game_xg.csv`, `live/schedule.csv` and the engine file; the module never names a market file, odds or a price (test), and it touches no V5 file (test compares every file in a scratch folder).
- **`p_over(lambda_home, lambda_away, line, params=None)`:** the engine's P(total goals > line) from the recorded rates (works for any line; an integer line's push is not counted as over). Totals count an overtime goal, not a shootout goal. For the Intern's W3-I3 page.
- **Refactor (additive, numbers unchanged):** `poisson_engine.price_rates(lam_h, lam_a, params, lines)` is the old second half of `price`; its 12 tests still pass.
- **Test of "same numbers as the walk-forward engine on a past date":** real 2025-26 day (400th game's date, 3 or more games): `predict_rates` from earlier-days history equals the walk-forward `price` on lambda_home, lambda_away, p_home, p_ot, P(over 5.5), P(over 6.5) to 1e-9. Also: nightly writes only today's games once, append-only, not after puck drop, not other days, no engine file means no file, V5 and market files untouched, p_over matches the full engine and falls with the line.
- **Dry run on a COPY of `live/`** (scratch folder, nothing real written): 4 games of 2026-12-11 got rows (lambda 2.8 to 3.7, p_ot about 0.22 to 0.26). The real `live/engine_predictions.csv` does not exist yet: W3-I3 adds the nightly step.
- **Note for the Manager:** the engine's P(OT) will sit above the live OT share while its fit season (2025-26, 24.8%) did; it is a fixed recipe, not a bug, and the later check against reality is information only.

## W4-B1: DONE. Posts 2, 3, 4 and the paper (PDF). Nothing published; the user does every upload. Not pushed.
- **Posts** (each 1,000 words, one chart from `reports/`, `{{AUTHOR}}` placeholder, "Part N of 4", live results "progress only"): `posts/02-honest-xg.md` (calibration, leak, time splits, the failed tip-in slice; chart `reliability_final.png`), `posts/03-preregistration.md` (pass line, failed V4 final test, the simulation study, the live forward test, the ledger; chart `sim_power.png`), `posts/04-eight-features-zero-winners.md` (8 features, 99.375% rule, base reproduction and poison test, none kept; chart `reports/feature_test_ranges.png`, new, made by `src/feature_chart.py` from `feature_test_table.csv` only).
- **Paper:** `paper/paper.md` (about 2,800 words: abstract, data, shot model, goalie evaluator, game model and its fail, simulation study, live-test design, feature test, limits, reproducibility; 5 figures from `reports/`) -> `paper/paper.pdf` (9 pages, 644 KB). Built by `paper/build_pdf.py` with free tools: the `markdown` package (pip, tooling only, NOT in `requirements.txt`) makes HTML and headless Chrome prints it to PDF (macOS Chrome path, or env `CHROME`). `python paper/build_pdf.py --author "Full Name"` fills the placeholder in the PDF only; the .md keeps `{{AUTHOR}}`. I looked at the rendered pages (title, tables, figures fine).
- **Sources of every number** (for the Intern's audit): shot and goalie numbers from `reports/report.md` and `reports/final_test.txt`; game model from `reports/final_test_games.txt` and the report's section 12; simulation from `reports/sim_study.md`; V5 fixes and live design from D58, D61, D64, D73; feature test from `reports/feature_test_table.csv` (test asserts the paper's gains and slopes equal the table); ledger counts (43 rows, 446 trials) from `docs/TRIES.md`. No live result is quoted; no odds, prices or betting advice (test greps).
- **Things the Manager and Intern should check:** (1) post 4 says the usual 95% range gives roughly a one-in-five chance that at least one of eight useless features passes (1 - 0.975^8 = 18%); I derived that, it is not in a file. (2) Post 4 compares the best feature gain (0.0023) with the selection luck of 0.003 to 0.006 from the simulation; the study calls that an upper bound and the post says so. (3) Post 3 says a daily OpenTimestamps stamp exists (D79/D81); stamps are "pending" until upgraded (D81 limit), so I wrote "adds a second record". (4) Post 2's "48 of 48" is D14 (seasons 2021 to 2024 only). (5) The paper cites the repo URL used in post 1.
- **Tests (`tests/test_w4_b1.py`, 9):** each post 800 to 1,200 words with the placeholder and exactly one figure that exists; no betting-advice words in posts or paper; paper has every section, every figure exists, the PDF exists; paper numbers equal the feature table.
Next: Intern's number audit. Not started: W4 case study, notebook, talk, package (other owners per the Manager).
