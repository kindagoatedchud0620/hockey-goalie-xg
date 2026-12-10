# TASKS.md: the board (Manager owns this file)

Tick when done and reviewed. Statuses live in docs/status/.

## MANAGER

- [x] M1 Check TEAM.md, TASKS.md, status files exist. Check repo is committed.
- [x] M2 Review Engineer A's data layer (shots.parquet and sanity check) against the plan and data contract.
- [x] M3 Approve Engineer B's time-split proposal. Log in DECISIONS.md.
- [x] M4 After baseline results: decide the calibration pass line with the user (one question at a time). Log in DECISIONS.md BEFORE the final test.
  - Manager note: done. D17 (ECE ≤ 0.010) + D18 (slices with 2,000+ shots within 2 points), on 2025.
- [x] M5 Approve the single final test on the held-out season.
  - Manager note: the user approved it in B's window (D30). Result in D29.
- [x] M6 Review goalie evaluator and Leafs result.
- [x] M7 Own the final report. Tick the plan boxes.

## ENGINEER A (data, then goalie evaluator)

- [x] A1 Run src/inspect_one_game.py on one game. Confirm every field name the parser needs (xCoord, yCoord, shotType, goalieInNetId, shootingPlayerId vs scoringPlayerId, situationCode, homeTeamDefendingSide, timeInPeriod, periodDescriptor). Put findings in status. Stop and tell Manager if any name differs.
  - Manager note: done before the team existed (DECISIONS D2). Findings are in docs/api-field-notes.md. Reviewed.
- [x] A2 src/download_games.py: seasons 2021-2025, regular season, 1312 games per season, resumable, polite delay, 404s logged.
  - Manager note: reviewed. Split timeouts, 404s logged by id (440 = padding 1313-1400). Hang fix noted, not built (fine).
- [x] A3 src/parse_shots.py: build shots.parquet per the data contract. Add shot_id and defending_team_id. Remove empty-net, shootout, penalty shots. Score and rebound measured before the shot. Print how many rows each filter removed.
  - Manager note: reviewed. Season fix, same-team rebound (D9) and filter counts done.
- [x] A4 src/check_shots.py: sanity checks (rows per season, goal rate about 0.09, missing values, goal rate by distance falls with distance, rebounds score more).
  - Manager note: reviewed. 2025 goal rate hidden, rows per season printed, pooled checks use 2021-2024. Follow-up D14 (missing-value check) open.
- [x] A5 tests/test_data_*.py: small tests (flip logic, score before shot, filters).
  - Manager note: reviewed. 11 tests in tests/test_data_parse.py pass.
- [x] A6 HANDOFF: tell Manager shots.parquet is ready.
- [x] A7 (after predictions.parquet exists) src/goalie_eval.py: expected goals against per goalie-season, GSAx, empirical Bayes shrinkage with intervals, minimum-shots cutoff (propose it after looking at shot counts), league-wide rank, Leafs table. Write goalie_season.parquet.
  - Manager note: input is predictions_oos.parquet only. Seasons 2023, 2024, 2025 (D23). Code accepted, cutoff 500 (D26). Open until 2025 rows exist.
- [x] A8 tests/test_goalie_*.py
- [x] A9 Small follow-ups from M6 (D31): 3-season combined Toronto row printed by goalie_eval.py (sum of vs_league, noise combined as square root of summed squares, labelled), and fix the "barely" wording in status.
- [x] A10 reports/goalie_ranking.png (D32): one panel per season, ranked goalies, shrunk GSAx with 95% ranges, league-mean line, Leafs highlighted.
- [x] A11 (D33) league_rank on goals above the average goalie; Leafs CSV adds above_avg, above_low, above_high; test; rerun goalie_eval.py.

## ENGINEER B (models and calibration)

- [x] B1 Read the plan and spec. Write a split proposal (which seasons train, which fit calibration, which validate, held-out = 2025) in status. Wait for Manager approval (M3).
- [x] B2 tests/fixtures/: a small fake shots table with the same columns as shots.parquet, so work can start before real data exists.
- [x] B3 src/features.py and src/split.py (time-based, no goalie_id in features, never uses held-out season).
- [x] B4 src/evaluate.py: log loss, Brier, AUC, expected calibration error, reliability plot function, slice checks (shot type, distance band, rebound, strength).
- [x] B5 src/train_models.py: logistic regression baseline. Validation-slice results and plot to status.
- [x] B6 LightGBM model. Same checks.
- [x] B7 src/calibrate.py: isotonic (or Platt) calibration fitted on its own time slice. Same checks.
- [x] B8 tests/test_model_*.py (no goalie_id in features, split is by time, calibration works on fake perfect data).
- [x] B9 Write predictions.parquet (held-out season excluded).
- [x] B9b (after D22 is settled) Write predictions_oos.parquet for 2023 and 2024 (D23, contract 4). Report 2023 metrics for the record.
- [x] B10a Write src/final_test.py per D27: rehearsal on 2024 reproduces ECE 0.00523, one-run guard, D17 and D18 printed as PASS/FAIL. Do NOT run it on 2025. Hand off for review.
- [x] B10 WAIT for the Manager's approval, then run the single final test on the held-out season. Log the exact result. Do not re-run.
- [x] B11 final_test.py --reproduce (D32): rebuild 2025 predictions, assert they match reports/final_test.txt, then append to predictions_oos. Never touches the guard file. Test it on fake data.

## INTERN (runs and small stuff)

- [x] I1 Make sure .gitignore has: .venv/, data/, __pycache__/. Make docs/status/intern.md.
- [x] I2 README.md skeleton: title, one-sentence goal, folder layout, how to set up (venv, pip install -r requirements.txt), placeholders for results.
- [x] I3 tests/test_guardrails.py: tests for the hard rules (e.g. goalie_id not in feature list; no season in both train and test). Ask the Manager if a feature list file does not exist yet.
- [x] I4 When Engineer A says scripts are ready: run `python src/download_games.py` in your window. Report file count and missing games in status. Rerun if it stops (it resumes).
  - Manager note: done in the Manager window, 6,560 files, 0 missing regular-season games. Intern skips this.
- [x] I5 Run `python src/check_shots.py` and paste the output into your status file. Do not interpret it.
- [x] I6 After the Manager gives final numbers: fill the README results section exactly as given.
- [x] I7 (D35) README "How to run": copy the command block from the "How to reproduce" section of reports/report.md, word for word, under the setup steps. Add one line: the final test was run once; `--reproduce` rebuilds its predictions and checks they match.

## VERSION 2 (after MVP)

- [x] Shooter-skill experiment (past shots only, no future leak). Design: D37.
  - [x] V2-A1 Engineer A: `src/shooter_skill.py`, function `add_shooter_skill(df, league_rate)`, plus leak tests.
  - [x] V2-B1 Engineer B: `src/try_shooter_skill.py`, one run on the validation recipe, the D37 rule, and the shooter-thirds check.
  - [x] V2-I1 Intern: guardrail test that the experiment never reads 2025.
  - [x] V2-M1 Manager: review, then add a report section.
- [x] MoneyPuck comparison (benchmark only). Design: D39.
  - [x] V2-A2 Engineer A: download (2022 to 2024), field check, `src/moneypuck_match.py`, match rate.
  - [x] V2-B2 Engineer B: `src/compare_moneypuck.py`, conversion and shot-level comparison.
  - [x] V2-A3 Engineer A: goalie-level comparison.
  - [x] V2-I2 Intern: guardrails (no MoneyPuck column in features; MoneyPuck code never loads 2025).
  - [x] V2-M2 Manager: review, report section 9, push V2.

## VERSION 3

- [x] Hierarchical model. Design: D41.
  - [x] V3-I1 Intern: pin PyMC in requirements.txt, confirm it installs and imports.
  - [x] V3-A1 Engineer A: `src/goalie_hier.py`, fit, fit checks, comparison with the current table, Leafs.
  - [x] V3-B1 Engineer B: `src/hier_prediction_check.py`, the 2025 prediction test.
  - [x] V3-M1 Manager: review, report section 10, decide official table by the D41 rule.
- [x] Goalie vs defense split. Design: D43.
  - [x] V3-A2 Engineer A: `src/team_split.py`, table, chart, Leafs rows, tests.
  - [x] V3-I2 Intern: guardrail test on the real output (pieces add up for every team-season).
  - [x] V3-M2 Manager: review, report section 11.
- [x] Blender 3D sim "the shot flood". Design: D47.
  - [x] V3-A3 Engineer A: `src/export_sim_shots.py` → `data/processed/sim_shots.csv`.
  - [x] V3-B2 Engineer B: `blender/shot_flood.py`, render MP4 and GIF.
  - [x] V3-I4 Intern: check end card and counters against the report and the CSV.
  - [x] V3-M4 Manager: review frames, add GIF to article and README, push.
- [x] Article. Design agreed with the user (D45).
  - [x] V3-M3 Manager: write `article.md` (fans) and `case-study.md` (recruiters), numbers copied from the report.
  - [x] V3-I3 Intern: check every number in both files against `reports/report.md`.

## VERSION 4: GAME WIN-PROBABILITY MODEL (D49 to D51)

- [x] V4-A1 Engineer A: `src/build_games.py` → `data/processed/games.parquet` (field names checked first).
- [x] V4-I1 Intern: `src/game_eval.py`: baseline, log loss, Brier, calibration slope, bootstrap gap; tests on fake data. Guardrail tests for V4.
- [x] V4-A2 Engineer A: rung 1, Elo (`src/game_elo.py`).
- [x] V4-B1 Engineer B: past-game xG source plan (which shot model scores which season's games), then rung 2 (`src/game_xg_logit.py`).
- [x] V4-B2 Engineer B: rung 3, Bayesian Poisson (`src/game_poisson.py`).
- [x] V4-B3 Engineer B: `src/run_games.py` (rebuild the game pipeline) and the validation comparison on 2024-25.
- [x] V4-M1 Manager: review, pick the rung by the validation rule, get the user's approval for the 2025-26 final test.
- [x] V4-B4 Final test on 2025-26, once (after V4-M1 approval).
- [ ] V4-M2 Manager: report section (done, D57); live 2026-27 forward test plan (waiting for the user).

## VERSION 5: CALIBRATED GAME MODEL AND LIVE TEST (D58)

- [x] V5-A1 Engineer A: game-level xG history for 2021-22 to 2025-26 (`live/game_xg.csv`), and the frozen live shot model (train 2023+2024, cal 2025) saved in `live/`.
- [x] V5-B1 Engineer B: walk-forward harness (2024-25 and 2025-26 pooled, D59) and the plain xG logistic as the reference.
- [x] V5-B2 Engineer B: the four fixes, each run once; keep rule; combination once; post the table.
- [x] V5-M1 Manager: review, log the freeze.
- [x] V5-A2 Engineer A: live pipeline: download yesterday's games, parse, add xG, update `live/` history.
- [x] V5-B3 Engineer B: `live/predict.py`: ratings state update and next-day predictions, append-only.
- [x] V5-I1 Intern: GitHub Actions workflow (nightly), and guardrails (append-only, made before start time, no odds, nothing in `data/` tracked).
- [ ] V5-M2 Manager: go-live check, then the April 2027 progress report.

## VERSION 6 TRACK (D65): C simulation study, then A market benchmark, then B shadow models

- [x] V6-C1 Engineer B: `src/sim_study.py`, questions 1 to 3 of D65, one seed, tables and 2 to 3 plots in `reports/`.
- [x] V6-C2 Intern: `tests/test_sim_study.py`, the known-answer checks (perfect slope about 1; no-edge D51.1 pass about 2.5%; same seed gives the same numbers).
- [x] V6-C3 Manager: review, report section.
- [x] V6-A0 Manager: market benchmark designed, terms checked, user OK (D68).
- [x] V6-A1 User: free Odds API key stored as repo secret `ODDS_API_KEY`.
- [x] V6-A2 Engineer A: `src/market_fetch.py` and the reachability test run; `live/market.csv` (derived only); hourly close workflow.
- [x] V6-A3 Engineer B: `src/market_grade.py` (model vs market, CLV, paper trading by the D68 rules).
- [x] V6-A4 Intern: guardrails (no model code reads market files; no raw odds committed; odds failure never blocks predictions).
- [ ] V6-A5 Manager: review, go-live of market recording.
- [x] V6-B0 Manager: shadow models designed, promotion rule fixed, user OK (D73).
- [x] V6-B1 Engineer B: fit and freeze recal, more, elo in `live/shadow/`; `src/shadow_predict.py`; replay tests; `src/shadow_grade.py` (promotion rule).
- [x] V6-B2 Intern: nightly step (continue-on-error) and guardrails for `live/shadow_predictions.csv`.
- [x] V6-B3 Manager: review, freeze logged, push with the user's OK.

## LIVE DASHBOARD (D75)
- [x] D-B1 Engineer B: `src/dashboard.py` builds `site/index.html` and charts from `live/` with the existing graders; works with empty and tiny data.
- [x] D-I1 Intern: nightly step (build + deploy to Pages, last, `continue-on-error`), test that the page builds from empty, 1-day and fake 200-game data.
- [x] D-U1 User: Settings → Pages → Source "GitHub Actions".
- [x] D-M1 Manager: review, push with the user's OK, check the live page.

## WAVE 1 (D78, D79)
- [x] W1-A1 Engineer A: standings + remaining schedule loader; NHL draft-lottery rules checked against the official NHL source (cite it); overtime share 2021-22 to 2025-26.
- [x] W1-A2 Engineer A: `market.csv` gets `med_margin`, `home_best_price`, `away_best_price` (derived only); update `MARKET_COLS`, the guardrail header, the grader's column check.
- [x] W1-A3 Engineer A: look for a free public NHL game-forecast source with terms that allow benchmark use (84). Report; do not scrape anything yet.
- [x] W1-B1 Engineer B: `src/season_sim.py` (100,000 seasons, seed 42) and `live/season_sim.csv`.
- [x] W1-B2 Engineer B: `src/market_study.py`: line movement, steam flags, market-implied ratings, best-price paper line, the three bias tests exactly as D79 (graded only when called with `--final`).
- [x] W1-B3 Engineer B: `src/risk_lab.py`: Kelly fractions, 10,000 paths, risk of ruin, sizing grid, day-level Kelly, Sharpe range, deflated Sharpe; Brier decomposition added to `game_eval`.
- [x] W1-I1 Intern: `docs/TRIES.md` (every model and test from the docs and reports, fails included, with the D number).
- [x] W1-I2 Intern: nightly steps (season sim, OpenTimestamps stamp), both continue-on-error; tests and guardrails for the new files.
- [x] W1-I3 Intern: dashboard sections: season odds, market study, risk lab, Rules page, "beat Elo" bar.
- [ ] W1-M1 Manager: review each, push with the user's OK.

## WAVE 2 (D82)
- [x] W2-A1 Engineer A: NHL API retries with waits (one shared helper) and results backfill for missed days.
- [x] W2-A2 Engineer A: check whether the live shot data keeps the goalie in net; report. `data/` checksum list (`data/MANIFEST.sha256` -> kept in git as `docs/data_manifest.txt`).
- [x] W2-A3 Engineer A: drift inputs per game day from `live/` (shots per game, goal rate, rating spread) and their 2021-22 to 2025-26 ranges.
- [x] W2-B1 Engineer B: `why_pick()` (exact logit split), monthly calibration table, drift flags; `reports/runs.csv` writer used by the training scripts.
- [x] W2-I1 Intern: CSS (phone, dark mode), Atom feed, JSON API (no prices), nightly `ots upgrade`, Dockerfile, test check on code pushes.
- [x] W2-I2 Intern: Plotly charts; team, game and Leafs pages; calibration banner; drift panel; guardrails and tests.
- [x] W2-I3 Intern: wire the drift panel to `drift_flags.drift_flags()`.
- [x] W2-A4 Engineer A: `live/goalie_games.csv` (D84).
- [x] W2-I4 Intern: guardrail for the goalie file; goalie form on the Leafs page.
- [x] W2-M1 Manager: review each, push with the user's OK.

## SMALL
- [x] T-I1 Intern: show all page and feed times in ET (D89).

## WAVE 3 (D90)
- [x] W3-A1 Engineer A: arena table (32 arenas: lat, lon, time zone, elevation; source cited); referee check (crew published before puck drop? where?); shift-data check (NHL shift charts: free, terms, fields, seasons).
- [x] W3-A2 Engineer A: morning totals odds into `live/market_totals.csv` (D90 columns, derived only), guardrail header; one extra market in the morning call only.
- [x] W3-A3 Engineer A: `live/game_goals.csv` from `live_update` (goal times and scores) with backfill; play-by-play tables for the in-game work (score state by time, empty-net periods) from `data/`.
- [x] W3-B1 Engineer B: post the exact feature spec (D90 procedure). WAIT for the Manager's freeze before running anything.
- [x] W3-B2 Engineer B: run the feature test once; build v7cand if any feature is kept.
- [x] W3-B3 Engineer B: Poisson engine (ML, puck line, totals), OT/shootout model, props models (calibration only).
- [x] W3-B4 Engineer B: in-game win curves, post-game chart data, goalie-pull optimizer.
- [x] W3-B5 Engineer B: player value: CANCELLED (D92, no shift data).
- [x] W3-I1 Intern: guardrails for the new live files; v7cand shadow step (continue-on-error) once it exists.
- [x] W3-I2 Intern: pages: totals and Poisson engine, in-game charts on game pages, pull optimizer, feature-test results (player value out, D92).
- [x] W3-B6 Engineer B: freeze the Poisson engine (fit 2025-26) and `src/engine_predict.py` -> `live/engine_predictions.csv` (D95).
- [x] W3-I3 Intern: nightly step before the odds step (continue-on-error), guardrails (append-only, made before start, never reads market files), page comparison at the morning line.
- [x] W3-M1 Manager: freeze the feature spec; review each; push with the user's OK.

## WAVE 4 (D97)
- [x] W4-M1 Manager: post 1 (Leafs) from `article.md`; editorial review of everything.
- [x] W4-I1 Intern: `docs/case_study.md` (one page) and a site page; number audit (`tests/test_number_audit.py`): every number in `docs/case_study.md`, `posts/*.md`, `talk/*.md`, `paper/*.md` has a source marker.
- [x] W4-B1 Engineer B: posts 2, 3, 4; paper (`paper/paper.md` -> PDF).
- [x] W4-A1 Engineer A: notebook (`notebooks/xg_walkthrough.ipynb`, downloads its own sample, runs top to bottom); package (`pyproject.toml`, `pip install .` works, tests).
- [x] W4-I2 Intern: talk slides (`talk/talk.md` -> PDF).
- [ ] W4-U1 User: give the byline name; do every upload.

## WAVES 5-10 (D100), tickets written at each wave's design
- [ ] Wave 5 test bench: 39-46, 48, 50-56, 97, 98
- [ ] Wave 6 challengers: 1-28
- [ ] Wave 7 uncertainty: 29-38, 47
- [ ] Wave 8 model dashboard: 57-72
- [ ] Wave 9 hockey dashboard: 73-87
- [ ] Wave 10 polish and running: 88-96, 99, 100 (49 if settled)
