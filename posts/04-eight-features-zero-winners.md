# Eight features, zero winners: what a strict test taught me about hockey

*By {{AUTHOR}}. Part 4 of 4. Code and data pipeline: [github.com/kindagoatedchud0620/hockey-goalie-xg](https://github.com/kindagoatedchud0620/hockey-goalie-xg).* <!-- src: reports/report.md -->

Every hockey fan has a theory about what the numbers miss. Tired teams lose on the second night of a back-to-back. Long flights hurt. Some arenas are loud. Goalies get hot. I took eight of these ideas, wrote down exactly how to test each one before running anything, and ran the test once.

**None of them passed.** This post is about why that is a good result, and what it says about predicting hockey.

## The baseline

The model that is running live is called V5. It predicts each game from the teams' recent expected goals, with a home-ice edge fixed from the two earlier seasons. Its record on two walk-forward seasons (2024-25 and 2025-26, 2,624 games, each predicted from earlier seasons only) is a log loss of 0.67724 and a calibration slope of 0.795. <!-- src: docs/DECISIONS.md -->

## The eight ideas

Each was added **alone** to V5:

1. Rest days and back-to-backs
2. Games played in the last 7 days <!-- src: reports/report.md -->
3. Travel distance and time zones crossed since the last game
4. Special teams: power-play expected goals for and short-handed expected goals against
5. Score-adjusted ratings (teams that lead shoot less, so shots count differently by score)
6. A separate home-ice edge for each arena, shrunk toward the league value
7. Opponent-adjusted ratings (credit for scoring on a leaky defence counts for less)
8. Goalie form: the likely starter's shrunk goals saved above expected (a rating of how well he has done, not his identity; the goalie's id is never an input)

## The rules, written first

Before any result existed, I posted the exact formula for every feature (windows, how much to shrink, how to guess the starting goalie) in a spec, and the project manager froze it. The pass rule:

- The paired bootstrap of per-game log loss (V5 minus V5 plus the feature), 2,000 resamples, seed 42, pooled over both seasons, must have a **99.375% range entirely above zero**. <!-- src: docs/DECISIONS.md -->
- And the calibration slope must be between 0.8 and 1.2. <!-- src: reports/report.md -->

Why 99.375%? Eight tests means eight chances to get lucky. With the usual 95% range there is roughly a one-in-five chance that at least one of eight useless features passes by luck alone. Splitting the 5% error budget across eight tests (a Bonferroni correction, 1 minus 0.05 divided by 8) gives 99.375%. <!-- src: docs/DECISIONS.md -->

Two more guards: the base model had to reproduce the V5 numbers *exactly* before any feature score was printed, and every feature had to pass a "poison test": scramble everything dated that day or later, and the feature's value for that day must not change. That proves no feature peeks at the future.

## The result

![Log-loss gain of each feature, with its 99.375% range](../reports/feature_test_ranges.png) <!-- src: docs/TRIES.md -->

| feature | gain over V5 | 99.375% range | slope |
|---|---|---|---|
| rest | +0.00226 | -0.00177 to +0.00580 | 0.811 |
| games in last 7 days | +0.00179 | -0.00109 to +0.00464 | 0.813 |
| travel | -0.00004 | -0.00245 to +0.00214 | 0.780 |
| special teams | +0.00121 | -0.00091 to +0.00336 | 0.804 |
| score-adjusted | +0.00010 | -0.00087 to +0.00112 | 0.798 |
| arena home edge | +0.00055 | -0.00213 to +0.00309 | 0.807 |
| opponent-adjusted | +0.00038 | -0.00055 to +0.00135 | 0.796 |
| goalie form | +0.00019 | -0.00319 to +0.00371 | 0.779 |

Every range includes zero. Rest looks best (gain +0.0023), but its range reaches down to -0.00177. Four features also fall outside the slope band. No feature was kept, so no new model was built, and the live model is unchanged. <!-- src: reports/feature_test_table.csv, reports/feature_test.md, docs/DECISIONS.md -->

## What this does and does not mean

**It does not mean rest does not matter.** It means two seasons and 2,624 games are too few to see a gain this small. A simulation I ran earlier shows how thin the margin is: even a perfect model that knows every game's true chance beats the always-home baseline by only 0.017 in log loss, so a real edge of 0.002 would be hidden by luck. A test like this can only find large effects. <!-- src: reports/report.md -->

**It does mean the idea that "everyone knows this matters" is not a result.** Fans, broadcasters and bettors believe in rest and travel. Added to a model that already knows how each team has been playing, they bring almost nothing that two seasons of data can confirm. My guess, not something I tested: a team's own recent shots and chances already carry much of what a tired roster would show.

**And it is a reminder about luck in sorting.** In an earlier simulation, picking the best-looking of several equally good models looked better than it was by about 0.003 to 0.006 in log loss on average. The best feature here, rest, gained 0.0023. That is the same order of size as the luck from picking a winner out of several candidates (that simulation is an upper bound, so read it loosely). <!-- src: reports/report.md, docs/DECISIONS.md -->

Every result went into the project's ledger of tries, kept or not. A set of eight honest zeros is not a failure of the method. It is the method working: it did not let eight plausible stories become eight false features.

## What I would do differently

- **Add data, not ideas.** The live forward test collects more games every night; a second look at these features, as a new pre-registered test, is possible once there are more.
- **Test a smaller menu.** Eight features cost a stricter line. Fewer, better-motivated features would cost less.
- **Say it before you see it.** Writing the rule first is what makes "none" believable.

Numbers come from `reports/feature_test.md`, `reports/sim_study.md` and `docs/TRIES.md` (rows 26 to 33), and the rules from decisions D90 and D91. Live results are progress only, graded at the end of 2027-28. <!-- src: docs/DECISIONS.md -->

*This is the last of four posts. The first, on Leafs goaltending, is the place to start.*
