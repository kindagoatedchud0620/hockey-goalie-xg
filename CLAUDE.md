# CLAUDE.md: Hockey Goalie xG Project

## What this project is
A shot-probability (xG) model for NHL shots on goal, plus a league-wide goalie evaluator (goals saved above expected). Built to answer: **is Leafs goaltending bad, or just unlucky?** It is also a resume and portfolio project.

Read these first, every session:
- `docs/hockey-goalie-xg-spec.md`: the agreed design
- `docs/hockey-goalie-xg-plan.md`: the phase plan (follow phases in order, tick the boxes)

## Priorities (in order)
1. Accuracy, defined as **calibration** (when model says 8%, about 8% of those shots go in)
2. Portfolio and resume quality (clean code, reproducible, honest plots)
3. Answer the personal Leafs goaltending question

## How to talk to me
- Explain everything in simple, plain caveman-style language. Short sentences. No jargon without explaining it.
- Ask me **one question at a time**. Prefer multiple choice. Never a list of questions.
- For a new idea or feature, do not jump to code. Ask questions, offer 2 to 3 approaches with trade-offs and a recommendation, present the design in short sections, and wait for my OK. Skip this for small fixes inside the agreed plan.
- Tell me what you are about to do before you do it. Keep summaries short.

## Hard rules (never break)
- **Goalie id is never a model feature.** It is kept in the table only for the goalie evaluator.
- **Time-based splits only.** No random shuffling across seasons.
- **Held-out data is touched once, at the end.** 2025-26 was the held-out season for the shot model (D29) and the V4 game model (D57); both tests are done, so it is now development data. For V5, the held-out data is every live regular-season game from the day after the V5 freeze to the end of 2027-28 (D58).
- **The calibration pass line is written down before the held-out test.** Never move it afterward.
- **Features use only events before the shot.** Score and rebound are measured before the shot, never after.
- **MoneyPuck is a benchmark only.** Never use it as training input (its xG would leak).
- **Spend no money.** Free tools only. No paid hosting, APIs or subscriptions.
- New ideas go on the Version 3 list. Do not build them into the MVP.

## Scope
- Data: raw NHL API play-by-play (`https://api-web.nhle.com/v1/gamecenter/{gameId}/play-by-play`), regular season only, 5 seasons (2021-22 to 2025-26).
- Shots: shots on goal only. Remove empty-net, shootout and penalty shots.
- Model ladder: logistic regression (baseline), gradient boosting (LightGBM), boosting plus isotonic recalibration fitted on a separate time slice.
- Goalie evaluator: GSAx per goalie-season, empirical Bayes shrinkage, league-wide ranking, Leafs section.
- MVP means: shots table, three models, calibration test, goalie ranking, Leafs result, README and report.
- Version 2: shooter-skill experiment, MoneyPuck comparison.
- Version 3: goalie vs defense split, hierarchical model, Blender sim, article.
- Version 4: game win-probability model, first step toward an NHL moneyline predictor (D49 to D51). Betting odds are never model input. The game model's 2025-26 final test is touched once, after the user's approval.
- Version 5: fix the game model's overconfidence, then a live forward test (nightly GitHub Actions job, predictions committed before games) graded on all games from the V5 freeze to the end of 2027-28 (D58).

## Tech stack
Python, `requests`, `pandas`, `numpy`, `pyarrow`, `scikit-learn`, `lightgbm`, `matplotlib`, `scipy`. `PyMC` only in Version 3. Git and a public GitHub repo are the deliverable.

## Project layout
```
src/        pipeline scripts (download, parse, check, train, calibrate, evaluate, goalie_eval)
data/       raw and processed data (NOT in git)
reports/    plots and report.md
tests/      small tests
docs/       spec and plan
```

## How to work
- Follow the plan phases in order. Check the plan file for what is ticked and what is left.
- Build in small steps: write a bit, test it, then move on. Commit after each working step.
- Make every stage reproducible: fixed random seeds, pinned package versions, one command per stage.
- Always run the sanity check after rebuilding the shots table: about 9% goal rate per season, closer shots score more, rebounds score more, few missing values.
- Check each unfamiliar NHL API field name against a real response before relying on it. The API is unofficial and can change.
- Keep a short list of tests: no goalie id in features, splits are by time, no future info in features, calibration function works on fake perfect data.
- Report limits honestly in the report (no player tracking data, noisy goalie samples, public-data ceiling).

## Do not
- Do not train on or peek at the held-out season before the final test.
- Do not add features or experiments outside the plan without asking me first.
- Do not commit `data/` or `.venv/`. The small `live/` folder (frozen models, ratings state, game-level history, append-only predictions) is the only data-like folder in git (D58).
