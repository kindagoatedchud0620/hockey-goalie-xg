# How to pre-register a sports model, and why mine failed its first test

*By {{AUTHOR}}. Part 3 of 4. Code and data pipeline: [github.com/kindagoatedchud0620/hockey-goalie-xg](https://github.com/kindagoatedchud0620/hockey-goalie-xg).* <!-- src: reports/report.md -->

Sports models are easy to flatter. Try twenty ideas on last season's games, keep the one that looks best, and report that number. The result is real in the sense that it happened, and useless in the sense that it will not repeat. Pre-registration is the cure: **write down what you will test and what counts as passing before you see the result, then run it once.**

Here is what that looked like for an NHL win-probability model, including the part where it failed.

## The model and the pass line

The game model predicts the chance that the home team wins. Its inputs are each team's recent expected goals for and against, built from the shot model in part 2. Three versions competed on the 2024-25 season. The xG logistic won, with log loss 0.6693 and calibration slope 0.86. <!-- src: reports/report.md -->

Before the held-out 2025-26 season was touched, the pass line was written down. Both parts had to hold: <!-- src: reports/report.md -->

1. **Beat the baseline.** Log loss lower than always predicting the league home-win rate, and the 95% bootstrap range of the gap entirely above zero. <!-- src: reports/report.md -->
2. **Be honest about confidence.** Calibration slope between 0.8 and 1.2. Under 1 means overconfident: favourites are not as safe as the model says. <!-- src: reports/report.md -->

A rehearsal on the old season reproduced the validation numbers exactly. Then the real test ran once, with the code pinned.

## It failed <!-- src: reports/report.md -->

| 2025-26, 1,312 games | log loss | calibration slope | gap vs baseline (95% range) |
|---|---|---|---|
| baseline (always 0.552) | 0.6940 | n/a | n/a |
| xG logistic (chosen) | 0.6841 | 0.74 | +0.010 (-0.0003 to +0.020) |

Part 1 failed by a hair: the model beat the baseline on average, but the range dipped 0.0003 below zero. Part 2 failed clearly: slope 0.74. Meanwhile the league's home-win rate fell from 56.2% to 52.2%, and a model fitted on the earlier seasons still believed in the stronger home edge. <!-- src: reports/report.md -->

The temptation at this point is enormous. Change the window, add a feature, re-run. I did not. Nothing was retuned, and the pass line was not moved. The report says FAIL.

## What a coin-flip sport does to your test

A natural question: was the test too harsh? I built a world where I knew the answer. Every game's true win chance was drawn from the spread of my real predictions, games were played by computer thousands of times, and each simulated model was graded with the same code and the same pass line.

- Hockey is close to a coin flip. Even a *perfect* model that knows every true chance beats the always-home baseline by only **0.017** in log loss. <!-- src: reports/report.md -->
- An honest model with a real edge of 0.01 passes the test about 77% of the time at 2,000 games, and 85% at 2,624. A model with no edge passes almost never. <!-- src: reports/report.md -->
- At 700 games, about a half season, even the perfect model passes only about half the time. <!-- src: reports/report.md -->

So a fail is not proof of no edge, and a pass is strong evidence of one. That shaped the next step: **a test needs enough games**, and one season is not enough.

![How often a model with a real edge passes the pass line, by number of games](../reports/sim_power.png)

## The live forward test

The cleanest pre-registration is one the future checks for you. The fixed version of the model went live on December 8, 2026: <!-- src: docs/DECISIONS.md -->

- **The recipe is frozen.** One more version had to fix the overconfidence first, from a menu of four fixes written down in advance with a keep rule. It did not fix it: the one fix kept won by 0.00018 in log loss, which is noise, and the walk-forward slope is 0.795. The report says so. The rule was not bent to get a better-looking result. <!-- src: docs/DECISIONS.md -->
- **Predictions are committed before games start.** A nightly GitHub Actions job downloads yesterday's games and appends today's predictions to a file that is only ever added to. Git timestamps prove each prediction came before puck drop. A daily OpenTimestamps stamp of the file adds a second, independent timestamp.
- **The test window is every regular-season game from December 8, 2026 to the end of 2027-28,** about 2,000 games. The pass line is the same one that failed above, pooled over all games. <!-- src: docs/DECISIONS.md -->
- **One refit, in September 2027, with the same recipe.** An April 2027 check is a progress report, not a grade. Nothing is graded until the window closes. <!-- src: reports/report.md -->
- **Challengers are declared up front.** Three shadow models run beside the main one, frozen before any live result. A challenger replaces the main model only if its range, widened to 98.33% because there are three of them (a Bonferroni correction), sits entirely above zero and its slope is in the band. <!-- src: docs/DECISIONS.md -->

## Count everything, including the failures

The last piece is a ledger. `docs/TRIES.md` lists every model, fix, grid and study the project has run, failures included: 43 rows, or 446 trials once grids are expanded. A pass means little unless you know how many times you swung. That ledger also feeds a "deflated" Sharpe ratio used elsewhere in the project, which discounts a result by the number of tries behind it. <!-- src: docs/DECISIONS.md -->

## The checklist

1. Write the pass line before you look, with numbers.
2. Run the final test once. Keep a log of the outcome whatever it is.
3. Check your test in a simulated world where you know the answer. It tells you whether a fail means anything.
4. Move to forward data you cannot touch: commit predictions before the games.
5. Keep a ledger of every try.
6. Say fail when it fails.

Live results are progress only until the window closes at the end of 2027-28. Every number here comes from `reports/report.md`, `reports/sim_study.md` and `docs/DECISIONS.md` (D51, D58, D61, D73). <!-- src: docs/DECISIONS.md -->

*Next: I took the rule for adding features seriously and tested eight ideas at once. Zero passed.*
