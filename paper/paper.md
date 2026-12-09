# Calibration before cleverness: an honest expected-goals model, a goalie evaluator, and a pre-registered forward test of NHL win probabilities

**{{AUTHOR}}** · Draft, December 2026 · Code and data pipeline: github.com/kindagoatedchud0620/hockey-goalie-xg <!-- src: docs/DECISIONS.md -->

## Abstract

We build a shot-level expected-goals (xG) model for NHL shots on goal and judge it by calibration, meaning that predicted goal chances match observed goal rates, rather than by ranking accuracy alone. The calibration pass line was fixed before the held-out 2025-26 season was touched. The model passed the average-error part (expected calibration error 0.0059) and failed the per-slice part (tip-ins over-rated by 4.0 points), and we report it as a failure. We use the model to score goalies by goals saved above expected, with empirical-Bayes shrinkage and 95% ranges. Over 193 ranked goalie-seasons only 3 are clearly above average and none clearly below; the Toronto Maple Leafs' goaltending is about average (+18 goals over three seasons, 95% range -30 to +66), and their goals-against problem is shot volume (+43 goals). We then extend the shot model to a game-level win-probability model and test it once against a pre-registered pass line on the held-out 2025-26 season: it fails (log loss 0.6841 vs 0.6940 for the home-rate baseline, calibration slope 0.74). A simulation study shows why such a test is hard: a perfect model beats the baseline by only 0.017 in log loss. We describe the live forward test now running (frozen recipe, predictions committed before games, grading at the end of 2027-28) and a one-shot, Bonferroni-corrected test of eight extra features, none of which passes. All numbers are traceable to files in the repository. <!-- src: reports/report.md, docs/DECISIONS.md -->

## 1. Introduction

Expected-goals models are usually compared by how well they separate goals from saves (AUC or log loss). Downstream uses, such as crediting a goalie with "goals saved above expected" (GSAx), depend on something else: that a predicted 8% really is an 8% shot. We call a model with that property calibrated, and we take it as the first criterion for everything built on top of it. <!-- src: reports/report.md -->

The project began with a practical question (is Toronto's goaltending bad, or just unlucky?) and became an exercise in reporting uncertainty honestly. Three rules run through it: split by time and never by random shuffling; write the pass line down before the final test and never move it; and report every attempt, failures included. Section 7 describes the ledger that enforces the last rule. <!-- src: reports/report.md -->

## 2. Data

The source is the public NHL play-by-play API, regular season only, seasons 2021-22 to 2025-26: 6,560 games (1,312 per season). We keep shots on goal (`shot-on-goal` and `goal` events). We remove shootout shots (2,738), empty-net shots (2,393) and penalty shots (173), leaving **389,191 shots** from 394,495 shot events. The goal rate rises every season: 9.29%, 9.56%, 9.65%, 10.00%, 10.44%. This drift matters in Section 3. <!-- src: reports/report.md -->

Features are only facts known before the shot: distance, angle, shot type, rebound (same team, within 3 seconds), seconds since the last event, last event type, skaters on each side, score difference and home or away. **Goalie and shooter identities are never features** in the shot model: a goalie identifier would absorb the skill the goalie evaluator is meant to measure. <!-- src: reports/report.md -->

One data leak is worth recording. Every shot with a missing shot type in the first four seasons (48 of 48) was a goal, so "missing" would have revealed the answer. We fill missing shot types with "wrist" and added a general check that the goal rate of rows with a missing value in any column is not far from the rest (decision D14). <!-- src: docs/DECISIONS.md -->

The NHL API hosts publish a `Content-Signal: search=yes, ai-train=no, use=reference` header with no `Disallow` for the API paths. We fit statistical models to public game events for a non-commercial study and read that as outside the signal's aim, but the reading is ambiguous. We did not widen our use after finding it: no shift data was downloaded (D92).

## 3. The shot model

**Splits.** Whole seasons, never shuffled. Validation: train 2021 and 2022, calibrate on 2023, test on 2024 (all choices made here). Final test: train 2022 and 2023, calibrate on 2024, test on 2025, which was held out and run once. <!-- src: reports/report.md -->

**Models.** (1) Logistic regression; (2) LightGBM, with settings chosen inside the training seasons and then frozen; (3) LightGBM followed by isotonic regression fitted on the calibration season, separately for rebound and non-rebound shots. The separate-by-rebound step was a pre-declared fix tried on validation only, after a rebound over-rating of about 4 points appeared there; it was kept by a rule written in advance. <!-- src: reports/report.md -->

**Calibration metric.** Expected calibration error (ECE): the average gap between predicted and actual goal rate over 10 equal-size bins. <!-- src: reports/report.md -->

**Pass line, written before the held-out season was touched.** (D17) ECE at most 0.010; (D18) every slice with at least 2,000 shots (shot type, distance band, rebound or not, strength) within 2 percentage points. <!-- src: reports/report.md -->

| held-out 2025 (72,525 shots) | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logistic regression | 0.30269 | 0.08826 | 0.731 | 0.0156 |
| LightGBM | 0.29271 | 0.08540 | 0.757 | 0.0043 |
| LightGBM + calibration (final) | 0.29242 | 0.08528 | 0.759 | 0.0059 |

**Result: FAIL.** The ECE part passes (0.0059). The slice part fails on one slice: tip-ins were predicted at 17.3% and scored at 13.3% (gap +4.0 points, 5,426 shots). The other 14 large slices are within 2 points. The tip-in goal rate fell every season (16.9%, 15.9%, 15.1%, 14.8%, 13.3%), so a model trained on earlier seasons over-rates them. We did not fix this after the fact and did not move the line. Note also that plain LightGBM had a lower ECE (0.0043) than the final calibrated model on 2025; the final model had been chosen before the test and was not switched. <!-- src: reports/report.md -->

![Reliability on the held-out 2025 season](../reports/reliability_final.png)

**Benchmark.** MoneyPuck's public xG model, used only as a yardstick and never as training input, separates goals and saves better than ours: log loss lower by 0.014 (2023-24) and 0.009 (2024-25), on shots matched between the two sources (99.8% and 99.5% matched). Calibration was a tie. We discuss the consequence for goalie verdicts in Section 4. <!-- src: reports/report.md -->

## 4. The goalie evaluator

For each goalie-season we compute GSAx, the sum over shots faced of expected goals minus actual goals, from predictions the model never trained on: each season is predicted only from earlier seasons, so 2021-22 and 2022-23 receive no ranking. Each goalie's GSAx is shrunk toward the league average with empirical Bayes, fitted per season, and given a 95% range. Only goalies with at least 500 shots are ranked: 193 goalie-seasons (66, 62 and 65 per season). The estimated spread of true goalie skill is 0.59, 0.85 and 0.75 goals per 100 shots. <!-- src: reports/report.md -->

**Result.** Only 3 of 193 ranked goalie-seasons are clearly above average and none are clearly below. One season of shots rarely proves anything about one goalie. <!-- src: reports/report.md -->

![Goalie ranking with 95% ranges, Toronto in blue](../reports/goalie_ranking.png)

**Robustness.** (i) *Shot model.* Re-ranking 2023-24 and 2024-25 with MoneyPuck's converted xG gives rank correlations of 0.90 and 0.96, and no Toronto verdict changes. (ii) *Pooling.* A hierarchical model (career level plus season wobble) estimates a career spread of 0.34 goals per 100 shots (95% range 0.03 to 0.61) and a season wobble of 0.47 (0.14 to 0.73): a goalie's year-to-year swing is as large as the steady gap between goalies. Predicting 2025-26 from 2023-24 and 2024-25, the current method has error 1.193, the hierarchical model 1.197 and "everyone is average" 1.222, so pooling did not win (our rule required it to be strictly lower). (iii) *Shooter skill.* Adding the shooter's shrunk past goals per shot improved ECE but reduced log loss by only 0.00035, short of the 0.0005 required in advance; it was not adopted. <!-- src: reports/report.md -->

**Toronto.** Over 2023-24 to 2025-26, Toronto goalies together saved **+18.2 goals** versus an average goalie on the same shots (95% range -29.8 to +66.1). No individual Toronto goalie-season is clearly above or below average. Splitting each team-season's goals against into shot volume, shot quality and goalie performance, Toronto's three-season excess of about 21 goals decomposes into volume +43.4, quality -10.6 and goalie -11.9. In 2025-26 Toronto allowed 2,638 shots on goal, the most in the league, against an average of 2,266. <!-- src: reports/report.md -->

![Defense versus goalie, every team-season, Toronto in blue](../reports/team_split.png)

## 5. A game-level model, and its failed test

**Models.** Three rungs, each predicting a game from games on earlier dates only: Elo (K 16, home advantage 20, season reversion 0.4); an xG logistic (each team's shrunk recent expected goals for and against, W = 40 games, K = 20 pseudo-games, ratings reset each season, fed to a logistic regression); and a Bayesian Poisson model (attack and defence per team, refitted weekly; 26 of 26 weekly fits passed convergence checks). <!-- src: docs/DECISIONS.md -->

**Selection on 2024-25 only.** A more complex model had to beat a simpler one by at least 0.002 in log loss. The xG logistic won (0.6693, calibration slope 0.86, against 0.6728 for Elo and 0.6678 for Poisson). <!-- src: reports/report.md -->

**Pass line, written before 2025-26 was touched (D51).** (1) Log loss below the always-predict-the-home-rate baseline, with the 95% bootstrap range (2,000 resamples, seed 42) of the gap above zero; (2) calibration slope in [0.8, 1.2]. A rehearsal reproduced the validation numbers exactly, then the test ran once. <!-- src: reports/report.md, reports/final_test_games.txt -->

| 2025-26 final (1,312 games) | log loss | Brier | slope | gap vs baseline (95% range) |
|---|---|---|---|---|
| baseline (always 0.5518) | 0.6940 | 0.2504 | n/a | n/a |
| Elo | 0.6905 | 0.2486 | 0.54 | +0.003 (-0.008 to +0.014) |
| xG logistic (chosen) | 0.6841 | 0.2456 | 0.74 | +0.010 (-0.0003 to +0.020) |
| Poisson | 0.6962 | 0.2513 | 0.37 | -0.002 (-0.011 to +0.006) |

**Result: FAIL.** The chosen model's range dips 0.0003 below zero and the slope 0.74 shows overconfidence. All three models were overconfident. The league home-win rate fell from 56.2% in 2024-25 to 52.2% in 2025-26, so models fitted on earlier seasons believed in too strong a home edge. Nothing was retuned. <!-- src: reports/report.md -->

**Why such a test is hard: a simulation study.** We built a world with known truth: each game's true home-win chance is drawn from the spread of our real predictions, games are simulated (seed 42, 2,000 simulations per setting), and every simulated model is scored with the same code and pass line. Three findings. <!-- src: reports/report.md -->

1. Even a perfect model that knows every true chance beats the baseline by only **0.017** in log loss. <!-- src: reports/report.md -->
2. An honest model with a true edge of 0.01 passes the pass line about 77% of the time at 2,000 games and 85% at 2,624; at 700 games even the perfect model passes only about 52% of the time. A model with no edge passes almost never. A fail is therefore not proof of no edge; a pass is strong evidence of one. <!-- src: reports/report.md -->
3. The slope check is weak alone: at 2,624 games an honest model still fails the 0.8 to 1.2 band 7% of the time, and a truly overconfident model (slope 0.75) passes it 27% of the time. <!-- src: reports/report.md -->

![Pass probability for models with a real edge, by number of games](../reports/sim_power.png)

A fourth finding concerns selection: choosing the best-looking of several equally good models inflates its apparent advantage by about 0.003 to 0.006 in log loss on average under our rules (an upper bound), more than every gain on which our earlier model choices were made. <!-- src: reports/report.md -->

## 6. The live forward test (design)

The remedy for a test that is both weak and easy to bend is data nobody can touch. The version-5 recipe, frozen on December 8, 2026, is a forward test: <!-- src: docs/DECISIONS.md -->

- **Recipe.** xG logistic, W = 40, K = 20; two coefficients fitted on the single full season before the predicted season; intercept fixed at the logit of the home-win rate of the two seasons before; ratings reset each season. Four candidate fixes for the overconfidence were declared in advance with a keep rule; one was kept (a home-ice intercept from recent seasons, gain 0.00018 in log loss, which is noise), so the fix menu did not repair the overconfidence, and the walk-forward slope is 0.795 (plain: 0.791). <!-- src: docs/DECISIONS.md -->
- **Predictions before games.** A nightly job on free GitHub Actions appends today's predictions to a file that is only ever added to; git timestamps prove each came before puck drop, and a daily OpenTimestamps stamp of the file provides an independent record.
- **Window and pass line.** Every regular-season game from December 8, 2026 to the end of 2027-28 (about 2,000 games), graded once at the end with the D51 pass line unchanged. One refit in September 2027 with the same recipe. An April 2027 report is progress, not a grade. <!-- src: docs/DECISIONS.md -->
- **Challengers.** Three frozen shadow models (recalibrated, more fit data, Elo) run beside the main model. A challenger wins only if its log-loss gain over the main model has a 98.33% range entirely above zero (a Bonferroni correction for three) and its slope lies in [0.8, 1.2]. <!-- src: docs/DECISIONS.md -->

**No results are reported here.** Live numbers are progress only and are graded at the end of 2027-28. Betting odds are never model input. <!-- src: docs/DECISIONS.md -->

## 7. A one-shot feature test

Eight ideas for improving the live model were pre-registered: (1) rest and back-to-backs; (2) games in the last 7 days; (3) travel distance and time zones; (4) special-teams xG; (5) score-adjusted ratings; (6) per-arena home advantage; (7) opponent-adjusted ratings; (8) the likely starting goalie's shrunk GSAx. A specification fixing every formula, window and shrinkage constant was frozen before any run. Each feature was added alone to V5 and scored on two walk-forward seasons (2024-25 fitted on 2023-24; 2025-26 fitted on 2024-25; 2,624 games). A feature is kept only if the paired bootstrap of per-game log loss (V5 minus V5 plus feature; 2,000 resamples, seed 42) has a **99.375% range** (Bonferroni for eight) entirely above zero and its slope lies in [0.8, 1.2]. Before any feature score was printed, the base reproduced the V5 walk-forward exactly; each feature also passed a "poison test" (garbage dated on or after a game's day changes none of that game's feature values). <!-- src: docs/DECISIONS.md, docs/TRIES.md -->

| feature | gain | 99.375% range | slope |
|---|---|---|---|
| rest | +0.00226 | -0.00177 to +0.00580 | 0.811 |
| games in last 7 days | +0.00179 | -0.00109 to +0.00464 | 0.813 |
| travel | -0.00004 | -0.00245 to +0.00214 | 0.780 |
| special teams | +0.00121 | -0.00091 to +0.00336 | 0.804 |
| score-adjusted | +0.00010 | -0.00087 to +0.00112 | 0.798 |
| arena home advantage | +0.00055 | -0.00213 to +0.00309 | 0.807 |
| opponent-adjusted | +0.00038 | -0.00055 to +0.00135 | 0.796 |
| goalie form | +0.00019 | -0.00319 to +0.00371 | 0.779 |

![Gain of each feature over V5 with its 99.375% range](../reports/feature_test_ranges.png)

No feature is kept and no new model was built. Given Section 5, a true gain of about 0.002 would not be detectable in 2,624 games. <!-- src: reports/report.md -->

**The ledger.** Every model, fix, grid and study the project has run is listed in `docs/TRIES.md`, failures included: 43 rows, or 446 trials once grids are expanded. It feeds a deflated Sharpe ratio used in the project's risk simulations. <!-- src: docs/DECISIONS.md -->

## 8. Limits

- **Public data ceiling.** No player tracking, screens, passes before the shot or goalie position.
- **Noise.** About 2,400 shots a season means luck alone moves a team's goals against by roughly 27; "no evidence of bad" is not proof of average. <!-- src: reports/report.md -->
- **Drift.** Goal rates, rebound and tip-in rates and the home-win rate change from season to season; the shot model failed one slice and the game model failed its final test for reasons that look like drift.
- **A weaker first season.** 2023-24 goalie estimates come from a model trained on one season. <!-- src: reports/report.md -->
- **Rank rule changed after seeing results (D33):** ranks were redefined as goals above an average goalie on the same workload; no verdict or GSAx value changed.
- **Held-out exposure, recorded.** Before the final shot-model test, the 2025 goal rate appeared once in a status file and in a sanity-check output; no setting was chosen with it. <!-- src: reports/report.md -->
- **Data-use signal** (Section 2) is ambiguous. <!-- src: reports/report.md -->
- **Simulation.** One world (our own 2025-26 spread); the zero-edge false-pass rate comes out 2.5% to 3.4% against 2.5% in theory. <!-- src: reports/report.md -->
- **Live results are not reported** and are graded once at the end of 2027-28. <!-- src: docs/DECISIONS.md -->

## 9. Reproducibility

One command per stage, fixed seeds and pinned package versions; the sequence is listed in `reports/report.md`. The final shot-model test (`src/final_test.py`) was run once and refuses to run again; the feature test (`src/feature_test.py`) likewise. Decisions and pass lines are logged in `docs/DECISIONS.md`.

## Acknowledgements and data

Benchmark shot data: MoneyPuck.com (free, non-commercial use; used as a yardstick only). Game events: the public NHL API.
