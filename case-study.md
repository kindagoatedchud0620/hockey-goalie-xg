# Case study: a calibrated expected-goals model and a fair goalie evaluator

## Problem

Toronto Maple Leafs fans blame the goalies. I wanted to test that claim properly. Two things make it hard:

- **Shot quality differs.** Save percentage punishes goalies who face harder shots.
- **Goalie samples are noisy.** The Leafs' goalie-seasons ranged from about 550 to 1,200 shots, and luck alone moves the result by many goals.

So I needed a shot model whose probabilities are honest (calibrated), plus a goalie evaluator that says how sure it is.

## Approach

- **Data pipeline:** downloaded 6,560 games from the public NHL play-by-play API (resumable, atomic writes) and parsed them into a 389,191-row shots table. I checked every API field name against a real response before relying on it, and found and fixed several traps: goals are a separate event type, penalty shots needed their own filter, and missing shot types were only ever goals, which would have leaked the answer.
- **Model ladder:** logistic regression baseline, then LightGBM, then LightGBM with isotonic calibration fitted on a separate season. Splits are by whole season, never shuffled.
- **Honest testing:** the latest season (2025-26) was locked away. I wrote the calibration pass line down *before* touching it (ECE ≤ 0.010, and every slice with 2,000+ shots within 2 points), then ran the test exactly once.
- **Goalie evaluator:** goals saved above expected from out-of-sample predictions only, empirical Bayes shrinkage, 95% ranges, and a minimum-shots cutoff for ranking.
- **Stress tests:** a benchmark against MoneyPuck's public model, a hierarchical Bayesian model (PyMC) pooling each goalie's seasons, a shooter-skill experiment, and a team split into shot volume, shot quality and goaltending.
- **Process:** a decision log of every design choice (over 40 entries), a test suite of 93 tests including guardrails (goalie id is never a feature, splits run forward in time, the held-out season is never read early), and a fresh-clone test that rebuilt every output identically.

## Results

- **Held-out 2025-26:** ECE 0.0059 (pass), AUC 0.759. The slice check failed on tip-ins (+4.0 points). **Reported as a fail, not hidden.**
- **Goalies:** only 3 of 193 goalie-seasons were clearly above average, and none clearly below.
- **Leafs:** about 18 goals better than average over three seasons, with a range of −30 to +66. No evidence of bad goaltending. Unchanged under MoneyPuck's numbers and under the hierarchical model.
- **The real cause:** the Leafs allowed about 21 more goals than an average team, and shot *volume* explains it (+43 goals). In 2025-26 they allowed the most shots on goal in the league.

## What I'd do differently

- **Watch for drift earlier.** Tip-ins score less every year, and rebounds fell too. The model learned from older seasons and over-rated them. I fixed rebounds with one pre-declared calibration change. Tip-ins still fail.
- **A simpler model won on the final test.** Plain LightGBM had a lower ECE on 2025-26 than my calibrated model (0.0043 vs 0.0059). I had chosen the calibrated one beforehand, so I kept it and reported it.
- **A ranking bug, found after the results.** Ranks were measured against the model's average, not an average goalie's, which pushed busy goalies down. I fixed it and disclosed it. It moved Leafs ranks both up and down.
- **Two experiments didn't pass.** Shooter skill helped calibration but missed the log-loss bar I set in advance. The hierarchical model tied the simple method on prediction. I reported both as misses.
- **Log approvals before acting.** Twice, an approval given in one place wasn't written down before the step ran. Both are now on record. Lesson learned.

## Skills shown

Python · pandas · scikit-learn · LightGBM · PyMC · probability calibration · time-based validation · empirical Bayes · hierarchical models · data pipelines from an unofficial API · reproducible research · honest reporting of failures

Full report: [reports/report.md](reports/report.md) · Fan write-up: [article.md](article.md)
