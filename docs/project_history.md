# Project history: everything we did

Hockey Goalie xG to NHL game predictor. Built 2026-12-07 to 2026-12-09 by one person and four AI windows: a Manager, Engineer A (data), Engineer B (models) and an Intern.
Every choice has a number (D1 to D101). Full detail is in `docs/DECISIONS.md`. Results are in `reports/report.md`.

## The question
Is Leafs goaltending bad, or just unlucky?
**Answer: there is no evidence it was bad.** From 2023-24 to 2025-26, Leafs goalies saved about 18 more goals than an average goalie would have on the same shots, with a 95% range of -30 to +66. That is about average, maybe a little better. The real problem was shot volume: the Leafs let in too many shots.

## MVP: shot model and goalie ranking (D1 to D36)
- Downloaded the play-by-play for 5 regular seasons (2021-22 to 2025-26) from the free NHL API.
- Built the shots table: shots on goal only, with empty-net, shootout and penalty shots removed (D3 to D5). A rebound means a shot by the same team in the 3 seconds before (D9). A missing shot type was leaking the answer, so it was fixed (D14).
- Split the data by time only, and kept 2025-26 as the held-out season (D11).
- Wrote the calibration pass line down before the test (D17, D18). D17 requires ECE ≤ 0.010; D18 adds a check on every big slice.
- Built three models: logistic regression, LightGBM, and LightGBM with grouped isotonic recalibration (D22, D24).
- Ran the final test once. **The result was FAIL** (D29): ECE was 0.0059, which passes, but the tip-in slice was off by about 4 points, which fails. The line was not moved.
- Goalie evaluator: GSAx (goals saved above expected) with empirical Bayes shrinkage. Only goalies with 500+ shots get a rank, and predictions are honest step-forward ones (D23, D26, D33).
- Wrote the report, passed a fresh-clone test (D35), and pushed the MVP (D36).

## Version 2: more tests (D37 to D40)
- **Shooter-skill feature:** it did not pass its rule because log loss gain was too small (D38). The MVP model stays.
- **MoneyPuck comparison:** MoneyPuck is the better shot model. Still, no Leafs verdict changes (D40).

## Version 3: deeper goalie work (D41 to D48)
- **Hierarchical (pooled-season) goalie model:** it did not win its test, so the existing table stays official (D42).
- **Goalie vs defense split:** the Leafs' extra goals came from shot volume, not goaltending (D44).
- **Article:** two pieces, with every number checked (D45, D46).
- **Blender animation:** "the shot flood" (D47, D48).

## Version 4: game win-probability model (D49 to D57)
- New direction: use the project as the base of an NHL moneyline predictor. Betting odds are never model input (D49).
- Wrote the pass line before touching any 2025-26 games (D51).
- The xG-logistic model won validation (D54).
- Ran the final test once, with the user's approval (D55, D56). **The result was FAIL** (D57): the model was overconfident.

## Version 5: calibrated model and live test (D58 to D64)
- Fixed the overconfidence with a walk-forward over two seasons, then froze the recipe (D58 to D61).
- **Went live on 2026-12-08** (D64). A nightly GitHub Actions job saves predictions before games start. The model is graded on every game through the end of 2027-28.

## Version 6: checks around the live test (D65 to D77)
- **Simulation study:** how many games the test needs to tell a good model from a bad one (D65 to D67).
- **Market benchmark and paper trading** with fake money only (D68 to D72). It uses free odds from The Odds API. Raw odds and book names are never published.
- **Three shadow models,** frozen, each with a fixed rule for promotion (D73, D74).
- **Live public dashboard** on GitHub Pages (D75 to D77).

## "Take it further": Waves 1 to 4 (D78 to D99)
- **Wave 1:** pre-registered extras such as the Poisson engine, season simulator and OpenTimestamps proofs (D79 to D81).
- **Wave 2:** Plotly dashboard panels, a live goalie file, a drift panel and a public JSON API with no prices (D82 to D87). The nightly job moved to 5:00 am ET (D88). Times shown to people are in ET (D89).
- **Wave 3:** a test of 8 new features. **None were kept**, and no new model candidate was made (D90 to D96). NHL shift data was not downloaded (D92).
- **Wave 4:** sharing (D97 to D99). This produced a case study, 4 blog posts, a paper (PDF), a talk (PDF), a notebook and the `hockey-goalie-xg` package. The byline is Kyle Lai.
- At the end: 470 tests pass and 11 are skipped.

## Wrap-up (D100, D101)
- A second list of 100 ideas was planned as Waves 5 to 10 (D100), then **cancelled before any work started** (D101).
- **The nightly live test keeps running, untouched, to the end of 2027-28.**

## Honest scorecard
| Test | Result |
|---|---|
| Shot model calibration pass line (D29) | FAIL (one slice: tip-ins) |
| Shooter-skill feature (D38) | Not kept |
| Hierarchical goalie model (D42) | Not kept |
| Game model pass line (D57) | FAIL |
| Wave 3 new features (D94) | None kept |
| V5 live test | Running. Verdict after 2027-28 |
| Leafs question | Answered: goalies about average, shot volume is the problem |

## What is left
- **Uploads, for the user to do (D97):** blog posts, Kaggle notebook, PyPI package, and arXiv paper (arXiv needs an endorser).
- **April 2027:** progress note.
- **September 2027:** the one planned refit (D61).
- **After 2027-28:** final V5 verdict, plus the market (CLV) and paper-trading results.
