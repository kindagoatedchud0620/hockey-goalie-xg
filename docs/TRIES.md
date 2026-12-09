# TRIES.md: every model, fix, grid and study the project has run

As of 2026-12-08 (after D79). Built by hand from `docs/DECISIONS.md`, the status files and `reports/`. Fails are counted. Nothing is removed.

**How to count.** One row = one model, one fix from the menu, one test or study with a result. A grid of settings is one row, but each cell is one trial (the "trials" column). The total trial count is the number the deflated Sharpe (W1-B3, D79) reads.

## A. Counted tries (ran, with a result)

| # | item | result | D |
|---|---|---|---|
| 1 | Shot model: logistic regression (baseline) | validation 2024 ECE 0.0149; final 2025 ECE 0.0156, AUC 0.731. Reference only. | D19, D29 |
| 2 | Shot model: LightGBM, plain | validation ECE 0.0081; final 2025 ECE 0.00426 (lower than the final model). Slice check on the final not recorded. | D19, D29 |
| 3 | Shot model: LightGBM + one pooled isotonic | validation ECE 0.0050. D18 fails on validation: rebound +4.3, tip-in +2.6. Not used. | D20 |
| 4 | Shot model: LightGBM + isotonic per rebound group (D22 try) | validation: rebound +0.41, tip-in +3.31, ECE 0.00523. KEPT by its rule. Final 2025: ECE 0.00590 (D17 PASS), tip-in +4.03 (**D18 FAIL**). Final test FAIL. | D22, D24, D29 |
| 5 | Shot model feature: shooter skill (V2) | ECE 0.00523 to 0.00457 (pass). Log loss gain 0.00035, needs 0.0005 (**FAIL**). Not adopted. | D37, D38 |
| 6 | Goalie model: hierarchical (PyMC, V3) | prediction error 1.19721 vs current 1.19265. Not strictly lower (**FAIL to win**). Not adopted. | D41, D42 |
| 7 | Sampler setting, target_accept 0.8 | 205 divergences (**FAIL**). | D42 |
| 8 | Sampler setting, target_accept 0.95 | 2 divergences (**FAIL**). | D42 |
| 9 | Sampler setting, target_accept 0.99 | 0 divergences, R-hat 1.003. Used. | D42 |
| 10 | Benchmark: MoneyPuck shot model (V2) | MoneyPuck lower log loss in both seasons (gaps 0.014 and 0.009). Calibration tie. 0 of 7 Leafs verdicts change. Benchmark only. | D39, D40 |
| 11 | Study: goals against split, volume / quality / goalie (V3) | Leafs 3 seasons: volume +43.4, quality -10.6, goalie -11.9. Study only. | D43, D44 |
| 12 | Game model rung 1: Elo (V4) | settings K 16, home 20, revert 0.4 (grid, 384 cells). 2024-25 log loss 0.67284, slope 0.775. Not chosen (D52). 2025-26 slope 0.545. | D52, D54, D57 |
| 13 | Game model rung 2: xG logistic (V4), chosen | settings W 40, K 20 (grid, 16 cells). 2024-25 log loss 0.66925, slope 0.859. 2025-26: gap +0.00988 (range -0.00032 to +0.02020) **D51.1 FAIL**; slope 0.741 **D51.2 FAIL**. | D52, D54, D57 |
| 14 | Game model rung 3: Bayesian Poisson (V4) | 2024-25 log loss 0.66777, beat rung 2 by 0.00148 (needs 0.002). Not chosen. 2025-26 slope 0.368 and worse than baseline on log loss (**FAIL**). | D52, D54, D57 |
| 15 | V5 fix 1: recalibration on previous season | pooled log loss 0.67880 (plain 0.67742), slope 0.826. **Not kept** (log loss worse). | D61 |
| 16 | V5 fix 2: carry ratings across seasons | pooled 0.67884, slope 0.714. **Not kept** (both worse). | D61 |
| 17 | V5 fix 3: logistic on every earlier season | pooled 0.67666 (better), slope 0.787 (worse). **Not kept**. | D61 |
| 18 | V5 fix 4: home ice from recent seasons | pooled 0.67724 (lower by 0.00018, noise), slope 0.795. **Kept**. Combination not run (only one fix kept). | D61 |
| 19 | Sim study Q1, first power case (truth + noise) | models were overconfident (slope 0.58 and 0.72). Superseded by the calibrated case. | D66 |
| 20 | Sim study Q1, calibrated partial-information case | true slope 0.99 to 1.00. Pass chance (both parts) at n 700 / 2,000 / 2,624: edge 0.005: 1% / 44% / 58%; edge 0.01: 24% / 77% / 85%; perfect (0.017): 52% / 89% / 93%. Info only. | D66, D67 |
| 21 | Sim study Q2, slope check | perfect model passes the slope band 65% / 88% / 93%. Overconfident (true slope 0.75) passes 38% / 32% / 27%. Info only. | D65, D66 |
| 22 | Sim study Q3, V4 selection (3 rungs, D52 rule), no real difference | chosen model's measured minus true log loss: mean -0.0039 (n 1,312), -0.0028 (n 2,624). Info only. | D65, D67 |
| 23 | Sim study Q3, V5 selection (plain + 4 fixes, D58 rule), no real difference | mean -0.0061 / -0.0043. At least one fix kept when none is better: 80% / 79%. Info only. | D65, D67 |
| 24 | Market recording test, odds reachable from GitHub | 13 of 13 events matched, 1 credit per call. PASS (reachability only, no model). | D70 |
| 25 | LightGBM settings grid (6 cells, inside train only) | all cells within 0.0005 log loss. Chosen inside train. | status: engineer-b |
| 26 | V5 feature 1 rest: rest days and back-to-backs (W3-B2) | pooled log loss 0.67498 vs V5 0.67724; gain +0.00226, 99.375% range -0.00177 to +0.00580; slope 0.811. **Not kept** (range includes 0). | D90, D91 |
| 27 | V5 feature 2 load: games in the last 7 days (W3-B2) | pooled log loss 0.67546 vs V5 0.67724; gain +0.00179, 99.375% range -0.00109 to +0.00464; slope 0.813. **Not kept** (range includes 0). | D90, D91 |
| 28 | V5 feature 3 travel: travel distance and time zones (2 columns) (W3-B2) | pooled log loss 0.67729 vs V5 0.67724; gain -0.00004, 99.375% range -0.00245 to +0.00214; slope 0.780. **Not kept** (range includes 0; slope outside 0.8 to 1.2). | D90, D91 |
| 29 | V5 feature 4 special teams: special-teams xG (W3-B2) | pooled log loss 0.67603 vs V5 0.67724; gain +0.00121, 99.375% range -0.00091 to +0.00336; slope 0.804. **Not kept** (range includes 0). | D90, D91 |
| 30 | V5 feature 5 score-adjusted: score-adjusted xG ratings (W3-B2) | pooled log loss 0.67715 vs V5 0.67724; gain +0.00010, 99.375% range -0.00087 to +0.00112; slope 0.798. **Not kept** (range includes 0; slope outside 0.8 to 1.2). | D90, D91 |
| 31 | V5 feature 6 arena home: per-arena home advantage (M 400) (W3-B2) | pooled log loss 0.67669 vs V5 0.67724; gain +0.00055, 99.375% range -0.00213 to +0.00309; slope 0.807. **Not kept** (range includes 0). | D90, D91 |
| 32 | V5 feature 7 opponent-adjusted: opponent-adjusted ratings (W3-B2) | pooled log loss 0.67686 vs V5 0.67724; gain +0.00038, 99.375% range -0.00055 to +0.00135; slope 0.796. **Not kept** (range includes 0; slope outside 0.8 to 1.2). | D90, D91 |
| 33 | V5 feature 8 goalie form: team goalie form (likely starter, K 3,000) (W3-B2) | pooled log loss 0.67705 vs V5 0.67724; gain +0.00019, 99.375% range -0.00319 to +0.00371; slope 0.779. **Not kept** (range includes 0; slope outside 0.8 to 1.2). | D90, D91 |
| 34 | Poisson engine: moneyline (W3-B3) | log loss 0.6762 vs V5 0.6772, gap range -0.0014 to +0.0033, slope 1.10. Info only, no promotion. | D90, D91 |
| 35 | OT / shootout model (W3-B3) | P(OT) log loss 0.5386 vs constant 0.5376; who wins OT/SO 0.6934 vs 0.6944. No skill. Info only. | D90, D91 |
| 36 | Poisson engine: puck line (W3-B3) | home -1.5 slope 1.00, gap +0.0072 (range 0.0004 to 0.0141); away -1.5 range includes 0. Info only. | D90, D91 |
| 37 | Poisson engine: totals (W3-B3) | lines 4.5 to 7.5: slopes 0.07 to 0.66, no better than a constant. Info only. | D90, D91 |
| 38 | Props: skater shots on goal (W3-B3) | beat the position constant (gap +0.033 to +0.056); over-predicts P(1+) 0.775 vs 0.730 (no ice time). Calibration only. | D90, D91 |
| 39 | Props: anytime goal scorer (W3-B3) | gap +0.0145 (range 0.0138 to 0.0153), mean 0.1428 vs 0.1424, slope 1.12. Calibration only. | D90, D91 |
| 40 | Props: goalie saves (W3-B3) | beats the constant at 24+ saves (gap +0.021 to +0.034, slopes 0.87 to 0.90); not at 20 and 22; variance 2x Poisson. Calibration only. | D90, D91 |
| 41 | In-game win curve: Poisson-by-minute vs observed table (W3-B4) | fit 2021-22 to 2024-25, scored on 2025-26 at 78,720 minute marks: Poisson log loss 0.51745 (slope 0.972) vs table 0.51824 (0.992) vs constant 0.6922. Poisson used by the rule fixed in advance. Display only. | D90 |
| 42 | Goalie-pull optimizer, version 1 (one normal rate) (W3-B4) | FAILED its reality check: trailing by 1 at 10 minutes left, real tie-or-win 31.8% vs model 24.9% (no pull) and 20.7% (pull at the real median). Best pull: down 1 never, down 2 at 110 s, down 3 at 330 s. Information only. | D90 |
| 43 | Goalie-pull optimizer, version 2 (state-dependent normal rates, built after version 1 failed) (W3-B4) | still short of reality: 31.8% real vs 27.6% (no pull) and 22.2% (pull at median); down 2 8.4% vs 6.9%. Best pull: down 1 never, down 2 never, down 3 at 280 s (gain 0.002 points). Information only; not advice. | D90 |

## B. Grid cells (each cell is a trial)

| grid | cells | D |
|---|---|---|
| Elo: K {2,4,6,8,10,12,16,20} x home {0..70 step 10} x revert {0..0.5 step 0.1} | 384 | D53, status: engineer-a |
| xG logistic: W {10,20,40,all} x K {5,10,20,40} | 16 | D53, status: engineer-b |
| LightGBM settings | 6 | status: engineer-b |

## C. Pending (designed or running, NOT counted yet)

Each will get a row with its result when it ends.
- V5 live test, games from 2026-12-08 to end of 2027-28. Graded once (D51, pooled). Running.
- Market recording and paper trading (V6-A). Running. Grader built, no graded result yet.
- Shadow model recal (D73). Running. Graded at end of 2027-28.
- Shadow model more (D73). Running. Graded at end of 2027-28.
- Shadow model elo (D73). Running. Graded at end of 2027-28.
- Season simulator (W1-B1, D79). Designed, not built.
- Market bias tests 50 longshot, 51 home underdog, 52 Leafs tax (W1-B2, D79). Graded once at end of 2027-28.
- Risk lab: Kelly, paths, sizing grid, Sharpe, deflated Sharpe (W1-B3, D79). Designed, not built.
- Brier decomposition (W1-B3, D79). Designed, not built.
- OpenTimestamps stamp (W1-I2, D79). Not built.

## D. Fixes made after results (not tries; disclosed)

These fix bugs or correct rules. They are not counted as tries.
- D14: missing shot type filled as "wrist" (leak fix).
- D33: goalie rank changed to goals above the average goalie (rank fix, verdicts unchanged).
- D46: six wording fixes in the articles.
- D59: walk-forward changed to two seasons (2023-24 has no honest game xG).
- D62: predict only today's games (timing bug).
- D66: calibrated case added to the sim study (first version was miscalibrated).
- D71: market grader column order (bug).
- D72: market guardrail banned "book" and blocked the commit (bug).
- D77: Pages deploy moved to its own job (bug).

## E. Totals

- Counted tries (section A): **43 rows** (rows 26 to 43 added by W3-B2, W3-B3 and W3-B4, 2026-12-09).
- Trials with grids expanded: 43 rows, plus Elo grid 384 (1 row = 384 trials, so +383), xG grid 16 (+15), LightGBM grid 6 (+5). Total **446 trials**.
- Failed, not adopted, or superseded, in A: rows 3, 4 (final test FAIL), 5, 6, 7, 8, 12, 13, 14, 15, 16, 17, 19, 26 to 33 (no feature kept). These count in the total.
- Information only, in A: rows 10, 11, 20, 21, 22, 23, 24, 25, 34 to 43 (plus the kept row 9 and kept fix 18).
