# It's not the goalies: what 389,000 shots say about the Leafs <!-- src: reports/report.md -->

*By {{AUTHOR}}. Part 1 of 4. Code and data pipeline: [github.com/kindagoatedchud0620/hockey-goalie-xg](https://github.com/kindagoatedchud0620/hockey-goalie-xg).* <!-- src: docs/DECISIONS.md -->

Every time the Leafs lose a big game, the same name comes up: the goalie. Too many soft goals, not enough big saves. It feels true. But "it feels true" isn't evidence, so I checked.

I built a model from every shot on goal in five NHL regular seasons, 389,191 of them, and asked one question: **is Leafs goaltending bad, or just unlucky?** <!-- src: reports/report.md -->

The short answer: **the goalies are fine. The problem is how many shots get to them.**

## How do you judge a goalie fairly?

Save percentage is unfair to goalies. Stopping 30 shots from the blue line is easy. Stopping 30 rebounds from the crease is not. A goalie behind a leaky team looks worse than he is. <!-- src: reports/report.md -->

So the model looks at every shot and asks: *how often does a shot like this go in?* It uses only what's known before the puck is shot: distance, angle, shot type, whether it's a rebound, the score, and how many skaters are on the ice. The answer is the shot's **expected goals**. A shot from right in front of the net goes in far more often than one from the blue line.

Add those up over a season and you get the goals an *average* goalie would have allowed on the same shots. Compare that with the goals actually allowed and you get **goals saved above expected**. That's a fair goalie score.

One rule mattered most: the model's percentages have to be honest. When it says 8%, about 8% of those shots should go in. I locked away the most recent season, 2025-26, wrote down the pass line *before* looking at it, and tested once. On that season the model was off by only about 0.6 goals per 100 shots overall. <!-- src: reports/report.md -->

## The goalies: about average, maybe a bit better

Here's every NHL goalie with at least 500 shots in a season, 2023-24 to 2025-26. Each dot is the best guess; each line is the range the truth probably sits in. Leafs goalies are in blue. <!-- src: reports/report.md -->

![Goalie ranking, Leafs in blue](../reports/goalie_ranking.png)

Look at how wide those lines are. Almost every goalie's range crosses the red "league average" line. Only **3 of 193** goalie-seasons were clearly better than average, and **none** were clearly worse. One season of shots just isn't enough to prove much about one goalie. <!-- src: reports/report.md -->

For the Leafs:

- **Anthony Stolarz, 2024-25:** 8th of 62. The best Leafs season, but his range still includes average. <!-- src: reports/report.md -->
- **Ilya Samsonov, 2023-24:** 64th of 66. The worst, and his range *also* includes average. <!-- src: reports/report.md -->
- **Joseph Woll:** middle of the pack in 2023-24 and 2024-25, lower half in 2025-26 (44th of 65). <!-- src: reports/report.md -->

Add all Toronto goalies together over three seasons and they saved about **18 goals more** than an average goalie would have on the same shots. The honest range is −30 to +66. So: about average, maybe a little better. **Not bad.** <!-- src: reports/report.md -->

## I tried to break that answer three ways

A single model can fool itself, so I attacked the result.

1. **A different shot model.** MoneyPuck, a well-known public model, scores shots more sharply than mine. I matched more than 99% of shots between the two and re-ranked every goalie in 2023-24 and 2024-25 with MoneyPuck's numbers. The rankings came out almost the same, and **not one Leafs verdict changed.** <!-- src: reports/report.md -->
2. **Pooling seasons.** Maybe one season is too noisy, but three together would tell the truth? I built a model that gives each goalie a career level plus a yearly wobble. Result: a goalie's year-to-year swing is *as big as* the real gap between goalies. Last season's numbers barely predict next season's. The Leafs verdicts still didn't change.
3. **Shooter skill.** Maybe the Leafs face better shooters? Adding shooter skill to the model helped a little for the best shooters, but not enough to pass the bar I set in advance.

Same answer every time.

## So why do the Leafs give up so many goals?

If it isn't the goalies, what is it? Goals against come from two places: **the shots a team allows** and **the goalie stopping them**. I split every team's goals against, compared with an average team, into three pieces:

- **Volume:** more shots than average
- **Quality:** more dangerous shots than average
- **Goalie:** more goals than an average goalie would allow on those shots

Over three seasons, the Leafs allowed about **21 more goals than an average team**: <!-- src: reports/report.md, reports/team_split_leafs.csv -->

| piece | goals |
|---|---|
| Shot volume | **+43** |
| Shot quality | −11 |
| Goalies | −12 |

![Defense vs goalie, every team-season, Leafs in blue](../reports/team_split.png)

That's the story. The shots the Leafs allow are actually *easier* than average, and the goalies are slightly *better* than average. But there are far too many shots. In 2025-26 Toronto allowed **2,638 shots on goal, the most in the league** (the average was 2,266). Volume alone cost them about 39 goals that season. <!-- src: reports/report.md, reports/team_split_leafs.csv -->

**The Leafs don't have a goalie problem. They have a shots-against problem.**

Here's what that looks like. Every shot on goal the Leafs allowed in 2025-26, next to an average team, on the same clock: <!-- src: reports/report.md -->

![The shot flood: Leafs vs an average team, 2025-26](../reports/shot_flood.gif)

*Full 35-second video: [reports/shot_flood.mp4](../reports/shot_flood.mp4). Shot paths are straight lines for illustration; timing is compressed.* <!-- src: docs/DECISIONS.md -->

## What could be wrong

- **Luck is huge.** One season is about 2,400 shots. Luck alone can move a team by roughly ±27 goals, so a real 10-goal gap could hide inside the noise. "No evidence of bad" isn't proof of "average". <!-- src: reports/report.md -->
- **The model isn't perfect.** It over-rates tip-ins by about 4 points, and that slice failed my own pass line. Tip-ins have been scoring less every season. <!-- src: reports/report.md -->
- **No tracking data.** Public data has no screens, no passes before the shot, no goalie positioning. A shot through traffic looks the same as a clean one.
- **Volume isn't only defense.** Teams that lead late often sit back and allow more shots.

---

### How it works (for the technical reader)

- **Data:** NHL play-by-play API, 6,560 regular-season games, 2021-22 to 2025-26. Shots on goal only; no empty-net, shootout or penalty shots. <!-- src: reports/report.md -->
- **Model:** LightGBM with isotonic calibration, fitted per rebound group, trained on earlier seasons only. Time-based splits, never shuffled. 2025-26 was held out and tested once against a pass line written down beforehand: ECE 0.0059 (passed ≤ 0.010); the per-slice check failed on tip-ins. <!-- src: reports/report.md -->
- **Goalies:** goals saved above expected from honest, out-of-sample predictions, with empirical Bayes shrinkage and 95% ranges. <!-- src: reports/report.md -->
- **Checks:** MoneyPuck benchmark, hierarchical model (PyMC), shooter-skill experiment, and a volume/quality/goalie split.
- **Everything is reproducible** from one command per stage. Full report with all numbers and limits: [reports/report.md](../reports/report.md).

*Benchmark data: MoneyPuck.com.*

## Update: the live season

Since December 2026 the project also tracks this season live, every night, with the same honesty rules: the model and its pass line are frozen before the games are played. The Leafs page of the [live dashboard](https://kindagoatedchud0620.github.io/hockey-goalie-xg/leafs.html) shows each Toronto goalie's goals saved above expected so far. A third of a season in, both starters sit close to average, and their ranges are far too wide to call either good or bad. That is the same lesson as above, arriving again in real time. <!-- src: docs/DECISIONS.md -->

*Next in the series: how to build an expected-goals model that tells the truth about its own accuracy.*
