# How to build an expected-goals model that tells the truth about its own accuracy

*By {{AUTHOR}}. Part 2 of 4. Code and data pipeline: [github.com/kindagoatedchud0620/hockey-goalie-xg](https://github.com/kindagoatedchud0620/hockey-goalie-xg).* <!-- src: reports/report.md -->

An expected-goals (xG) model says things like "this shot goes in 8% of the time." Most write-ups ask whether the model ranks shots well. I care about a different question: **when it says 8%, do about 8% of those shots go in?** That property is called calibration. Without it, every number built on top of the model, like a goalie's "goals saved above expected," is quietly wrong. <!-- src: reports/report.md -->

This post is about how I tried to build a model whose percentages are honest, how I tested that, and what happened when the test failed.

## Step 1: Use only what was known before the shot <!-- src: reports/report.md -->

The model reads 389,191 shots on goal from five NHL regular seasons (2021-22 to 2025-26). Missed and blocked shots, shootout shots, empty-net shots and penalty shots are removed. Its inputs are distance, angle, shot type, rebound, time since the last event, skaters on each side, and the score. All of them exist before the puck is shot. <!-- src: reports/report.md -->

Two inputs are banned on purpose. **No goalie id**, because the goalie's skill is the thing I want to measure afterwards, and a model that knows the goalie would soak it up. And nothing measured after the shot.

A sneaky leak turned up anyway. In the raw feed, 48 of 48 shots with a missing shot type (in the first four seasons) were goals. A model could learn "missing type means goal" and look brilliant. The fix is boring: fill the missing value with "wrist" and add a check that every column with gaps has a goal rate similar to the rest. **If a gap only ever appears on one outcome, the gap is the answer.** <!-- src: docs/DECISIONS.md -->

## Step 2: Split by time, never by shuffling <!-- src: reports/report.md -->

Shots from one game share a goalie, a rink and a night. If you shuffle them across a train and test set, the test set has seen its own game. I split by whole seasons: <!-- src: reports/report.md -->

| | train | calibrate | test |
|---|---|---|---|
| Validation (all choices made here) | 2021, 2022 | 2023 | 2024 |
| Final test | 2022, 2023 | 2024 | **2025, held out** |

The model is a gradient-boosted tree (LightGBM), followed by a calibration step (isotonic regression, fitted on the separate "calibrate" season). Settings were chosen inside the training seasons, then frozen.

## Step 3: Write the pass line before you look <!-- src: reports/report.md -->

Before touching the 2025 season I wrote down what would count as a pass: <!-- src: reports/report.md -->

1. The average calibration gap (ECE, over 10 equal-size bins) must be at most 0.010. <!-- src: reports/report.md -->
2. Every slice with 2,000 or more shots (each shot type, distance band, rebound or not, even strength or power play) must be within 2 percentage points. <!-- src: reports/report.md -->

Then I ran it once.

## The result: a fail, on one slice <!-- src: reports/report.md -->

| 2025, held out (72,525 shots) | log loss | AUC | ECE |
|---|---|---|---|
| logistic regression | 0.30269 | 0.731 | 0.0156 |
| LightGBM | 0.29271 | 0.757 | 0.0043 |
| LightGBM + calibration (final model) | 0.29242 | 0.759 | 0.0059 |

Part 1 passed: ECE 0.0059, which means the model is off by about 0.6 goals per 100 shots. Part 2 **failed**. Tip-ins were predicted at 17.3% and went in 13.3% of the time, a gap of 4.0 points over 5,426 shots. The other 14 large slices were all inside 2 points. <!-- src: reports/report.md -->

![Reliability curve on the held-out 2025 season](../reports/reliability_final.png)

## Why: the game keeps changing

Tip-in goal rates fell every season: 16.9%, 15.9%, 15.1%, 14.8%, then 13.3%. A model trained on earlier seasons learns last year's hockey and over-rates tip-ins today. Rebounds showed the same drift on validation (their goal rate fell from 21.4% to 16.4%). I tried one fix for rebounds, fitting the calibration step separately for rebound and non-rebound shots. I had decided that rule in advance, and it worked: the rebound gap went to +0.4 points on validation and +0.5 on 2025. <!-- src: reports/report.md -->

Nobody could fix the tip-in miss without breaking the rules. The test had been run, the line had been written first, and a result you can re-run until it passes is not a test. **The report says FAIL, and the pass line was not moved.**

Two more uncomfortable facts, also in the report:

- On 2025 the plain LightGBM (ECE 0.0043) was *better calibrated* than my final calibrated model (0.0059). The calibration step helped on validation and not on the final test. I did not switch models afterwards. <!-- src: reports/report.md -->
- A public yardstick, MoneyPuck's xG model, separates goals from saves better than mine: its log loss is lower by 0.014 in 2023-24 and 0.009 in 2024-25. Calibration was a tie. Better ranking did not change any goalie verdict I cared about, which is a separate story (part 1). <!-- src: reports/report.md -->

## What I would tell someone building one

1. **Define calibration as the goal and a number for it.** ECE is crude, but it forces a yes or no.
2. **Hunt for leaks that look like missing data.** Check every column's missing rows against the outcome.
3. **Split by time.** If the world drifts, a shuffled split hides it.
4. **Write the pass line first, and do not move it.** The tip-in fail is more useful to a reader than a pass would have been: it says exactly where the model cannot be trusted.
5. **Expect drift.** Goal rates rose from 9.29% to 10.44% across these five seasons. A model that hides this is not honest. <!-- src: reports/report.md -->

Limits, plainly: public play-by-play has no player tracking, no screens and no passes before the shot, so every xG model on this data has a ceiling. All numbers above come from `reports/report.md` and `docs/DECISIONS.md` (D14, D17, D18, D22).

*Benchmark data: MoneyPuck.com.*

*Next: how I pre-registered a game-prediction model, watched its first version fail its own test, and what a live forward test needs to be believable.*
