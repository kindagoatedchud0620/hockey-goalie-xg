# Is Leafs goaltending bad, or just unlucky?

**Answer: there is no evidence it was bad.** Over 2023-24 to 2025-26, Toronto's goalies saved about **18 goals more** than an average goalie would have on the same shots. The 95% range runs from **-30 to +66**, so the honest answer is "about average, maybe a little better". No single Leafs goalie-season was clearly below (or above) league average.

Every number below is printed by the pipeline (see "How to reproduce"). Decisions referenced as D1, D2, ... are logged in `docs/DECISIONS.md`.

---

## 1. The question

Leafs fans often blame the goalies. But goals against depend on two things: how hard the shots were, and how well the goalie stopped them. This project builds a shot model (expected goals, xG) that says how likely each shot was to go in. Then each goalie is scored by **goals saved above expected (GSAx)** = expected goals against minus actual goals against. Positive is good.

The model only counts if its probabilities are honest. So the main test is **calibration**: when the model says 8%, about 8% of those shots should go in.

## 2. Data

- Source: the public NHL play-by-play API. Regular season only, 5 seasons, 2021-22 to 2025-26. 6,560 games (1,312 per season).
- Shots on goal only: `shot-on-goal` and `goal` events. Missed and blocked shots are excluded (D3).
- Removed: shootout shots 2,738; empty-net shots 2,393; penalty shots 173 (D4, D5). From 394,495 shot events, **389,191 shots** remain.
- Goal rate by season: 9.29%, 9.56%, 9.65%, 10.00%, 10.44%. It rises every year. This drift matters below.
- Features (only facts known before the shot): distance, angle, shot type, rebound (same team, within 3 s, D9), seconds since the last event, last event type, skaters on each side, score difference, home/away. **No player or goalie ids.** A goalie id in the model would soak up the very skill we want to measure.

## 3. Model ladder

Three models, scored the same way. The split is by whole seasons, never shuffled (D11):

| | train | calibrate | test |
|---|---|---|---|
| Validation (all choices made here) | 2021 + 2022 | 2023 | 2024 |
| Final test (same frozen recipe, one season later) | 2022 + 2023 | 2024 | **2025, held out, run once** |

LightGBM settings were chosen inside the training seasons only and then frozen (D12). The calibration step is isotonic regression, fitted separately for rebound and non-rebound shots (D22, D24).

**Validation, 2024 (73,666 shots):**

| model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logistic regression | 0.29219 | 0.08464 | 0.741 | 0.0149 |
| LightGBM | 0.28801 | 0.08344 | 0.750 | 0.0081 |
| LightGBM + calibration | 0.28673 | 0.08314 | 0.755 | 0.0052 |

**Final test, held-out 2025 (72,525 shots), run once (D29):**

| model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| logistic regression | 0.30269 | 0.08826 | 0.731 | 0.0156 |
| LightGBM | 0.29271 | 0.08540 | 0.757 | **0.0043** |
| LightGBM + calibration (final model) | 0.29242 | 0.08528 | 0.759 | 0.0059 |

ECE (expected calibration error) is the average gap between predicted and actual goal rate, over 10 equal-size bins. 0.0059 means the model is off by about 0.6 goals per 100 shots.

## 4. Calibration test

**The pass line was written down before the held-out season was touched (D17, D18):**
1. ECE ≤ 0.010.
2. Every slice with 2,000+ shots (shot type, distance band, rebound, strength) has a gap ≤ 2 points.

**Result on 2025: FAIL.** Part 1 passes (ECE 0.0059). Part 2 fails on one slice:

- **Tip-ins:** predicted 17.3%, actual 13.3%, gap **+4.0 points** (5,426 shots).
- The other 14 big slices are all within 2 points. Worst passing slices: distance 0-10 ft +1.6, power play +1.1. Rebounds +0.5.

![Reliability, final test 2025](reliability_final.png)

**Why tip-ins fail:** drift. The tip-in goal rate fell every season: 16.9%, 15.9%, 15.1%, 14.8%, then 13.3%. A model that learns from earlier seasons over-rates them. This was flagged on validation before the final run (D20, D24). It was not fixed after the fact, and the line was not moved.

**Two honest notes:**
- On validation, every model over-rated rebounds by about 4 points, also because of drift (rebound goal rate fell from 21.4% to 16.4%). One pre-declared fix was tried on validation only: separate calibration for rebounds (D22). It worked (rebound gap +0.4 on validation, +0.5 on 2025) and was kept by a rule written before the try.
- On 2025, plain LightGBM had a **lower** ECE (0.0043) than the final calibrated model (0.0059). The calibration step helped on validation and on 2023, but not on 2025. The final model was chosen before the test and is not switched now.

## 5. Goalie ranking

- GSAx needs honest predictions: shots the model never trained on. So each season is predicted only from earlier seasons (D23): 2023 from 2021 (calibrated on 2022), 2024 from the validation recipe, 2025 from the final test. **2021 and 2022 get no ranking:** nothing earlier exists to predict them honestly.
- Each goalie's GSAx is shrunk toward the league average with empirical Bayes, fitted per season. Goalies with few shots are pulled harder. Each gets a 95% range. Only goalies with 500+ shots in a season get a rank (D26). Ranks are by goals above the average goalie on the same workload (D33).
- 299 goalie-seasons; **193 ranked** (66, 62, 65).
- Size of real goalie skill (spread of true GSAx per 100 shots): 0.59, 0.85, 0.75.
- League "average" is not exactly zero: each season's model has a small bias (mean GSAx per 100 shots: -0.51, -0.34, +0.23). Every verdict compares a goalie to that season's league mean, not to 0.
- **Only 3 of 193 ranked goalie-seasons are clearly above average, and none are clearly below.** One season of shots rarely proves anything about one goalie.

![Goalie ranking with 95% ranges, Leafs highlighted](goalie_ranking.png)

## 6. The Leafs

**Each goalie** (goals saved above an average goalie on the same shots, shrunk, with 95% range; rank among goalies with 500+ shots):

| goalie | season | shots | vs average goalie | 95% range | rank | verdict |
|---|---|---|---|---|---|---|
| Joseph Woll | 2023-24 | 770 | +1.2 | -6.5 to +8.9 | 24 of 66 | includes average |
| Martin Jones | 2023-24 | 574 | +0.3 | -5.6 to +6.3 | 36 of 66 | includes average |
| Ilya Samsonov | 2023-24 | 1,085 | -4.6 | -14.9 to +5.7 | 64 of 66 | includes average |
| Anthony Stolarz | 2024-25 | 955 | +10.0 | -1.5 to +21.5 | 8 of 62 | includes average |
| Joseph Woll | 2024-25 | 1,216 | +5.4 | -8.6 to +19.3 | 17 of 62 | includes average |
| Dennis Hildeby | 2025-26 | 548 | +2.6 | -4.3 to +9.5 | 22 of 65 | includes average |
| Anthony Stolarz | 2025-26 | 708 | -0.3 | -8.9 to +8.3 | 36 of 65 | includes average |
| Joseph Woll | 2025-26 | 1,220 | -0.9 | -14.2 to +12.3 | 44 of 65 | includes average |

Not ranked (under 500 shots): Murray and Hildeby in 2024-25, Primeau and Akhtyamov in 2025-26. Full table: `leafs_goalies.csv`.

**The whole team** (all Toronto goalies, compared with an average goalie on the same shots):

| season | shots | goals against | expected | vs average goalie | 95% range |
|---|---|---|---|---|---|
| 2023-24 | 2,429 | 246 | 226.1 | -7.5 | -34.5 to +19.6 |
| 2024-25 | 2,386 | 209 | 226.7 | +25.8 | -0.9 to +52.5 |
| 2025-26 | 2,638 | 271 | 277.1 | -0.1 | -29.4 to +29.2 |
| **3 seasons** | **7,453** | **726** | **729.9** | **+18.2** | **-29.8 to +66.1** |

**Verdict: not bad, not proven good.** Samsonov's 2023-24 was the weakest season (64th of 66), but even his range includes average. Stolarz's 2024-25 was the best (8th of 62), and his range includes average too.

## 7. What could be wrong (limits)

- **Noise is big.** About 2,400 shots a season means luck alone moves a team by roughly ±27 goals. A real gap of 10 to 15 goals a season would not show up. "No evidence of bad" is not "proof of average".
- **The model failed one calibration slice:** it over-rates tip-ins by about 4 points on 2025. Tip-ins are about 7% of shots, so goalies who face many tips get a small, uncorrected boost in GSAx.
- **Drift.** Goal rates change year to year (all shots up, rebounds and tip-ins down). Each season's model inherits some of last year's world.
- **2023-24 is the weakest season to trust:** its model learned from only one season (D23).
- **No tracking data:** no screens, passes before the shot, or goalie position. Public play-by-play has a ceiling.
- **Rank fix after seeing results (D33):** ranks first sorted on goals vs the model, which pushed busy goalies down in seasons where the model ran low. They were changed to goals vs an average goalie, the same measure the verdicts and the chart use. It moved Leafs ranks both ways (Jones 18th to 36th, Hildeby 28th to 22nd). No verdict or GSAx value changed.
- **Shrinkage treats each goalie-season on its own.** A goalie's other seasons are not pooled (a hierarchical model is on the Version 3 list).
- **Data quirks handled:** the feed leaves shot type off some goals. Left as is, "missing" would have revealed the answer, so the model fills it with "wrist" (D14). Goals and penalty shots also needed special handling (D3, D5).
- **Data-use signal (D92):** the NHL API hosts publish a Cloudflare `Content-Signal` of `search=yes, ai-train=no, use=reference` ("ai-train" = training or fine-tuning AI models), with no `Disallow` for the API paths. This project fits statistical models (logistic regression, gradient boosting) to public game events for a non-commercial study; we read that as outside the signal's aim, but it is ambiguous. We did not widen our use after finding it: the shift data needed for player value was not downloaded.
- **Held-out season exposure, recorded:** before the final test, the 2025 goal rate appeared once in a status file and in the sanity-check output. No model setting was chosen with it (D7, D16).

## 8. Version 2 experiment: does shooter skill help?

Some shooters finish better than others, and the MVP model has no idea who is shooting. So one feature was tested: **shooter skill** = the shooter's past goals per shot on goal, pulled toward the league rate (past goals + 100 × league rate) / (past shots + 100). "Past" means game dates strictly before this shot. The 100 and the pass rule were fixed before the run (D37).

- Same recipe as all model choices: train 2021 + 2022, calibrate 2023, test 2024 (73,666 shots). **2025 was not touched.** This is validation evidence only, because 2024 has been looked at many times.
- Rule, all three needed: ECE goes down; log loss goes down by at least 0.0005; no big slice newly fails the 2-point check.

| final calibrated model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|
| MVP features | 0.28673 | 0.08314 | 0.7545 | 0.00523 |
| MVP + shooter skill | 0.28637 | 0.08307 | 0.7551 | 0.00457 |

**Result: does not pass the rule.** ECE improved and no slice newly failed, but log loss improved by only 0.00035, short of 0.0005. The tip-in slice still fails (+3.4 points).

**Shooters split into thirds by skill** (2024, actual goal rate vs predicted):

| third | shots | actual | MVP | with shooter skill |
|---|---|---|---|---|
| low skill | 24,556 | 5.9% | 5.9% | 5.5% |
| middle | 24,555 | 10.7% | 11.1% | 10.7% |
| high skill | 24,555 | 13.4% | 12.5% | 13.4% |

**Reading it:** shooter skill is real. The top third scores more than twice as often as the bottom third. The MVP model under-rates the best shooters by about 0.9 points, and the feature fixes that. But it over-corrects the weakest third (5.5% predicted vs 5.9% actual), and the overall gain is small. The MVP model stays official, and the goalie results do not change (D38).

**What it means for goalies:** a goalie who faced many shots from elite shooters is slightly under-credited by the MVP model. The effect is small next to the noise in section 6.

## 9. Version 2 comparison: our model vs MoneyPuck

**Source: MoneyPuck.com** (free shot data, non-commercial use). MoneyPuck is a public expected-goals model. It is used here as a yardstick only, never as training input (D39).

- Seasons 2023-24 and 2024-25 only. **2025 was not downloaded or loaded.**
- Their shots were matched to ours by game, period, second and shooter: 99.8% of our 2023 shots and 99.5% of 2024 matched. Goal flags agree on every matched shot but one. All numbers below use the same matched shots for both models.
- MoneyPuck's xG covers all unblocked attempts, misses included, so raw it runs too low for shots on goal. It was converted with isotonic regression fitted on the **season before** (2022 converts 2023, 2023 converts 2024), the same step-forward rule our model follows.

**Shot level:**

| season | model | log loss | Brier | AUC | ECE |
|---|---|---|---|---|---|
| 2023-24 (78,839 shots) | ours | 0.28130 | 0.08111 | 0.753 | 0.0054 |
| | MoneyPuck, converted | 0.26729 | 0.07675 | 0.783 | 0.0104 |
| 2024-25 (73,329 shots) | ours | 0.28697 | 0.08325 | 0.755 | 0.0050 |
| | MoneyPuck, converted | 0.27784 | 0.07984 | 0.769 | 0.0042 |

- **MoneyPuck separates goals from saves better.** Its log loss is lower in both seasons, and the gap is well clear of luck: 0.014 in 2023 (95% range 0.012 to 0.016) and 0.009 in 2024 (0.008 to 0.011).
- **Calibration is a tie.** Ours is better in 2023 (0.0054 vs 0.0104), theirs slightly better in 2024 (0.0042 vs 0.0050).
- **They miss in different places.** MoneyPuck over-rates rebounds by 5 to 7 points; ours by 0.2 to 2.3. Ours over-rates tip-ins by 3.2 points in 2024; theirs by 1.9.

![Reliability: ours vs MoneyPuck](reliability_moneypuck.png)

**Goalie level** (same goalie method, run once on each model's numbers):

| season | ranked goalies | rank agreement (Spearman) | goalies moving 15+ places |
|---|---|---|---|
| 2023-24 | 66 | 0.90 | 6 |
| 2024-25 | 62 | 0.96 | 0 |

- The two models rank goalies almost the same way. The biggest disagreement is Georgiev in 2023-24 (61st for us, 21st for MoneyPuck, a gap of 5.5 goals), well inside his range.
- **No Leafs verdict changes.** Every Leafs goalie-season still includes average under both models. The largest Leafs shift is Woll 2024-25: +5.6 goals vs average for us, +8.2 for MoneyPuck. Samsonov stays near the bottom (64th vs 62nd of 66) and Stolarz near the top (8th vs 6th of 62).

**Reading it:** MoneyPuck is the better shot model. That is expected: it likely uses more inputs per shot, and its model may have been trained on these same seasons, which would favour it. Our 2023 predictions also come from a model trained on one season only. **But the goalie answer barely moves when the shot model changes, so the Leafs answer does not depend on our model's weaknesses.**

## 10. Version 3: pooling each goalie's seasons (hierarchical model)

Until now each goalie-season stood alone. A hierarchical model (PyMC) gives each goalie a **career level** plus a **season wobble**, so a goalie's other seasons inform each one (D41). Same inputs as section 5: goals above the average goalie per goalie-season, 2023-24 to 2025-26, with its known luck noise. No shot model was rerun.

- **Fit checks** (0 divergences, R-hat under 1.01, effective samples 400+): passed after raising the sampler's `target_accept` setting to 0.99 (the default 0.8 gave 205 divergences, 0.95 gave 2). This setting makes the sampler take more careful steps; it does not change the model or the data. The user approved the change (D42).
- **How big is real goalie skill?** Career spread between goalies: 0.34 goals per 100 shots (95% range 0.03 to 0.61). Year-to-year wobble for one goalie: 0.47 (0.14 to 0.73). **A goalie's swing from one season to the next is as big as the steady gap between goalies.**

**The test, fixed before the run:** fit on 2023-24 and 2024-25 only, then predict each goalie's 2025-26 number (64 goalies with 500+ shots). The hierarchical model becomes official only if its error is strictly lower.

| method | prediction error (lower is better) |
|---|---|
| current (each goalie's latest earlier season, shrunk) | 1.193 |
| hierarchical (career level) | 1.197 |
| always guess "average" | 1.222 |

**Result: it does not win.** It is a tie in practice (the difference is far inside its 95% range of −0.22 to +0.20). Neither method beats "everyone is average" by much (about 2%). **Last season's goalie numbers barely predict next season's.** The section 5 table stays official.

**The Leafs under both methods:** no verdict changes. Every range still includes average.

| goalie | season | current | hierarchical |
|---|---|---|---|
| Ilya Samsonov | 2023-24 | −4.6, 64th | −5.3, 63rd |
| Joseph Woll | 2023-24 | +1.2, 24th | +1.6, 26th |
| Martin Jones | 2023-24 | +0.3, 36th | +0.3, 35th |
| Anthony Stolarz | 2024-25 | +10.0, 8th | +7.5, 7th |
| Joseph Woll | 2024-25 | +5.4, 17th | +3.7, 16th |
| Anthony Stolarz | 2025-26 | −0.3, 36th | +2.1, 21st |
| Joseph Woll | 2025-26 | −0.9, 44th | +0.6, 35th |
| Dennis Hildeby | 2025-26 | +2.6, 22nd | +1.7, 27th |

**Career levels** (goals above average per 1,000 shots, 95% range): Stolarz +3.7 (−2.1 to +12.2), Woll +1.1 (−4.5 to +7.7), Hildeby +0.8 (−5.9 to +8.3), Samsonov −2.3 (−9.8 to +3.6). All four include zero.

**Reading it:** pooling seasons does not sharpen the Leafs answer. It backs it: goalie seasons are mostly noise, and no Leafs goalie is clearly good or bad, by season or by career.

## 11. Version 3: goalies or defense?

Goals against depend on two things: the shots a team allows, and the goalie stopping them. Each team-season's goals against, compared with an average team, is split into three pieces that add up exactly (D43). **Positive = more goals against than average (worse).**

- **Volume:** allowed more shots on goal than average.
- **Quality:** the shots allowed were more dangerous than average (by our expected goals).
- **Goalie:** more goals than an average goalie would allow on those same shots. Only this piece has a luck range.

All 32 teams, 2023-24 to 2025-26, from the same honest predictions as section 5. No shot model was rerun.

**The Leafs** (goals; rank of 32, 1 = best):

| season | volume | quality | goalie (95% luck range) | total |
|---|---|---|---|---|
| 2023-24 | −3.8 (16th) | +3.2 (23rd) | +8.4 (−20.0 to +36.8), 23rd | +7.8 (20th) |
| 2024-25 | +8.4 (25th) | −7.2 (8th) | −22.5 (−49.8 to +4.7), 4th | −21.3 (7th) |
| 2025-26 | **+38.8 (32nd)** | −6.6 (6th) | +2.2 (−26.3 to +30.6), 17th | +34.4 (30th) |
| **3 seasons** | **+43.4** | **−10.6** | **−11.9 (−60.5 to +36.6)** | **+20.8** |

![Defense vs goalie, every team-season, Leafs in blue](team_split.png)

**Reading it:**
- Over three seasons the Leafs gave up about **21 more goals than an average team**. The cause is **shot volume (+43)**: in 2025-26 they allowed more shots on goal than any other team (2,638, against an average of 2,266).
- The shots they allowed were *easier* than average (−11), and their goalies were slightly better than average (−12), though the goalie range easily includes zero.
- **So the Leafs' goals-against problem is how many shots get through, not the goalies.**

**Notes:**
- The goalie piece here uses the league's goals ÷ expected goals for "average". Section 6 uses the goalie table's league mean. They agree in sign and story but differ by up to 3 goals a season (three seasons: −11.9 here vs −18.2 in section 6, with the sign flipped to "goals against"). Section 6 stays the official goalie number.
- Shots on goal only: blocked and missed shots are not in "volume".
- Volume is not purely defense. Teams that lead tend to allow more shots late in games.
- Defense and goalie can blur: a goalie who gives up rebounds creates extra and harder shots.

## 12. Version 4: predicting who wins the game

The next step toward a moneyline predictor: a win chance for every game, not just every shot (D49 to D56). The target is "home team wins", overtime and shootouts included, which is how a moneyline settles.

**Three models, simplest first** (each predicts a game using only games on earlier dates):
1. **Elo:** one rating per team, nudged after every game. Settings fitted on 2021-22 and 2022-23.
2. **xG logistic:** each team's recent expected goals for and against (from this project's shot model, which never saw the games it scores), turned into a win chance by logistic regression.
3. **Bayesian Poisson (PyMC):** an attack and a defense strength per team, refitted every week, then goals simulated.

**Choosing a model, on 2024-25 only.** A more complex model had to beat a simpler one by at least 0.002 in log loss (D52). The xG logistic won: it beat Elo by 0.0036. Poisson was lower again, but only by 0.0015, so it did not take over.

| 2024-25 validation (1,312 games) | log loss | calibration slope |
|---|---|---|
| always the home-win rate (baseline) | 0.6862 | — |
| Elo | 0.6728 | 0.77 |
| **xG logistic (chosen)** | **0.6693** | **0.86** |
| Poisson | 0.6678 | 1.09 |

**The pass line, written down before 2025-26 was touched (D51).** Both had to hold:
1. Beat the baseline, with the 95% bootstrap range of the gap fully above zero.
2. Calibration slope between 0.8 and 1.2. Under 1 means the model is overconfident: its favourites are not as safe as it says.

The user approved the test after a rehearsal reproduced the validation numbers exactly (D55, D56). It ran once, with the code pinned.

**Final test, 2025-26 (1,312 games): FAIL.**

| model | log loss | Brier | calibration slope | gap vs baseline (95% range) |
|---|---|---|---|---|
| baseline (always 0.552) | 0.6940 | 0.2504 | — | — |
| Elo | 0.6905 | 0.2486 | 0.54 | +0.003 (−0.008 to +0.014) |
| **xG logistic (chosen)** | **0.6841** | **0.2456** | **0.74** | **+0.010 (−0.0003 to +0.020)** |
| Poisson | 0.6962 | 0.2513 | 0.37 | −0.002 (−0.011 to +0.006) |

- **Part 1 fails by a hair.** The chosen model beat the baseline on average (0.010), but the 95% range dips 0.0003 below zero.
- **Part 2 fails clearly.** The slope is 0.74: the model is overconfident.
- All three models were overconfident on 2025-26. Poisson, the best on validation, was the worst here, and lost to the baseline.
- The home-win rate fell from 56.2% in 2024-25 to 52.2% in 2025-26. The models learned home ice from seasons when it was stronger.
- Nothing was retuned and the pass line was not moved. (The saved output labels the baseline's seasons "2023-26"; it means 2023-24 and 2024-25. The number is right.)

**What it means:** the model picks winners a little better than a coin weighted to the home team, but its probabilities are not honest enough to bet with. A moneyline model lives on honest probabilities, so **this is not ready for betting**, and the test says so before any money could be lost. Likely causes (untested guesses): one season of fit data, ratings that reset every season, and a home-ice edge that shrank.

## 13. Is the edge real? A simulation study

A quant's first rule for any backtest: before trusting a test, check it in a world where you already know the answer (D65, D66). We built that world: each game's TRUE home-win chance is drawn from the spread of our real 2025-26 predictions, games are played out by computer thousands of times (seed 42, 2,000 simulations per setting), and every model is scored with the same code and the same pass line (D51) as the real tests. Full tables: `reports/sim_study.md`.

**1. Hockey games are close to coin flips.** Even a perfect model, one that knows every game's true chance, beats "always pick the home team" by only **0.017** in log loss. Our models' real edge, about 0.010 to 0.013, is over half of that ceiling.

**2. Power: does an honest model with a real edge pass the pass line?** For a calibrated model (it knows part of the truth and is honest about how much):

| true edge | 700 games | 2,000 games | 2,624 games |
|---|---|---|---|
| 0 (no edge) | 2% | 0% | 0% |
| 0.005 | 1% | 44% | 58% |
| 0.010 | 24% | 77% | 85% |
| 0.017 (perfect) | 52% | 89% | 93% |

![power](sim_power.png)

- With about 2,000 live games, a real 0.01 edge passes about three times in four. **A fail is not proof of no edge; a pass is strong evidence of one** (a no-edge model passes almost never).
- At 700 games (one half-season), even a perfect model fails half the time. That is why the live test runs to 2028 (D58), and why the April 2027 check is a progress report, not a grade.

**3. The slope check is a weak test on its own.** At 2,624 games a perfectly honest model still fails the 0.8 to 1.2 band 7% of the time, and a truly overconfident model (slope 0.75) slips through 27% of the time. The V4 final-test slope (0.74) is real evidence of overconfidence; the V5 walk-forward slope (0.795) is not distinguishable from 0.8.

![slope](sim_slope.png)

**4. Too many tries.** When several equally good models are compared and the best-looking one is picked, the winner looks better than it is: by about 0.003 to 0.006 in log loss on average with our rules, more than every gain we chose a model on (V4: 0.0036; V5: 0.0002). This is an upper bound (our simulated candidates differ more than real near-copies do), but the lesson stands: those choices were consistent with luck. Quants correct for this the same way (the "deflated Sharpe ratio").

![selection](sim_selection.png)

**One mistake, caught and fixed:** the first version built its "real edge" models by adding noise to the truth, which secretly made them overconfident (true slope 0.58 to 0.72), so they failed the slope check for a real reason. The calibrated models above fix that (true slope 1.00). Both versions are in the full tables.

Limits: one world (our own 2025-26 spread); 500 bootstrap resamples inside each simulation (the real tests use 2,000); the zero-edge false-pass rate comes out 2.5% to 3.4%, close to the 2.5% theory says. Information only: no rule or pass line was changed because of these results.

## How to reproduce

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python src/download_games.py      # 6,560 games into data/raw/ (resumable; rerun if it stalls)
python src/parse_shots.py         # data/processed/shots.parquet
python src/check_shots.py         # sanity check
python src/train_models.py        # validation 2024, predictions.parquet
python src/write_oos.py           # honest predictions for 2023 and 2024
python src/final_test.py --rehearsal   # repeats the validation numbers; never loads 2025
python src/final_test.py --reproduce    # rebuilds the 2025 predictions and checks they match final_test.txt exactly
python src/goalie_eval.py         # goalie table and Leafs tables
python src/try_shooter_skill.py    # Version 2 experiment (validation 2024 only)
python src/download_moneypuck.py   # MoneyPuck shot files 2022-2024 (free, credit MoneyPuck.com)
python src/moneypuck_match.py      # match their shots to ours
python src/compare_moneypuck.py    # shot-level comparison
python src/moneypuck_goalies.py    # goalie-level comparison
python src/goalie_hier.py          # Version 3 hierarchical goalie model
python src/hier_prediction_check.py   # its 2025-26 prediction test
python src/team_split.py           # Version 3 goalie vs defense split
python src/run_games.py            # Version 4 game models, 2024-25 validation
python src/final_test_games.py --rehearsal   # repeats the validation; never loads 2025-26
python src/sim_study.py            # V6 simulation study (about 3 minutes, seed 42)
pytest
```

The final test (`src/final_test.py --confirm-m5-approved`) was run once on 2025, and its output is `reports/final_test.txt`. It refuses to run again. `--reproduce` only re-creates the same 2025 predictions for the goalie tables, and stops if any number differs from the record. Nothing is chosen in it.
