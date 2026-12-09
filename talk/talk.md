---
marp: true
theme: default
paginate: true
title: Is Leafs goaltending bad, or just unlucky?
---

<!-- Build the PDF: npx --yes @marp-team/marp-cli@4.5.1 --pdf talk/talk.md -o talk/talk.pdf   (Chrome must be installed) -->

# Is Leafs goaltending bad, or just unlucky?

An honest expected-goals model, five NHL seasons of shots

{{AUTHOR}}

<!-- src: docs/case_study.md -->

---

# Every bad game, the same blame

- The goalie gets the blame after a loss.
- It feels true. But "it feels true" is not evidence.
- So I built a model and tested it.

---

# The data

- Public NHL play-by-play, regular season only.
- 389,191 shots on goal from 6,560 games. <!-- src: reports/report.md -->
- Seasons 2021-22 to 2025-26. <!-- src: reports/report.md -->

<!-- src: reports/report.md -->

---

# Only what the shooter knew

- Distance, angle, shot type, rebound, score, skaters on the ice.
- No goalie id and no player id. A goalie id would soak up the very skill I want to measure.

---

# How a goalie gets scored

- Each shot gets a chance of going in: its **expected goals**.
- Add the chances for a goalie: what an average goalie would have allowed.
- Goals actually allowed, minus that: **goals saved above expected**.

---

# The rule that matters most

- When the model says 8%, about 8% of those shots should go in. <!-- src: reports/report.md -->
- So the model must be honest, or nothing else counts.

<!-- src: reports/report.md -->

---

# The pass line, and the test

- Written before the test: calibration error at most 0.010, every big slice within 2 points. <!-- src: reports/report.md -->
- The held-out season, tested once: overall error 0.0059. Passed. <!-- src: reports/report.md -->
- Tip-ins: over-predicted by 4.0 points. Failed. The line was not moved after the fact. <!-- src: reports/report.md -->

<!-- src: reports/report.md -->

---

# Goalies: mostly average

- 193 goalie-seasons ranked. <!-- src: reports/report.md -->
- Only 3 clearly above average. <!-- src: reports/report.md -->
- None clearly below.

<!-- src: reports/report.md -->

---

# The Leafs: about average, maybe a bit better

- Three seasons, 2023-24 to 2025-26: about 18 goals more than an average goalie. <!-- src: reports/report.md -->
- 95% range: -30 to +66. <!-- src: reports/report.md -->
- Verdict: not bad, not proven good.

<!-- src: reports/report.md -->

---

# So why so many goals against?

- About 21 more goals than an average team. <!-- src: reports/report.md, reports/team_split_leafs.csv -->
- Shot volume: +43. <!-- src: reports/report.md, reports/team_split_leafs.csv -->
- Shot quality: -11. Goalies: -12. <!-- src: reports/report.md, reports/team_split_leafs.csv -->
- In 2025-26 Toronto allowed 2,638 shots on goal, the most in the league (average 2,266). <!-- src: reports/report.md, reports/team_split_leafs.csv -->
- The problem is how many shots get to the goalie.

<!-- src: reports/report.md, reports/team_split_leafs.csv -->

---

# I tried to break the answer

- A different public model (MoneyPuck): matched more than 99% of shots. No Leafs verdict changed. <!-- src: reports/report.md -->
- Pooling seasons: the answer did not change.
- Shooter skill: helped a little, not enough to pass my bar.

<!-- src: reports/report.md -->

---

# What could be wrong

- Luck: about 2,400 shots a season, so luck alone moves a team by roughly 27 goals. <!-- src: reports/report.md -->
- Tip-ins: the model over-rates them.
- No tracking data: no screens, no passes before the shot.

<!-- src: reports/report.md -->

---

# What did not work

- The game-win model failed its pass line. It is research only.
- Eight features tested once. None was kept.

<!-- src: reports/report.md, reports/feature_test.md -->

---

# Live: progress only

- A nightly job writes each prediction before its game starts.
- Graded only at the end of 2027-28. <!-- src: docs/DECISIONS.md -->
- Until then: progress only, no verdict.

<!-- src: docs/DECISIONS.md -->

---

# Questions, and where to look

- Code and data pipeline: github.com/kindagoatedchud0620/hockey-goalie-xg <!-- src: docs/case_study.md -->
- Full report: reports/report.md
- Case study: docs/case_study.md

<!-- src: docs/case_study.md -->
