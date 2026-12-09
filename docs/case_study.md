# Case study: is Leafs goaltending bad, or just unlucky?

**Problem.** Every bad Leafs game brings the same blame: the goalie. I wanted to know if that is fair. I built an expected-goals model and a goalie score from public NHL play-by-play, and I wrote the rules down before testing.
<!-- src: reports/report.md -->

**Approach.** The model gives each shot on goal a chance of going in, using only what is known before the shot: distance, angle, shot type, rebound, score and skaters on the ice. It has no goalie or player ids, because a goalie id would soak up the skill being measured. Add the chances up for a goalie and you get what an average goalie would have allowed. The gap to the goals actually allowed is "goals saved above expected." The data is 389,191 shots from 6,560 regular-season games, 2021-22 to 2025-26.
<!-- src: reports/report.md -->

**What makes it honest.**
- Time-based splits only. The newest season was locked away and tested once.
- The pass line was written before the test: calibration error at most 0.010, and every big slice within 2 points. <!-- src: reports/report.md -->
- The test failed on one slice, tip-ins, which were over-predicted by 4.0 points. The line was not moved after the fact.
<!-- src: reports/report.md -->
- Every number in these pages is checked by an audit test that traces it to a file in the repo.
- The live season is graded only at the end of 2027-28. Until then it is progress only.
<!-- src: docs/DECISIONS.md -->

**Results so far.**
- Calibration: the model's overall error on the held-out season was 0.0059, which passed. The tip-in slice failed.
<!-- src: reports/report.md -->
- Goalies: 193 goalie-seasons were ranked. Only 3 were clearly above average, and none were clearly below.
<!-- src: reports/report.md -->
- Leafs: over 2023-24 to 2025-26 they saved about 18 goals more than an average goalie on the same shots, with a 95% range of -30 to +66. Verdict: about average, maybe a little better.
<!-- src: reports/report.md -->
- Why the Leafs give up goals: about 21 more than an average team, mostly from shot volume (+43). In 2025-26 they allowed 2,638 shots on goal, the most in the league, against an average of 2,266. Their shots were slightly easier than average (-11), and their goalies were slightly better (-12).
<!-- src: reports/report.md, reports/team_split_leafs.csv -->
- Eight features were tested once against the model. None was kept.
<!-- src: reports/feature_test.md -->
- The game-win model failed its own pass line (section 12), so it is research only.
<!-- src: reports/report.md -->
- Live: model vs the betting market, fake money only, graded after 2027-28.
<!-- src: docs/DECISIONS.md -->

**Limits.** Public play-by-play has no tracking data: no screens, no passes before the shot, no goalie position. One season is about 2,400 shots, so luck alone can move a team by about 27 goals. "No evidence of bad" is not "proof of average."
<!-- src: reports/report.md -->

**Skills shown.** A reproducible data pipeline from a public API, with retries and a whole-season backfill. Calibration testing and time-based validation. Pre-registered rules, frozen models and a ledger of every try. Packaging, a number audit, and honest write-ups that name their limits.

Code: [github.com/kindagoatedchud0620/hockey-goalie-xg](https://github.com/kindagoatedchud0620/hockey-goalie-xg). Full report: [reports/report.md](https://github.com/kindagoatedchud0620/hockey-goalie-xg/blob/main/reports/report.md).
