# DECISIONS.md (Manager owns this file)

One entry per decision: date, decision, reason. Newest at the bottom. Never edit an old entry; add a new one that replaces it.

---

**D1 — 2026-12-07 — Team files live in docs/.**
Decision: `Team.md` and `Tasks.md` moved from the project root to `docs/TEAM.md` and `docs/TASKS.md`, and their escaped markdown (`\#`, `&#91; \]`) was cleaned so checkboxes work.
Reason: every window prompt reads `docs/TEAM.md` and `docs/TASKS.md`.

**D2 — 2026-12-07 — Data work done before the team existed.**
Decision: A1 to A5 were largely built in the Manager (Opus) window on 2026-12-07, before the four-window team was set up: inspector, downloader, parser, sanity check, 8 parse tests. All 6,560 games (1,312 per season, 5 seasons) are already in `data/raw/`. Engineer A now owns these files and must review them with fresh eyes, then fix the gaps listed in `docs/status/manager.md`.
Reason: the Manager wrote this code, so the Manager reviewing it alone is not a real review.

**D3 — 2026-12-07 — "Shots on goal" = `shot-on-goal` + `goal` events.**
Reason: in the NHL feed a goal is its own event type, not also a `shot-on-goal`. Missed and blocked shots are excluded. See `docs/api-field-notes.md`.

**D4 — 2026-12-07 — Empty net = no `goalieInNetId` on the event.**
Reason: matches `situationCode` goalie digit 0 in the checked games. Those shots are removed.

**D5 — 2026-12-07 — Penalty shot = fewer than 3 skaters on either side.**
Decision: the feed has no penalty-shot flag. Drop any shot where either side has fewer than 3 skaters in `situationCode`.
Reason: 1-vs-0 shots: 172 over 5 seasons, 30% scored, matching normal penalty-shot success. Real play always has 3+ skaters a side. Also drops 1 odd 0-vs-1 row. 173 rows removed in total.

**D6 — 2026-12-07 — Rebound = a shot on goal (any team) within 3 seconds before this shot, in game time.**
Reason: simple, common public-xG definition. Uses only earlier events. Tested.

**D7 — 2026-12-07 — Held-out season exposure, recorded honestly.**
Decision: the plan's sanity check prints the goal rate per season, so the Manager has seen the 2025 goal rate. It is deliberately not written here, so Engineer B stays blind to it. Nothing else about 2025 has been looked at, and no model has touched it. From now on, the only allowed use of 2025 before the final test is the per-season rows and goal-rate line in `check_shots.py`.
Reason: the plan asks for a per-season goal rate check. Seeing a base rate is not tuning. Writing it down keeps the test honest.
Note for Engineer B: the goal rate rises every season (9.30%, 9.58%, 9.66%, 10.01%, then 2025). The calibration slice should be the most recent season before 2025.

**D8 — 2026-12-07 — The split question asked earlier in the Manager window is withdrawn.**
Decision: Engineer B writes the split proposal (B1). The Manager approves it (M3).
Reason: follows the team process.

**D9 — 2026-12-07 — Rebound = same team only. Replaces D6.**
Decision: a rebound is a shot on goal by the SAME team within 3 seconds before this shot. No whistle check. Window stays 3 s for the MVP.
Reason (Engineer A's evidence): 487 old "rebounds" were the other team's shot, with a 0.8% goal rate, so they are not rebounds. New rebound goal rate 17.61% vs 9.21% for non-rebounds. Still uses only earlier events.

**D10 — 2026-12-07 — `season` = starting year (2021 ... 2025). Contract 1 confirmed.**
Reason: the table used the API's `20252026` format, so `season == 2025` would have matched nothing. Engineer A fixed it, with a test. Held-out = `season == 2025`.

**D11 — 2026-12-07 — Time split (M3). Approves B1, with one change for the final test.**
- Develop and validate (all choices made here):
  - TRAIN 2021 + 2022: fit logistic and LightGBM.
  - CALIBRATE 2023: fit isotonic on LightGBM scores only.
  - VALIDATE 2024: all reported metrics, plots, slice checks, and the pass-line choice.
- Final test (one run, after the pass line is logged and the user approves):
  - The SAME recipe moved forward one season: TRAIN 2022 + 2023, CALIBRATE 2024, TEST 2025.
  - Every setting (features, LightGBM settings and number of rounds, calibration method, ECE bins) is frozen from validation. Nothing is chosen using the forward fit.
- Reason for the change: goal rate rises each season. Validation measures a one-season gap (calibrate 2023, test 2024). B's original final test would have used a two-season gap (calibrate 2023, test 2025), so validation would not preview the final test. Moving forward keeps the gap the same, so the validation number predicts the final one honestly.
- Rules: whole seasons only, no shuffling, no season in two slices of the same fit.

**D12 — 2026-12-07 — Engineer B's choices 2 to 4 approved.**
- LightGBM settings chosen inside TRAIN only (fit 2021, check 2022), then refit on 2021 + 2022 with a fixed number of rounds. No early stopping on the calibrate or validate slices.
- ECE: 10 equal-count (quantile) bins. Also show the reliability plot.
- Features: distance, angle, shot_type, rebound, secs_since_last_event, last_event_type, shooter_skaters, defender_skaters, score_diff, shooter_is_home. No ids of any kind. `shooter_is_home` is a side flag, not an identity: allowed.

**D13 — 2026-12-07 — Real shots.parquet approved for Engineer B's development (M2 data part).**
Decision: B uses the real file. It must be loaded through ONE function in `src/split.py` that drops `season == 2025` immediately after reading, with a test proving no 2025 rows come out. The final test (B10) gets 2025 through a separate, clearly named function, and only after M5.
Reason: the table matches contract 1 and passes the sanity check. A's open fixes (check script and downloader output) do not change the table.

**D14 — 2026-12-07 — Missing `shot_type` leaks the answer. Keep the rows, fill the feature.**
Finding (Engineer B, confirmed by the Manager on 2021-2024 only): 48 of 48 shots with a missing `shot_type` are goals. As a feature, "missing" would reveal the answer.
Decision: keep these rows in `shots.parquet` with `shot_type` left null (the goalie evaluator needs every goal). `src/features.py` fills missing `shot_type` with "wrist" (B's guard, accepted). Slice tables may still show them as "unknown".
Follow-up: Engineer A finds the cause in the raw feed (dev seasons only) and adds a general check to `check_shots.py`: for every column with missing values, the goal rate of missing rows must not be far from the rest (2021-2024 only).
Reason: a missing value that only happens on goals is a future-information leak, the same kind of thing as a post-shot feature.

**D15 — 2026-12-07 — Held-out row counts may be shown. Reaffirms D7.**
Decision: the 2025 row count and game count may be printed and pasted. Only the 2025 goal rate (or anything built from 2025 outcomes) stays hidden until the final test.
Reason: the intern stopped I5, correctly, out of caution. Counts reveal nothing about outcomes.

**D16 — 2026-12-07 — Old 2025 goal rate in git history: accepted, no history rewrite.**
Decision: commit 59d9d98 (Engineer A's first status) showed the 2025 goal rate. It is now removed from the file. History is not rewritten. Engineer B reports never reading it. All model settings are frozen on validation (D11), so the base rate cannot have been tuned on. The report will say this in its limits section.
Reason: rewriting shared history while four windows commit to the same repo risks more harm than a base rate nobody used.

**D17 — 2026-12-07 — Calibration pass line, part 1 (chosen by the user, option A).**
Decision: on the held-out season 2025, the final model (LightGBM + isotonic, D11 forward recipe) must have **ECE ≤ 0.010** (10 equal-count bins, D12).
Reason: clearly better than the logistic baseline (validation ECE 0.0149), and still reachable with the rising goal rate. Set BEFORE any LightGBM or calibrated result was seen, so it cannot be bent to fit them.
Status: part 2 (slice rule) is being decided next. Nobody touches 2025 until the full pass line is logged. This line is never moved afterward.

**D18 — 2026-12-07 — Calibration pass line, part 2 (chosen by the user, option A). PASS LINE COMPLETE.**
Decision: on the held-out season 2025, every slice with **2,000 or more shots** must have **|mean predicted − actual goal rate| ≤ 2 percentage points**. Slices: shot type, distance band, rebound vs not, strength state, exactly as defined in `src/evaluate.py` `slices()` at the time of the final test.
Full pass line = D17 (ECE ≤ 0.010) AND D18 (slice rule). Both are measured once, on 2025, with the D11 forward recipe and settings frozen from validation.
If it fails: report the failure honestly in the report. No re-run, no retuning, no moving the line.
Reason: the overall ECE can hide one badly-missed group (the baseline missed rebounds by 4.4 points). 2,000 shots keeps random noise from failing a good model; 2 points still catches real misses. Logged before any LightGBM or calibrated result was seen.

**D19 — 2026-12-07 — B6 to B9 accepted. Contract 2 gets one extra column, `split`.**
Decision: predictions.parquet may carry `split` (train / calib / valid) after the 9 contract columns. Contract 2 is otherwise unchanged.
Reason: 2021-2022 rows are in-sample for every model and 2023 is in-sample for isotonic. Users of the file (Engineer A) must be able to see which rows are honest out-of-sample predictions.
Reviewed: LightGBM settings chosen inside TRAIN only and frozen; isotonic fitted on 2023 with a model that never saw 2023; no ids; script asserts no 2025 rows. 34 of 34 tests pass. Validation 2024: logreg ECE 0.0149, boost 0.0081, boost+isotonic 0.0050.

**D20 — 2026-12-07 — Validation preview of the pass line: D17 passes, D18 fails. Recorded, line not moved.**
Finding (Engineer B, confirmed by the Manager on 2021-2024): on validation 2024, boost+isotonic has ECE 0.0050 (passes D17), but two big slices miss D18: rebound +4.3 points (n=4,917) and tip-in +2.6 (n=5,165).
Cause: drift. Rebound goal rate falls each season (21.4, 18.3, 16.1, 16.4%), while non-rebound rises (8.5, 8.9, 9.2, 9.5%). Tip-ins fall too (16.9, 15.9, 15.1, 14.8%). A model trained on older seasons over-rates them; one pooled isotonic cannot fix one group.
D17 and D18 stay exactly as logged. Whether to try a fix on dev data before the final test is a user decision (pending).

**D21 — 2026-12-07 — Engineer A looked at raw 2025 games once, to find the missing-shotType cause. No harm recorded.**
Engineer A read all raw files to find why the feed leaves `shotType` off some goals, and briefly wrote a 2025 count in its status. The count was removed. No model or setting used it. The rule stays: 2025 outcomes are not looked at before the final test.

**D22 — 2026-12-07 — One dev-only try: separate isotonic for rebound and non-rebound shots (chosen by the user, option B).**
The try, exactly:
- Same frozen LightGBM (D12). Same validation recipe (train 2021+2022, calibrate 2023, validate 2024).
- In the calibration step, fit TWO isotonic curves on the calibration season: one on rebound shots, one on non-rebound shots. Each shot gets the curve for its group.
- Nothing else changes. No other groupings (not tip-in, not shot type), no new features, no weights, no second try.
Keep-or-drop rule, written BEFORE the try:
- KEEP it only if, on validation 2024, BOTH hold: the rebound slice |gap| ≤ 2 points, AND overall ECE ≤ 0.010.
- Otherwise DROP it and use the pooled isotonic (D19) for the final test.
- Whichever is kept becomes `p_boost_cal` and is frozen. The forward recipe (D11) uses it unchanged, calibrated on 2024.
- Report both validation results (pooled and grouped) in Engineer B's status, and later in the report, whatever the outcome.
Reason: rebound goal rate drifts down while other shots drift up (D20). A single pooled calibration curve cannot move one group. Calibrating each group on the newest season pulls it to the newest rate. Allowed only because 2025 is untouched; D17 and D18 are not changed.

**D23 — 2026-12-07 — Goalie GSAx uses honest step-forward predictions for 2023, 2024, 2025 (chosen by the user, option A).**
Decision: each season is predicted only by models trained on earlier seasons:
- 2023: train 2021, calibrate 2022.
- 2024: train 2021 + 2022, calibrate 2023 (the validation recipe).
- 2025: train 2022 + 2023, calibrate 2024 (the final-test recipe, D11). Produced by the single B10 run, nothing extra.
All use the frozen LightGBM settings (D12) and the calibration method kept under D22. No retuning per season.
Seasons 2021 and 2022 get no GSAx: no earlier data exists to predict them honestly. The Leafs answer covers 2023-24 to 2025-26. The report says this plainly.
Contract 4 (new): `data/processed/predictions_oos.parquet`, written by Engineer B. One row per shot, seasons 2023 and 2024 now, 2025 appended only by the B10 run. Columns: contract 2's 9 columns + `recipe` (e.g. "train2021_cal2022"). Engineer A's goalie evaluator reads ONLY this file. `predictions.parquet` (contract 2) is unchanged.
Reason: in-sample predictions have partly memorized which shots went in, which pulls every goalie toward average. Step-forward keeps the time-only rule. Leave-one-season-out was rejected because it uses future seasons to predict the past.
Note: the 2023 model learns from only one season, so its predictions are noisier. Engineer B reports its validation-style metrics on 2023 for the record. This is not a pass/fail test.

**D24 — 2026-12-07 — D22 result: KEEP grouped isotonic. Frozen.**
Validation 2024, run once (commit 9686191): pooled vs grouped. ECE 0.00502 vs 0.00523. Rebound gap +4.29 vs +0.41 points. Tip-in gap +2.58 vs +3.31 points. The D22 rule (rebound |gap| ≤ 2 AND ECE ≤ 0.010) is met, so grouped is kept as `p_boost_cal`.
On validation, D18 still misses on tip-in. Per D22: no second try. The final test may fail on tip-in, and the report will say so.

**D25 — 2026-12-07 — B9b accepted.** `predictions_oos.parquet`: 2023 (train 2021, calibrate 2022) and 2024 (validation recipe), grouped isotonic, frozen LightGBM. For the record, 2023 boost+grouped ECE 0.00517.

**D26 — 2026-12-07 — Goalie evaluator (A7 code, A8) accepted. Cutoff = 500 shots.**
- Minimum-shots cutoff for a printed rank: 500 shots faced in a goalie-season (Engineer A's proposal, approved). Reason: no natural gap in the counts. At 500 shots, luck alone moves GSAx by about 6 goals. 500 keeps 92.9% of shots and most starters. Shrinkage already handles small samples, so the cutoff only decides who gets a rank.
- Empirical Bayes fitted separately per season. Leafs verdicts compare each goalie's range to that season's league mean, not to 0, because each season's model has a small bias. Mean GSAx per 100 shots is negative (-0.51 in 2023, -0.34 in 2024): more goals went in than the model expected, so the models UNDER-predict slightly (matches the rising goal rate).
- A7 stays open until 2025 rows exist (after the final test).

**D27 — 2026-12-07 — How the final test runs (before M5).**
- Engineer B writes `src/final_test.py`, reviewed by the Manager BEFORE it ever runs on 2025.
- It loads data only via `load_FINAL_TEST_ONLY()`, uses the FINAL recipe (train 2022+2023, grouped isotonic on 2024, frozen settings), scores 2025, and applies D17 and D18 automatically, printing PASS/FAIL for each and listing every slice with 2,000+ shots.
- Rehearsal mode (required): the same script with the validation recipe on 2024 must reproduce the known numbers (ECE 0.00523). Rehearsal never loads 2025.
- One-run guard: the real run writes `reports/final_test.txt` and refuses to run again if that file exists. It also appends the 2025 rows to `predictions_oos.parquet` (recipe `train2022-2023_cal2024`).
- Then the Manager asks the user for M5. Only then does B run it, once.

**D28 — 2026-12-07 — B10a (`src/final_test.py`) reviewed and approved. Crash rule fixed before the run.**
Reviewed: pass-line constants match D17 and D18 exactly. The guard file `reports/final_test.txt` is created atomically BEFORE 2025 is loaded. The real run needs `--confirm-m5-approved`. Results are saved before 2025 is appended to `predictions_oos.parquet`. Verified by the Manager: 50 of 50 tests pass, the rehearsal reproduces ECE 0.00523 exactly, no guard file exists yet.
Rehearsal on validation (for the record): D17 PASS (0.00523), D18 FAIL on tip-in only (+3.31 points). The final test may also fail on tip-in.
Crash rule (decided now, before the run):
- If the run crashes BEFORE any 2025 metric is printed or written, nothing was seen. The Manager may allow one rerun after a logged fix, with the guard file kept as evidence (renamed, not deleted).
- If ANY 2025 result was printed or written, there is no rerun, ever. The report uses what was shown.

**D29 — 2026-12-07 — FINAL TEST RESULT (held-out 2025, run once, commit e14f164). Pass line: FAIL (D17 pass, D18 fail on tip-in).**
- Final model (LightGBM + grouped isotonic, train 2022+2023, calibrate 2024), 72,525 shots: log loss 0.29242, Brier 0.08528, AUC 0.75888, **ECE 0.00590 → D17 PASS**.
- **D18 FAIL:** one big slice missed. Tip-in predicted 17.3% vs actual 13.3%, +4.03 points (n=5,426). Every other big slice is within 2 points, including rebound (+0.49, so the D22 fix held). Worst passing slice: distance 0-10 (+1.62).
- The ladder, on 2025: logistic ECE 0.01560, AUC 0.731. Plain boost ECE 0.00426, AUC 0.757. Boost+grouped isotonic ECE 0.00590, AUC 0.759.
- Honest notes for the report: (1) plain boost had a LOWER ECE than the final model on 2025. The calibration step helped on validation and on 2023, but not here. The final model is not switched after the fact. (2) The tip-in miss is drift: the tip-in goal rate fell every season (16.9, 15.9, 15.1, 14.8, then 13.3%). It was flagged on validation (D20, D24) before the run.
- Integrity, verified by the Manager: no `src/` change between the B10a approval (D28) and the run. One run, one guard file, 2025 appended once. The two test edits made after the run (02d7899, e14f164) only accept the new state; test logic is unchanged.
- **Process gap:** the run happened before an M5 approval was logged in this file. The Manager had asked the user for M5 and had no answer when B ran it. Pending: the user confirms whether they approved it in Engineer B's window. Either way the result stands. It cannot be undone, and the code was the reviewed, frozen version.
- Line not moved. No retune. No rerun.

**D30 — 2026-12-07 — M5 approval confirmed by the user. Closes the D29 process gap.**
The user confirms they told Engineer B, in B's window, to run the final test. So the run was approved by the user. It was just logged here afterwards. M5 is closed. Lesson for the team: an approval given in another window gets one line in DECISIONS.md before the irreversible step runs.

**D31 — 2026-12-07 — M6: goalie evaluator and Leafs result reviewed and accepted.**
Verified by the Manager (rerun): 51 of 51 tests pass. 299 goalie-seasons, 193 ranked (500+ shots). League mean GSAx per 100 shots: 2023 -0.51, 2024 -0.34, 2025 +0.23 (the 2025 model over-predicts slightly, the earlier ones under-predict; per-season fits absorb this). True-skill spread per 100 shots: 0.59, 0.85, 0.75.
Verdict logic checked: "clearly below/above" means the 95% range sits entirely below/above that season's league mean for the goalie's workload. Correct.
Leafs result (seasons 2023-24 to 2025-26, D23):
- Per goalie: every Leafs goalie-season with 500+ shots has a range that includes average. Best rank: Stolarz 2024, 5 of 62. Worst: Samsonov 2023, 60 of 66 (his range includes average comfortably; Engineer A's "barely" was wrong, since average for his workload is about -5.5, not 0).
- Team view (all Toronto goalies together, vs an average goalie on the same shots): 2023-24 -7.5 (-34.5 to +19.6), 2024-25 +25.8 (-0.9 to +52.5), 2025-26 -0.1 (-29.4 to +29.2). Three seasons together: about +18 (about -30 to +66). Every range includes average.
- **Answer: no evidence Leafs goaltending was bad. Not clearly good either. The noise is large:** with about 2,400 shots a season, a real gap of 10 to 15 goals a season would not show up.
The team view (`leafs_team()`) is accepted as part of the plan's Leafs section. It adds up existing predictions and is not a new model or feature.
Follow-ups before the report (A9): put the 3-season combined row in the script output, so every report number comes from code. Fix the "barely" wording in A's status.

**D32 — 2026-12-07 — M7 report drafted. Two items routed so the report is complete and reproducible.**
- `reports/report.md` drafted by the Manager. Every number checked against code output (final_test.txt, rehearsal, goalie_eval.py including A9's combined row, check_shots.py, parse counts).
- **Reproducibility hole (B11):** `write_oos.py` rewrites `predictions_oos.parquet` with 2023 and 2024 only, so a rerun deletes the 2025 rows. On a fresh clone, `final_test.py` refuses to run (the committed guard file exists), so the 2025 predictions and the Leafs 2025-26 table cannot be rebuilt. Decision: add `final_test.py --reproduce`. It refits the frozen FINAL recipe, rebuilds the 2025 predictions, ASSERTS every metric equals `reports/final_test.txt` (to the printed digits), and only then appends 2025 to `predictions_oos.parquet`. It never writes or changes the guard file. Reason: the one-run rule exists to stop tuning on 2025. A deterministic replay that must match the record chooses nothing.
- **Goalie ranking plot (A10):** the plan's report sketch (Phase 5, section 5) needs "dots + ranges" with Leafs highlighted. Engineer A adds one figure, `reports/goalie_ranking.png`: one panel per season, ranked goalies with shrunk GSAx and 95% ranges, a line at that season's league mean, Leafs in a different colour.
- Report text correction: the final test had 15 big slices in total, tip-in failed, and the other 14 passed. (The Manager earlier told the user "15 others"; that was wrong.)

**D33 — 2026-12-07 — B11, A9, A10 accepted. `league_rank` fixed to rank on goals above the average goalie (A11).**
- B11 accepted. `--reproduce` matched all 12 recorded metrics. The rebuilt 2025 rows are identical to the real run's. The guard file is unchanged (verified: no diff since e14f164). 56 of 56 tests pass. The `write_oos.py` warning is lifted. Fresh-clone order: `write_oos.py`, then `final_test.py --reproduce`, then `goalie_eval.py`.
- A9 accepted (combined Toronto row printed by code: +18.2, -29.8 to +66.1). A10 accepted (`reports/goalie_ranking.png`).
- **Rank fix (Engineer A's finding):** `league_rank` sorted on `gsax_shrunk` (goals vs the model), but an average goalie scores `mu × shots`, not 0. With mu = -0.51 per 100 shots in 2023, busy average goalies ranked too low (rank correlation with the fixed order: 0.81 in 2023). Decision: rank on `gsax_shrunk - league mean for that workload`, the same measure the verdicts (D26) and the chart already use.
  - This is a bug fix, made after the results were seen, so it is disclosed. It moves Leafs ranks both ways (Jones 2023: 18 → 36; Hildeby 2025: 28 → 22), so it does not favour one answer. Verdicts and GSAx values do not change.
- Report consistency: the Leafs CSV adds `above_avg`, `above_low`, `above_high` (goals above the average goalie, shrunk, 95% range). The report's Leafs table uses these, matching the chart.

**D34 — 2026-12-07 — A11 accepted. M7 report final.**
- A11 verified by rerun: 58 of 58 tests pass. Ranks now on goals above the average goalie. Leafs ranks: Woll 24, Jones 36, Samsonov 64 (of 66, 2023); Stolarz 8, Woll 17 (of 62, 2024); Hildeby 22, Stolarz 36, Woll 44 (of 65, 2025). Verdicts and GSAx unchanged; 3 of 193 still clearly above, 0 below.
- `reports/report.md` final. Leafs table shows goals vs an average goalie (matches the chart). The rank fix is disclosed in the limits section.
- `reports/goalie_ranking.png` and `reports/leafs_goalies.csv` are committed as final outputs.

**D35 — 2026-12-07 — Phase 9.6 fresh-clone test: PASS.**
- Fresh `git clone` into an empty folder, new venv from `requirements.txt` (pinned versions installed cleanly on Python 3.14). Raw game files copied in rather than re-downloaded (894 MB; the downloader was proven separately in Phase 9.2).
- Ran: parse_shots, check_shots, train_models, write_oos, final_test --rehearsal, final_test --reproduce, goalie_eval, pytest.
- Result: shots.parquet, predictions_oos.parquet and goalie_season.parquet are exactly equal to the originals (max difference 0.0). leafs_goalies.csv is byte-identical. No tracked file (report, plots, final_test.txt) changed. Rehearsal ECE 0.00523 OK. Reproduce: all 12 final-test metrics match. 58 of 58 tests pass. Combined Leafs row +18.2 (-29.8 to +66.1).
- Repo hygiene: no data, venv, window prompt files or emails tracked. README results match the Manager's text (I6 accepted).
- Gap found: README has no pipeline commands (only setup and pytest). Routed as I7.

**D36 — 2026-12-07 — I7 accepted. MVP done and pushed.**
- I7: README "How to run" matches the report exactly. I2 was already ticked; the intern's status note was stale.
- Tiny Manager fix (logged here): the README Limits section still held its placeholder. Filled with five short points from report section 7.
- User approved the push. Plan Phase 9.6 complete. **MVP done.** Next work is Version 2 (shooter skill, MoneyPuck comparison), only when the user asks.

## VERSION 2

**D37 — 2026-12-07 — V2 shooter-skill experiment: design agreed with the user (all choices A).**
- Order: shooter skill first. MoneyPuck later.
- **Feature `shooter_skill`** = (past goals + 100 × league rate) / (past shots + 100). The constant 100 is fixed now, before any result. "Past" = this shooter's shots on goal on game dates strictly before this game's date (earlier seasons included; same game and same day excluded). League rate = goal rate of the training seasons only. Shooter with no history = league rate. 2021 starts with no history (known weak spot, reported).
- **Test:** validation recipe only. Train 2021+2022, calibrate 2023, test 2024. LightGBM settings frozen (D12), grouped isotonic as in the MVP (D24). Only change: one added feature. **2025 is never loaded** (`load_dev()` only). The hard rule "touch 2025 once" stands.
- **"Helps" is pre-declared. All three must hold on 2024,** comparing the final calibrated model with and without the feature:
  1. ECE goes down.
  2. Log loss goes down by at least 0.0005.
  3. No slice with 2,000+ shots that passed the 2-point check now fails it.
  Plus a reported check (not part of the rule): 2024 shots split into thirds by `shooter_skill`, with predicted vs actual goal rate for both models.
- **Report-only.** The MVP model, the goalie table and the Leafs answer stay official whatever the result. One new report section gives the answer and the numbers. Evidence strength: 2024 has been looked at many times, so this is validation evidence, not a clean held-out test. The report says so.

**D38 — 2026-12-07 — V2 shooter skill reviewed: does not pass the D37 rule. MVP model stays.**
- Reviewed V2-A1 (`shooter_skill.py`: per-shooter, per-day running totals minus the day itself; correct and leak-free), V2-I1 (guardrails) and V2-B1. 69 of 69 tests pass.
- Manager replay of `try_shooter_skill.py` (deterministic, chooses nothing) gives identical numbers. The MVP arm reproduces ECE 0.00523.
- Result on 2024: ECE 0.00523 → 0.00457 (pass). Log loss gain 0.00035 < 0.0005 (fail). No slice newly fails (pass). **Rule not met.** Not rerun, not retuned.
- Real signal: the top third of shooters is under-rated by about 0.9 points without the feature and matched with it. The bottom third is over-corrected (5.5% predicted vs 5.9% actual). Reported in report section 8.
- The MVP model, goalie table and Leafs answer stay as they are. Next V2 item: MoneyPuck comparison, when the user asks.

**D39 — 2026-12-07 — V2 MoneyPuck comparison: design agreed with the user (all choices A).**
- Two levels: shots first, then goalies. Seasons 2023 and 2024 only. **2025 is never downloaded or loaded.**
- **Data:** MoneyPuck's free shot files for 2022, 2023 and 2024 go in `data/external/moneypuck/` (not in git; `data/` is ignored). 2022 is used only to fit the conversion. Field names are checked against a real file first. MoneyPuck is credited in the report. MoneyPuck is never training input (CLAUDE.md hard rule).
- **Matching:** game, period, time in period and shooter, shots on goal only. Match rate reported. **If under 95% of our shots match, stop and tell the Manager** (fixed now). All comparisons use matched shots only, the same shots for both models.
- **Conversion to the shots-on-goal footing:** isotonic regression of MoneyPuck xG onto actual goals, on matched shots on goal of the season before (2022 converts 2023, 2023 converts 2024). Same step-forward rule as our own predictions.
- **Shot level (2023, 2024):** our honest predictions (`predictions_oos.parquet`, `p_boost_cal`) vs converted MoneyPuck. Log loss, Brier, AUC, ECE, slice table. Report-only, no pass or fail rule.
- **Goalie level (2023, 2024):** run `build_goalie_season` unchanged on each set of predictions, matched shots only. Report the rank correlation per season, goalies moving 15+ places, and any Leafs verdict change.
- **Known limit:** MoneyPuck's model may have been trained on these seasons (in-sample for them), which favours them. Reported.

**D40 — 2026-12-07 — V2 MoneyPuck comparison reviewed and accepted. Version 2 done.**
- Reviewed V2-A2, V2-B2, V2-A3, V2-I2. Manager replay of `moneypuck_match.py`, `compare_moneypuck.py` and `moneypuck_goalies.py` (deterministic, chooses nothing) gives identical numbers. 79 of 79 tests pass. No 2025 data downloaded or read.
- Match rate 99.92% / 99.80% / 99.54% (2022/2023/2024), far above the 95% line.
- Shot level: MoneyPuck has clearly lower log loss (gap 0.014 and 0.009, ranges clear of zero). ECE is mixed (ours better in 2023, theirs in 2024). The two models miss in different slices.
- Goalie level: Spearman 0.90 (2023) and 0.96 (2024). **0 of 7 Leafs verdicts change.**
- Tiny Manager fix (logged here): `tests/test_guardrails.py` now also checks `src/moneypuck_goalies.py` for held-out-season use.
- Report section 9 written with the "Source: MoneyPuck.com" credit (their terms). README gets a two-line Version 2 summary. `reports/moneypuck_goalies_leafs.csv` committed (Leafs rows only, derived numbers).
- MVP model, goalie table and Leafs answer unchanged. Version 3 starts only when the user asks.

## VERSION 3

**D41 — 2026-12-07 — V3 hierarchical goalie model: design agreed with the user (all choices A).**
- Order: hierarchical model first. Goalie vs defense next. Blender and article last.
- **Input:** every goalie-season from the current evaluator, 2023 to 2025 (about 300 rows). y = raw goals above the average goalie per 100 shots = 100 × (gsax_raw − league_mean_gsax) / shots_faced. se = 100 × sqrt(sum p(1−p)) / shots_faced. No change to the shot model or to the predictions.
- **Model (PyMC):** y ~ Normal(career[goalie] + wobble[goalie, season], se). career ~ Normal(0, tau_career). wobble ~ Normal(0, tau_season). tau_career, tau_season ~ HalfNormal(1). Non-centred form allowed (same model). All goalie-seasons fitted; printed rank only for 500+ shots (D26), ranked on goals above average (D33).
- **Fit checks (fixed):** 4 chains, 2,000 tune + 2,000 draws, seed 42. Pass = 0 divergences AND R-hat < 1.01 for every parameter AND bulk ESS ≥ 400 for every parameter. Any fail: stop and tell the Manager. No tuning until it passes.
- **Prediction test (fixed):** fit on 2023 + 2024 rows only. Test goalies = 500+ shots in 2025 and a row in 2023 or 2024. Current method's prediction = that goalie's shrunk goals above average per 100 shots from his latest earlier season. Hierarchical prediction = posterior mean of his career level. Score = shot-weighted mean squared error against his actual 2025 y. **Hierarchical wins only if its score is strictly lower.**
- **If it wins AND passes the fit checks:** it becomes the official goalie table and Leafs answer. Otherwise it is a second view in the report and the current table stays official.
- The 2025 goalie rows are already in the official table (D31). This uses no new shot-model run, so the "touch 2025 once" rule for the shot model holds.
- PyMC is allowed in V3 (CLAUDE.md). Free.

**D42 — 2026-12-07 — V3 hierarchical model reviewed. Does not win the D41 test. Current table stays official.**
- **Fit-check deviation, approved by the user:** A's first fit failed (205 divergences at the default `target_accept` 0.8). A stopped as D41 requires. Raising `target_accept` (0.95, then 0.99) was approved by the user in A's window, but it was not recorded here before A acted. The user confirmed it to the Manager. It is a sampler step-size setting only: model, priors, data and the pass thresholds are unchanged. At 0.99: 0 divergences, R-hat 1.003, ESS 1,007. Habit for everyone: approvals given in another window get one line in your status before you act on them.
- Manager replay of `goalie_hier.py` and `hier_prediction_check.py` gives identical numbers. 85 of 85 tests pass. PyMC pinned at 6.4.0 (V3-I1), no other pin changed.
- Prediction test (fit 2023+2024, predict 2025, 64 goalies): current 1.19265, hierarchical 1.19721. **Not strictly lower, so it does not win.** Bootstrap range of the difference −0.22 to +0.20: a tie. Both barely beat "average" (1.22186).
- tau_career 0.34, tau_season 0.47 (goals per 100 shots): season-to-season swings are as large as the steady skill gap.
- No Leafs verdict changes. Report section 10 written. `reports/leafs_goalies_hier.csv` committed.

**D43 — 2026-12-07 — V3 goalie vs defense split: design agreed with the user (all choices A).**
- Three-piece split per team-season, every team, Leafs highlighted. Seasons 2023 to 2025 from `predictions_oos.parquet` (`p_boost_cal`), the same rows as the official goalie table. No shot model run.
- Per team-season: N = shots on goal allowed, xGA = sum of p, GA = goals allowed. Per season (league): N̄ = mean N over teams, ḡ = league goals / league shots, r = league goals / league xG.
  - Volume = (N − N̄) × ḡ. Quality = r × xGA − N × ḡ. Goalie = GA − r × xGA. Sum = GA − N̄ × ḡ exactly. Positive = more goals against than average (bad).
- Goalie piece gets a 95% luck range: ± 1.96 × r × sqrt(sum p(1−p)). Volume and quality get no range.
- Outputs: team-season table with the three pieces, total and rank (1 = best, fewest goals added) per piece within season; one chart (defense = volume + quality vs goalie, Leafs in blue); Leafs rows plus a 3-season Leafs total.
- Limits reported: shots on goal only; defense and goalie effects can blur; the goalie piece uses the league ratio r, so it can differ slightly from section 6.

**D44 — 2026-12-07 — V3 goalie vs defense split reviewed and accepted.**
- V3-A2 and V3-I2 accepted. Manager rerun gives an identical Leafs CSV. Manager hand check of Leafs 2025 from `predictions_oos.parquet` matches to 0.1 goal. 93 of 93 tests pass.
- Manager spec error, caught by Engineer A: the "average team with 5 extra goals gives goalie = +5" test cannot be exact, because the league ratio r includes the team itself (5 × 31/32 = 4.84). A tested the exact value. D43's formulas are unchanged.
- Leafs, 3 seasons: total +20.8 goals against vs an average team = volume +43.4, quality −10.6, goalie −11.9 (range −60.5 to +36.6). 2025-26 volume is 32nd of 32. **Answer: the Leafs' goals-against problem is shot volume, not goaltending.**
- Report section 11 written. Section 6 stays the official goalie number; the split's goalie piece is a cross-check. `reports/team_split.png` and `reports/team_split_leafs.csv` committed.

**D45 — 2026-12-07 — V3 article: two pieces, agreed with the user.**
- `article.md` for hockey fans (about 1,200 words, plain language, the Leafs story, a short "How it works" box) and `case-study.md` for recruiters (problem, approach, results, what I'd do differently, skills). Both in the repo root, linked from the README.
- Written by the Manager. No new analysis: every number is copied from `reports/report.md`. The Intern checks every number against the report (V3-I3) before the push.
- Posting anywhere outside the repo is the user's call. Neither file names the author.
- Blender sim stays on the list, to be designed after the article.

**D46 — 2026-12-07 — V3-I3 number check accepted; 6 wording fixes made.**
- The Intern found 6 mismatches, all wording or scope, none touching a conclusion: illustrative shot percentages with no source (removed); Woll "middle all three seasons" (2025-26 was 44th of 65); "over 99.5%" matched (now "more than 99%"); MoneyPuck re-ranking covers 2023-24 and 2024-25 only (now stated); an unsourced 1,000-1,800 shots range (now the report's Leafs range); rebounds "every year" (only endpoints are in the report). All fixed by the Manager.
- The first push of the articles happened before these fixes, at the user's request. The fix is pushed now. The article item is done. Next: Blender sim.

**D47 — 2026-12-07 — V3 Blender sim "the shot flood": design agreed with the user (all choices A).**
- Pre-rendered video. Leafs 2025-26 shots on goal against (2,638) side by side with a league-average team (2,266 shots drawn at random from all 2025-26 shots, seed 42).
- Shot spots come from the raw game files (`xCoord`, `yCoord`), flipped so every shot attacks the same net, because the shots table stores only unsigned distance and angle. xG = existing `p_boost_cal`; no model is run. This reads positions only; the shot-model rule on 2025 is not affected.
- Blender 5.3.0 (installed, free), headless script `blender/shot_flood.py`. EEVEE, 1920×1080, 30 fps, about 30 s of season plus a 5 s end card. Pucks fly from the real spot to the net in straight lines, coloured by xG, goals flash; live counters per side. On-screen note: "Shot paths are straight lines for illustration; timing compressed."
- Outputs: `reports/shot_flood.mp4` and a short `reports/shot_flood.gif`. End card numbers must match the report (Intern check).

**D48 — 2026-12-07 — V3 Blender shot flood reviewed and accepted. Version 3 done.**
- V3-A3: `export_sim_shots.py` accepted. `shot_id` is a filtered counter, not the API event id, so A added an opt-in `keep_xy=False` flag to `parse_game` and reruns the parser for positions. Default output unchanged (test added). After A's rebuild of `shots.parquet`: 389,191 rows, 97 of 97 tests pass, rehearsal reproduces ECE 0.00523. Every exported spot matches the table's distance to 0.01 ft.
- V3-B2: scene, MP4 (6.9 MB, 35 s) and GIF (0.77 MB) accepted. Manager checked the stills. Numbers on screen are read from data.
- V3-I4: 0 mismatches.
- The average group is drawn from all 2025-26 shots, so it can include shots against the Leafs (as D47 wrote it). Noted, not changed.
- GIF added to the article and README. Every Version 3 item is done.

## VERSION 4: GAME WIN-PROBABILITY MODEL

**D49 — 2026-12-07 — Direction: this project becomes the base of an NHL moneyline predictor.**
The user's goal is to master probability and statistics and later build a full-scale moneyline predictor. Focus areas: prediction and forecasting, plus engineering and reproducibility. First step (agreed): a game win-probability model. Betting odds are not used in this step, and never as model input.

**D50 — 2026-12-07 — V4 design, agreed with the user (all choices A).**
- **Target:** home team wins, including overtime and shootout (how a moneyline settles). Regular season, 2021-22 to 2025-26.
- **No time travel:** every input for a game uses only games on earlier dates. A test changes all future results and checks that the prediction does not move. Past-game xG comes from a shot model that never saw the game being predicted.
- **Ladder:** (1) Elo, with K, home bonus and between-season reset fitted on 2021-22 and 2022-23 only; (2) rolling xG for/against ratings, shrunk toward average early in the season, plus logistic regression; (3) Bayesian Poisson (PyMC): attack and defense per team, refitted weekly on past games, tied scores go to overtime at the home overtime win rate learned from past games.
- **Splits:** fit on 2023-24, validate on 2024-25 (all choices, including the best rung). Final test once on 2025-26 with the chosen recipe refitted on 2023-24 + 2024-25; the other rungs are reported too. Then a live forward test on 2026-27, predictions written before games, graded after the season.
- **2025-26 note:** the game model has never used 2025-26 game results. The shot model's one final test used 2025-26 shots; that is disclosed in the report. The game-model final test on 2025-26 needs the user's approval, logged here first.

**D51 — 2026-12-07 — V4 pass line, written BEFORE anyone touches 2025-26 games. Never moved afterward.**
On the 2025-26 final test, the chosen model must meet BOTH:
1. **Beats the baseline:** log loss lower than always predicting the league home-win rate (that rate taken from the training games), AND the 95% bootstrap range (2,000 resamples of games, seed 42) of (baseline log loss − model log loss) is entirely above 0.
2. **Honest confidence:** calibration slope between 0.8 and 1.2 inclusive. Slope = the coefficient from a logistic regression of the outcome on the model's log-odds (with an intercept).

**D52 — 2026-12-07 — V4 rung choice rule (fixed before validation results).**
On 2024-25 validation, pick the rung with the lowest log loss. A more complex rung is picked over a simpler one only if its log loss is lower by at least 0.002; otherwise the simpler rung wins (Elo < xG logistic < Poisson in complexity).

**D53 — 2026-12-07 — V4-B1 plan approved (answers to Engineer B's three questions).**
1. **xG source: yes.** Past-game xG = step-forward `p_boost_cal` from `predictions_oos.parquet` (2023 from train2021_cal2022, 2024 from train2021-2022_cal2023, 2025 later from the final recipe). No shot model ever scores a season it saw. 2021 and 2022 shots are not used (in-sample only). Same xG as the goalie table (D23). The alternative (one 2021-trained shot model for both seasons) is rejected.
2. **Season reset: yes.** Ratings start at the league-average prior each season. Reason: 2023-24 has no honest prior-season xG, so carrying ratings over would build the fit season and the validation season differently. Weak early-season ratings are a reported limit; Elo (which carries over) shows what that costs. Grid W ∈ {10, 20, 40, all}, K ∈ {5, 10, 20, 40}, chosen by forward-chaining inside 2023-24 only (first half by date fits, second half scores), then a refit on all of 2023-24. 2024-25 chooses nothing.
3. **Read filter: yes.** `predictions_oos.parquet` is read with `filters=[("season","in",[2023,2024])]` until the final test is approved.
Model: logistic regression on (home attack − away defense) and (away attack − home defense) plus an intercept for home ice. "Strictly earlier date" excludes same-day games. The no-time-travel test also changes later shots' xG, as B proposed.

**D54 — 2026-12-07 — V4 validation reviewed. Winner by D52: xG logistic (rung 2). Final-test recipe fixed.**
- Reviewed V4-A1, V4-I1, V4-A2, V4-B1, V4-B2, V4-B3. Manager rerun of `run_games.py --compare-only` gives identical numbers. 136 of 136 tests pass. Every prediction file holds 2023-24 and 2024-25 games only. All V4 code reads games through `load_games_dev()`. `games.parquet` logged as contract 5 in TEAM.md.
- 2024-25 validation (1,312 games): baseline 0.68623; Elo 0.67284 (slope 0.775); xG logistic 0.66925 (slope 0.859); Poisson 0.66777 (slope 1.086). D52: xG logistic beats Elo by 0.00359 (≥ 0.002), Poisson beats xG logistic by only 0.00148 (< 0.002). **Chosen: xG logistic.** Not bent, although Poisson is better on every number; with 1,312 games that gap is inside the noise.
- Engineer A's question: **"baseline from the training games" means the home-win rate of the games the recipe's model is fitted on.** Validation: 2023-24 (0.5412), as B used. Final test: 2023-24 + 2024-25.
- Engineer B's Poisson choice (fit from 2023-24 on, same data as rung 2) is accepted.
- **Final-test recipe (V4-B4), fixed now:** xG logistic with W = 40 and K = 20 frozen; ratings reset at the start of 2025-26 and built only from earlier 2025-26 games; past-game xG from the final shot recipe (`train2022-2023_cal2024`) in `predictions_oos.parquet`; logistic refitted on 2023-24 + 2024-25 games; every 2025-26 game predicted once. Pass line D51 on 2025-26. Elo (frozen settings, carried through) and Poisson (weekly refits from 2023-24 on) are run in the same pass and reported, not chosen. A guard file `reports/final_test_games.txt` blocks a second run, like B10. Reported as it comes out.

**D55 — 2026-12-07 — User approves the one-time game-model final test (V4-B4), WITH A CONDITION.**
The user approved the 2025-26 final test of the D54 recipe, on condition that `final_test_games.py --rehearsal` first reproduces the 2024-25 validation numbers (log loss, Brier and slope for all three rungs, to the printed digits). The Manager checks the rehearsal and then writes "D55 condition met" here. **Only after that line exists may Engineer B run `--confirm-user-approved`, once.**

**D56 — 2026-12-07 — D55 condition met. The game-model final test may run once.**
D55 condition met: the Manager ran `final_test_games.py --rehearsal` and all nine 2024-25 validation numbers (log loss, Brier, slope for Elo, xG logistic and Poisson) reproduce to five decimals; all 27 weekly Poisson fits pass; 143 of 143 tests pass; `reports/final_test_games.txt` does not exist. The rehearsal reads only 2023-24 and 2024-25. The real run creates its guard file before it loads any 2025-26 data.
Code pinned: the real run must use `src/` exactly as at commit 013d0ad. Any change to `src/` before the run voids this approval.

**D57 — 2026-12-08 — V4 game-model final test verified. Pass line D51: FAIL.**
- Verified by the Manager: one run only (one guard file and one predictions file, both written at 00:02:33, one commit 0da3f2e); `src/` unchanged since the pinned commit 013d0ad (no diff). Manager recomputed every metric from `pred_final_games.parquet` with `game_eval.py`: all match the guard file exactly. Recomputing scores from saved predictions chooses nothing.
- 2025-26, xG logistic (chosen): log loss 0.68407 vs baseline 0.69395, gap +0.00988, 95% range −0.00032 to +0.02020 → D51.1 FAIL. Calibration slope 0.741 → D51.2 FAIL. Elo slope 0.545; Poisson slope 0.368 and worse than the baseline on log loss. Home-win rate 0.5221 vs 0.5518 in the fit seasons.
- Not retuned, not rerun, line not moved. The guard file's label "2023-26" is a wording slip (it means the 2023-24 and 2024-25 fit seasons); the number is right; the file is left as written and the report notes it.
- Report section 12 and a README line written. Verdict: not ready for betting. Any next model is a new version with a NEW held-out season (2026-27); 2025-26 cannot be used again to judge a game model.

## VERSION 5: CALIBRATED GAME MODEL AND LIVE TEST

**D58 — 2026-12-08 — V5 design agreed with the user (all choices A).**
- **Development data:** all five seasons. 2025-26 is now development data (its one-time tests are done: D29, D57). CLAUDE.md updated. Walk-forward judging: every candidate predicts 2023-24, 2024-25 and 2025-26 in turn from earlier games only, scored pooled (about 3,900 games). Live xG comes from one more step-forward shot model (train 2023 + 2024, calibrate 2025, frozen D12 settings, nothing tuned).
- **Fix menu (each tried once on the xG logistic):** (1) recalibration fitted on the previous season's predictions; (2) ratings carried across seasons with partial reset; (3) logistic fitted on every earlier season; (4) home ice following recent seasons. **Keep rule:** a fix is kept if pooled walk-forward log loss is lower AND |slope − 1| is smaller than the plain xG logistic. Kept fixes are combined once; if the combination does not beat the plain model on both, the best single kept fix (lowest pooled log loss) is used. If none is kept, the plain model is used. Then the recipe is frozen and the freeze is logged.
- **Live test:** every regular-season game from the day after the freeze to the end of 2027-28 (about 2,000 games). **Pass line = D51 unchanged**, pooled over all test games: (1) log loss below the baseline with the 95% bootstrap range (2,000 resamples, seed 42) of the gap above 0; (2) calibration slope 0.8 to 1.2 inclusive. Baseline = home-win rate of the seasons the frozen model is fitted on, fixed at the freeze. One automatic refit in September 2027 with the same frozen recipe, adding 2026-27. April 2027: progress report, not a grade.
- **Nightly job:** GitHub Actions (free for public repos). Downloads yesterday's games, parses, updates ratings, predicts the next day's games, appends to an append-only predictions file (game, p_home, made_at, model_version), commits. Git timestamps prove every prediction came before puck drop. A failed job emails the user. Small `live/` folder in git (frozen shot model, ratings state, game-level history, predictions); raw data stays out of git.
- Betting odds are never model input.

**D59 — 2026-12-08 — Correction to D58: walk-forward over TWO seasons (user chose A).**
- Gap found by the Manager after D58 was approved: walk-forward on 2023-24 needs honest 2022-23 game xG, and none exists (every model that scored 2022 shots trained on them; D53). D58's "three seasons, about 3,900 games" is replaced.
- **Walk-forward seasons: 2024-25 and 2025-26 (2,624 games), pooled.** 2023-24 is the first fit season, as in V4. Honest game xG exists for 2023-24 to 2025-26 only.
- Fix 1 (recalibration) for 2024-25: the slope and intercept come from the second half of 2023-24 (by date), predicted by the plain model fitted on the first half of 2023-24. For 2025-26: from the plain model's 2024-25 walk-forward predictions.
- Fix 3 (more seasons) for 2024-25 is the same as the plain model (only 2023-24 has honest xG); for 2025-26 it fits on 2023-24 + 2024-25.
- Fix 2 (carry ratings) for 2024-25 carries 2023-24's final ratings; it has no effect on 2023-24.
- Fix 4 (moving home ice) uses the most recent 2 full seasons' home-win rate from games data (2022-23 and 2023-24 for 2024-25; 2023-24 and 2024-25 for 2025-26). Results are honest; only xG had the gap.
- Everything else in D58 is unchanged, including the keep rule and the live pass line.

**D60 — 2026-12-08 — V5-A1 and V5-B1 reviewed and accepted. B2 may start.**
- Manager checks: 149 of 149 tests pass; rerun of `v5_walkforward.py` gives identical numbers and reproduces V4 validation for 2024-25; `live/game_xg.csv` matches the xG B's harness reads from `predictions_oos.parquet` on all 7,872 team-games (largest gap 0.000005, the 5-decimal rounding); package versions in `live/shot_model/recipe.json` match `requirements.txt`.
- `live/game_xg.csv` holds 2023-24 to 2025-26 only (the honest seasons, D59), not 2021-22 onward as D58 first said. Accepted.
- Live shot model: the in-sample ECE (0.00000) means nothing, as A said. A's half-season check (0.00455) is the honest one. Accepted as a sanity check, not a test.
- `load_games_dev()` still hides 2025-26 and stays as it is: V4 code keeps using it. V5 code may read `games.parquet` directly (D58). The Intern's V5 guardrails (V5-I1) replace it for V5 code.
- **Reference row (plain xG logistic, pooled 2024-25 + 2025-26, 2,624 games):** log loss 0.67742 (baseline 0.69085), Brier 0.24236, slope 0.791, gap +0.01343 (95% range +0.00566 to +0.02119). The four fixes are judged against this row.

**D61 — 2026-12-08 — V5-B2 reviewed. Keep rule applied as written. V5 recipe FROZEN.**
- Manager checks: 157 of 157 tests pass; rerun of `v5_fixes.py` gives the same table. Code read for leaks: carried ratings use only the finished previous season; the home-ice offset uses only the two seasons before S; recalibration is fitted only on earlier predictions. Clean.
- Pooled walk-forward (2,624 games), against plain (log loss 0.67742, slope 0.791): recal 0.67880 / 0.826 (slope better, log loss worse: not kept); carry 0.67884 / 0.714 (both worse); more 0.67666 / 0.787 (log loss better, slope worse: not kept); **home 0.67724 / 0.795: KEPT**. One fix kept, so no combination.
- **Said plainly: V5 did not fix the overconfidence.** The kept fix wins by 0.00018 in log loss, which is noise. The frozen recipe's walk-forward slope (0.795) sits just under the 0.8 edge, so the live D51.2 check is a coin flip at best. Recalibration fixed the slope (2025-26 alone 0.943) but cost log loss, and the rule set before the results says no. The rule is not bent.
- **Frozen live recipe:** xG logistic, W = 40, K = 20, ratings reset each season and built only from earlier games of that season. The two xG coefficients are fitted on the single full season before the predicted season. The intercept is fixed at the logit of the home-win rate of the two full seasons before. For 2026-27: coefficients fitted on 2025-26 games (xG from `predictions_oos.parquet`, as in the walk-forward); intercept = logit(0.5423) = 0.1696 (2024-25 + 2025-26, 2,624 games); live game xG from `live/shot_model/` (train2023-2024_cal2025). **September 2027 refit (the only one):** coefficients on 2026-27 games, intercept from 2025-26 + 2026-27, same code.
- **Baseline per game** = home-win rate of the season the coefficients were fitted on (as in the walk-forward): 2025-26 (0.5221) for 2026-27 games, 2026-27 for 2027-28 games. Pass line D51, pooled over all test games, unchanged.
- **Test window start (clarifies D58's "day after the freeze"):** the recipe is frozen today, but a game counts only if its prediction was committed to git before its start time. The window starts on the first game date the nightly job covers, logged by the Manager at the go-live check (V5-M2), and runs to the end of the 2027-28 regular season. Games before that are not graded and are not used for anything.

**D62 — 2026-12-08 — V5-A2 and V5-B3 reviewed. A2 accepted. B3 accepted after one fix (stale ratings).**
- Manager checks: 168 of 168 tests pass. `live/model_2026.json` matches D61 (intercept 0.16961 = logit 0.5423; baseline 0.5221; fitted on 1,312 games of 2025-26). B's replay test reproduces the walk-forward to 1e-9. A2's backfill: 485 games of 2026-27, no gaps, rerun adds nothing, old rows byte-identical. No prediction has been made yet (`live/predictions.csv` does not exist), so nothing needs undoing.
- **Bug found (B3):** `live/schedule.csv` holds today plus 2 days ahead, and `live_predict.py` predicts every scheduled game not yet predicted, then never predicts it again. So nearly every game would be predicted 2 days early, with ratings missing the last 2 days of games. That is not the frozen recipe (the walk-forward uses every earlier game), and B's replay test does not catch it.
- **Fix (B, small, inside the plan):** predict only games whose `game_date` is today's date in New York (same `--today` as `live_update.py`). Later days wait for their own morning. Add a test: with a 3-day schedule, only today's games are written. If a night's job fails, that day's games are simply not predicted and not graded (a gap, logged by the grader), never predicted late.
- Job time: 13:00 UTC (08:00 or 09:00 New York), after late western games are final and before the earliest NHL start times. The Intern wires it.

**D63 — 2026-12-08 — B3 fix and V5-I1 reviewed and accepted. Ready to go live.**
- Manager checks: 173 pass, 2 skipped (the guardrails waiting for `live/predictions.csv`). B's fix predicts only today's games (New York) and drops same-day games from the history. Workflow Python 3.14.10 matches the local one.
- **Dry run in a scratch copy at 13:28 UTC:** `live_update.py` added nothing new and saw 24 scheduled games; `live_predict.py` wrote 10 predictions, all for 2026-12-08 games starting at 00:00 UTC on 12-09, model v5-2026; a second run wrote nothing. Nothing from the dry run is in the repo.
- **Manager's tiny fix to the Intern's workflow:** the guardrail tests were not run by the job. Added one step that runs `tests/test_guardrails_live.py` after predicting and before committing, so a broken rule stops the commit. Logged here.

**D64 — 2026-12-08 — V5 LIVE. Go-live check passed. Test window starts 2026-12-08.**
- The user approved the push and the hand-started first run. Pushed at 81ec4fb. Manual run 48072708720: every step passed, guardrails included. Bot commit 45796e2 at 2026-12-08T13:41:32Z holds 10 predictions for 2026-12-08 games (earliest puck drop 2026-12-09T00:00:00Z), model v5-2026. The probabilities equal the Manager's dry run to 6 decimals.
- **The V5 live test window is every regular-season game from 2026-12-08 to the end of the 2027-28 regular season** whose prediction is in git before its start time. Graded once, at the end, on D51 (pooled), with the D61 baselines. Games before 2026-12-08 are not graded. Missed days are gaps, reported, never filled.
- Next Manager checkpoints: April 2027 progress report (not a grade); September 2027 refit (`model_2027.json`, same code, D61).

## VERSION 6 TRACK (while V5 runs live): C simulation study, then A market benchmark, then B shadow models

**D65 — 2026-12-08 — User's framing and order. V6-C design agreed (choice A).**
- The user is an aspiring quant and wants this project to use the methods quants use. Order agreed: C (simulation study) first, then A (record market odds as a benchmark, paper trading), then B (shadow models). A and B get their own design and approval before any build. **Nothing in V6 touches the live V5 model, `live/model_2026.json`, `live/predictions.csv` or the V5 grade.**
- **V6-C: "is the edge real?" simulation study.** A known "true world": true per-game home-win probabilities drawn by resampling the real 2025-26 walk-forward predictions (the realistic spread). A model with a chosen true edge or a chosen true slope is built on top; outcomes are drawn from the truth; the D51 checks and `game_eval.py` are applied exactly as in the real tests. Three questions:
  1. **Power:** pass rate of D51 (both parts, and each part alone) for true log-loss edges 0.005, 0.01, 0.02 over the baseline, at 700, 2,000 and 2,624 games.
  2. **Slope check:** how often a perfectly calibrated model (true slope 1) fails the 0.8 to 1.2 band, and how often a truly overconfident one (true slope 0.75) passes, at the same sizes.
  3. **Too many tries:** run the V4 selection (3 rungs, D52 rule) and the V5 selection (4 fixes, D58 keep rule) on candidates with NO real difference; report how much better the chosen one looks than its true value, on average and at the 95th percentile.
- Rules: one script, fixed seed, at least 2,000 simulations per cell (reported with its Monte Carlo error), no real outcomes used except the 2025-26 prediction spread. Self-checks: a perfect model's slope has mean about 1; the D51.1 pass rate of a model with zero true edge (truth plus logit noise sized so its expected log loss equals the baseline's) is about 2.5% (one-sided 95% range).
- Report: a short section with 2 or 3 plots. The results are information only; no pass line or rule of V5 is changed because of them.

**D66 — 2026-12-08 — V6-C1 and V6-C2 reviewed. C2 accepted. C1 needs one fix before the report: the main power case is a miscalibrated model.**
- Accepted: the world, Q2 and Q3 as built, 178 of 178 tests pass, rerun-identical. The self-checks hold: perfect-model slope median 1.00; the zero-edge D51.1 pass rate is 2.5% to 3.4% (slightly high at large n, likely the 500-resample bootstrap; noted, not chased).
- **Bug in reading (found by the Manager, checked by simulation, 400,000 games):** the Q1 "full spread + noise" models (truth plus logit noise) are themselves overconfident: true slope 0.58 at edge 0.005 and 0.72 at edge 0.01. Their low D51.2 and "both" pass rates are D51.2 working correctly, not bad luck. So B's line "a model with a true edge of 0.01 passes both parts only 14% to 24%" does not hold for an honest model. D51.1 alone (24%, 52%, 68% at 700, 2,000, 2,624 games) is still valid: D51.1 barely depends on calibration.
- **Fix (B):** add the realistic main case, a **calibrated partial-information model**: signal = logit(truth) + noise; model = the calibrated map of the signal (a logistic fit of y on the signal on one large independent sample, e.g. 400,000 games, fixed seed); noise solved so that model's true edge hits 0.005 and 0.01. Its true slope is 1 by construction (Manager check: 1.000). Keep the current case, relabelled "edge + noise, overconfident (true slope 0.58 / 0.72)". Print the true slope (from a large sample) for every Q1 model. Plot the calibrated case as the main power curve. Rerun once, same seed.
- Q3 is accepted as an upper bound: independent noise makes candidates far less alike than the real rungs and fixes. The report says so.

**D67 — 2026-12-08 — V6-C done. B's fix accepted; report section 13 written.**
- B's calibrated partial-information case checked: true slopes 0.99 and 1.00; the old cells unchanged (same seeds); Q2 and Q3 unchanged. New main power (both parts), n = 700 / 2,000 / 2,624: edge 0.005: 1% / 44% / 58%; edge 0.01: 24% / 77% / 85%; perfect (0.017): 52% / 89% / 93%.
- The Intern's added test checked the truth model, not the calibrated one as asked. **Manager's tiny fix:** added `test_calibrated_partial_information_model_true_slope_about_one` to `tests/test_sim_study.py` (5 pass, 3 seconds). Logged here.
- Report section 13 written from `reports/sim_study.md`. Takeaways recorded for later decisions (information only, no V5 rule changed): a perfect model's ceiling here is 0.017; about 2,000 live games give a real 0.01 edge about a 3-in-4 chance to pass D51; the slope band alone is weak; the V4 and V5 selection gains were within selection luck.

**D68 — 2026-12-08 — V6-A design agreed (market benchmark and paper trading). Source: The Odds API, free plan.**
- Sources checked: the Mendeley "closing odds" dataset is dropped (no files listed, NHL coverage unclear, its code repo returns 404, license text conflicts). The Odds API cannot be reached from the user's network (connection reset), so the user read its terms (updated 31 August 2026) and pasted them. They allow storing data indefinitely, research and analytical dashboards, and publishing values we derive. They forbid redistributing raw data, including downloadable files meant as a raw-data source. Attribution is not required; we give it anyway.
- **Betting odds are never model input** (unchanged rule). They are a benchmark only, like MoneyPuck. A test checks that no model code reads a market file.
- **Recording (Engineer A):** a morning snapshot in the 13:00 UTC job (the price when our model predicts), and a second workflow at :45 past each hour from 16:45 to 02:45 UTC; a game's "close" is its last snapshot before puck drop. About 12 calls a day, under the free 500 credits a month (to be confirmed from the usage counter on the first call). Public file `live/market.csv`: per game per snapshot, the market's no-vig home-win probability (median across bookmakers, each bookmaker's margin removed), number of books, snapshot time, minutes before puck drop. Raw responses only as a private 90-day job artifact, never committed. A failed odds step never blocks the model's predictions.
- **Rules fixed now, before any odds are seen (Engineer B):** model vs market log loss with a paired bootstrap (2,000 resamples, seed 42); closing line value = share of games where the no-vig price moved toward the model between the morning snapshot and the close, plus the mean move; paper trading with fake money only: one bet per game at most, at the morning snapshot's MEDIAN-book price (no line shopping), only when model expected return is above 3%, stake = quarter Kelly capped at 2% of the bankroll, starting bankroll 100 units; report profit, return on stakes, maximum drawdown and a per-bet Sharpe-style ratio. These rules do not change after results are seen. Graded games: from the first day the market file has a morning snapshot to the end of 2027-28, alongside (not part of) the V5 grade.
- **User's part:** sign up for the free plan and store the key as the repository secret `ODDS_API_KEY`. The key is never in code, logs or chat.
- **First step:** a one-off manual test from GitHub's servers (reachability and real credit cost). If unreachable, stop and look for another source.

**D69 — 2026-12-08 — V6-A2 code reviewed. Raw odds are never uploaded anywhere (corrects D68).**
- The user stored `ODDS_API_KEY` (GitHub lists it, 16:25 UTC). A's fetch code accepted for a first test: key only from the environment, never printed (tested); derived rows only; unmatched events listed, not guessed; 7 tests, 187 pass. Field names are checked against the docs only; the first real run is the check.
- **Correction to D68:** on a public repository, workflow artifacts can be downloaded by other GitHub users, so a "private 90-day artifact" is not private and could count as redistributing raw data. Decision: **no raw odds are kept anywhere**; only the derived `live/market.csv` is stored. Manager's tiny fix: removed the artifact upload from `odds_test.yml`; added `odds_raw/` to `.gitignore`. The test run is judged by its printed counts (events, matched games, credit cost).
- For B (V6-A3): the morning snapshot of a game = its LAST `morning` row before puck drop; its close = its last row of any kind before `start_utc` (A's note, accepted).

**D70 — 2026-12-08 — Odds test from GitHub's servers PASSED. V6-A goes ahead.**
- Run 48106094581 (manual, user OK): GitHub's servers reach The Odds API. Real cost **1 credit per call** (used 1, remaining 499). **13 of 13 events matched to our games**, so A's field names and team table work on a real response. The key shows only as `***` in the log. Nothing was committed or uploaded.
- Budget: 1 morning call plus 11 hourly calls (16:45 to 02:45 UTC) = 12 a day, at most 372 in a 31-day month, under 500. If `remaining` ever falls under 60, the hourly job skips calls until the monthly reset (recorded as gaps, never paid for).
- **Correction (same day, before any build):** D68's paper-trading rule says "the morning snapshot's MEDIAN-book price", but `live/market.csv` held only no-vig probabilities, so there was no price to bet at. `live/market.csv` gets two derived columns, `home_med_price` and `away_med_price` (the median decimal price across counted books per side). Median aggregates are derived values the terms allow; no per-book prices or book names are stored. A brief invented "4.5% margin" stand-in was withdrawn before anyone used it.

**D71 — 2026-12-08 — V6-A2 part 2, V6-A3 and V6-A4 reviewed. Accepted after one Manager fix. Ready to switch market recording on.**
- Checked: the morning odds step in `nightly.yml` has `continue-on-error: true` and runs after predictions; `market_close.yml` runs at :45 from 16 to 02 UTC, commits `live/` only, pulls with rebase and retries the push once; the credit floor (60) skips `pre` calls for the rest of the UTC month and never pays; raw odds are written nowhere by the workflows. B's grader follows D68 and D70 exactly (morning = last `morning` row before puck drop; close = last row before puck drop; Kelly = EV / (price − 1), quarter, capped at 2%; bootstrap 2,000, seed 42). The Intern's guardrails cover columns, append-only, no raw odds, model code never touching odds, and the non-blocking odds step.
- **Bug found:** A's writer puts the columns in the order (… n_books, home_med_price, away_med_price, kind); B's grader demanded (… n_books, kind, home_med_price, away_med_price) exactly, so it would have crashed on the first real file. Both test suites passed because each built its own fake file. **Manager's tiny fix:** `market_grade.py` now imports `MARKET_COLS` from `market_fetch.py` (one source of truth) and checks the column set; added `test_grader_reads_a_file_in_the_writer_layout`. 203 pass.
- Known small edge (accepted): if a game-day morning call fails, that game's "morning snapshot" falls back to the previous morning's row; the grader's per-game times make this visible.

**D72 — 2026-12-08 — Market recording is ON. One guardrail bug fixed before it could block the nightly job.**
- Push 35dd5bd (user OK), then a manual `market_close` run (1 credit; used 2, remaining 498): 13 of 13 events matched, bot commit 86021d9 at 18:13 UTC added 13 `pre` rows with 9 books each. The layout matches `market_fetch.MARKET_COLS`.
- **Bug (Intern's V6-A4 guardrail):** it banned any column containing "book", which also matches the allowed `n_books`. It never fired before because `live/market.csv` did not exist. The nightly job runs the guardrails before committing, so the 2026-12-09 13:00 run would have failed and that day's predictions would not have been committed. **Manager's tiny fix:** removed the redundant line; the exact-header check above it already rules out per-book columns. Guardrails 9 pass; full suite passes.
- Lesson logged for the team: a guardrail must be run against the real file before go-live, not only skipped when the file is absent.

**D73 — 2026-12-08 — V6-B design agreed: three shadow models, promotion rule fixed now (all choices A).**
- **Challengers, fitted ONCE before any live result and frozen in `live/shadow/`:** (1) **recal**: the main V5 recipe plus a fixed logistic recalibration (intercept and slope on logit p) fitted on the main recipe's 2025-26 walk-forward predictions against 2025-26 outcomes; (2) **more**: the main recipe with its two xG coefficients fitted on 2024-25 + 2025-26 games, same intercept as V5 (logit 0.5423); (3) **elo**: V4 frozen settings (K 16, home 20, season reversion 0.4), ratings run through every game to the end of 2025-26, saved, then updated each night from `live/results.csv`.
- **Running:** in the nightly job after the main prediction, today's games only (D62 timing), appended to `live/shadow_predictions.csv` (game_id, model, p_home, made_at_utc). `continue-on-error`: a shadow failure never blocks the main predictions. V5 files (`live/predictions.csv`, `live/model_2026.json`) are never touched. One refit in September 2027 with the same recipes (recal map refitted on the main recipe's 2026-27 predictions; more on 2025-26 + 2026-27; elo carries on).
- **Promotion rule (fixed now):** at the end of 2027-28, on every live game with both predictions, each challenger vs the main model in a paired bootstrap (2,000 resamples, seed 42). A challenger wins only if (1) its log loss is lower with the **98.33% range** (Bonferroni for 3 challengers: 1 − 0.05/3) of (main − challenger) entirely above 0, AND (2) its calibration slope is in [0.8, 1.2]. A winner is the starting point for Version 7; nothing is swapped before then. Shadows are also scored against the market by `market_grade.py`, information only.
- Graded window: from the first morning with shadow predictions to the end of 2027-28.

**D74 — 2026-12-08 — V6-B1 and V6-B2 reviewed and accepted. Shadow models FROZEN.**
- Checked: 218 pass. Frozen files (fitted once, commit d91fca5): recal a = −0.12657, b = 0.80372 (fitted on the main recipe's 2025-26 walk-forward predictions; b matches that recipe's own 2025-26 slope 0.804); more: coefficients +0.98198 / −0.97847 on 2024-25 + 2025-26, intercept 0.16961 (= V5); elo: V4 settings, ratings after 2025-26 with the 2026-27 reversion applied nightly. Replay tests reproduce the walk-forward and `pred_elo.parquet` to 1e-9 or better. `game_elo.run_elo` change is additive; V4 numbers still reproduce.
- Nightly order: main prediction → shadows (`continue-on-error`) → morning odds (`continue-on-error`) → guardrails → commit. **D72 lesson applied:** the Manager ran the shadow script on a scratch copy of the real `live/` (9 rows for 2026-12-09) and ran the shadow guardrails against that real file: they pass.
- Accepted risk: the "made before start" shadow guardrail needs every shadow game in `predictions.csv` or `schedule.csv`; shadows only predict games the main model also predicts that morning, so this holds. If it ever fails, it blocks the commit and the job emails the user.
- B's note recorded: recal will almost always look better on slope (it is the main model squeezed by 0.80); its promotion still needs a log-loss win with the 98.33% range, which the simulation study says is hard at about 2,000 games.

**D75 — 2026-12-08 — Live dashboard design agreed (all choices A).**
- A public page on GitHub Pages, rebuilt and deployed by the nightly job as its LAST step with `continue-on-error` (it can never block predictions). Built by `src/dashboard.py` into `site/` (not committed; deployed with the Pages actions). Static matplotlib charts and one HTML page; it reuses the existing graders (`live_grade.py`, `market_grade.py`, `shadow_grade.py`); no new maths.
- Content: a PROGRESS ONLY header (graded once at the end of 2027-28), the number of graded games and the simulation study's pass chance at that size; today's games (main, three shadows, market); (1) running log loss of main, always-home baseline and the market close, with the 95% range of the gap; (2) calibration buckets with error bars, slope with its range, the 0.8 to 1.2 band; (3) paper-trading bankroll with drawdowns and bet count; (4) closing line value share over time against 50%; (5) each shadow's gap vs main with the 98.33% range; health (last run, games predicted, gaps, odds credits left); footer crediting The Odds API, "fake money only, no real bets", links to the repo and report.
- **Every chart shows its uncertainty and has an honest "not enough games yet" state.** The page never shows a pass or fail before the end of 2027-28.
- User's part: Settings → Pages → Source "GitHub Actions", when asked.

**D76 — 2026-12-08 — Dashboard accepted (D-B1, D-I1). User turned Pages on (D-U1).**
- Manager review: full suite 229 passed, 2 skipped. Page built from the real `live/` in 0.5 s with no failed section; every chart shows "Not enough games yet" at 0 graded games; PROGRESS ONLY banner and the D67 sim table are present; no script, no external files, no pass or fail words. B's grader edits are additive only (`paper_trade` also returns the bankroll path; `shadow_grade.joined`) and the numbers did not change.
- Nightly: build, upload-pages-artifact@v4 and deploy-pages@v4 come after the commit-and-push of `live/`, each with `continue-on-error`. Job has `pages: write`, `id-token: write`, environment `github-pages`.
- Known limits: the page refreshes once a day (13:00 UTC), so the market rows added during the day show up the next morning. If the `live/` push fails, the page steps do not run that day (the predictions matter more). The market column on the page is the derived no-vig probability, which is already public in `live/market.csv` (D69 is kept).
- Scheduled market_close runs started (first one 19:50 UTC Dec 8).

**D77 — 2026-12-08 — Manager tiny fix: Pages deploy moved to its own job.**
- First live run (48164556731): the upload worked, but deploy-pages in the same job looked for the artifact 0.5 s later and found none. continue-on-error hid it: the run was green and the page was a 404.
- Fix, following GitHub's Pages docs: the `nightly` job builds and uploads (still continue-on-error); a new `pages` job (`needs: nightly`, environment `github-pages`) deploys. A deploy failure now shows red on the run and still cannot touch the predictions, which are already pushed.
- Side effect of today's two hand runs: each also wrote a 'morning' market row (2 extra credits). The grader uses a game's LAST morning row (D68), so the 13 games of Dec 8 get a later "morning" price than the model's 13:41 run, which makes their CLV and paper bets a little too kind or unkind. That is 13 of about 2,600 games; the rule stays as frozen. Lesson: hand runs of nightly after the morning are for emergencies only.

**D78 — 2026-12-08 — "Take it further": groups A, C, E, F, G, H, I, J, K, L, O of the 100-idea list, in four waves (user chose A).**
- Dropped by the user: B (new model methods), D (goalie-specific), M (automation and alerts), N (other sports).
- Wave 1: F season simulator, H market study, I risk lab, J honesty. Wave 2: L dashboard upgrades, K monitoring and ops. Wave 3: A features (fixed menu, written down first), C bet types, E in-game, G player value. Wave 4: O career and sharing. Each wave is designed and OK'd before code.
- Standing limits for every wave: the V5 model and the shadows stay frozen to the end of 2027-28 (D61, D73); new features are research and future challengers only. Odds are never model input. No paid data. No raw odds or book names stored (D69, D70). Odds credits: at most 500 a month, about 372 already planned.

**D79 — 2026-12-08 — Wave 1 design agreed (user chose A). Pre-registered before any of these numbers are seen.**
- **F. Season simulator (30–34):** `src/season_sim.py` reads tonight's V5 state (ratings, model_2026.json), the current standings and the remaining schedule (NHL API), and plays out the season 100,000 times (seed 42). Game win probability = the frozen V5 recipe applied with today's ratings (shortcut: the ratings are not updated inside a simulated season; the ranges will be a little too narrow, which is noted on the page). Chance of overtime = the share of 2021-22 to 2025-26 regular-season games that went past regulation; the loser gets a point. Playoffs: top 3 per division plus 2 wild cards per conference; ties broken by regulation wins, then at random (shortcut, labelled). Lottery: the NHL's current draft-lottery rules, checked by A against the official NHL source and cited. Output: `live/season_sim.csv` (date, team, playoff, presidents, division, lottery_win_pick1), nightly, continue-on-error. It never touches the prediction files.
- **H. Market study (43–52):** 43 line movement and 44 steam (a no-vig move of at least 0.03 between two snapshots in a row of the same game) and 48 market-implied ratings (Bradley-Terry fit on close no-vig probabilities, with home advantage) come from snapshots already recorded. `market.csv` gets three derived columns: `med_margin` (median bookmaker overround) and `home_best_price` and `away_best_price` (the best price across counted books per side). No book names, no per-book rows. Paper trading stays on the median price (D68); a best-price version is shown as a second, labelled line. 45 folds into CLV. **46 is parked** (it needs book names, which D70 rules out).
- **Bias tests, graded ONCE at the end of 2027-28 on every game with a close from 2026-12-08 (p = the close no-vig home probability, y = home win; paired bootstrap 2,000 resamples, seed 42; Bonferroni for 3 tests, so 98.33% ranges):**
  - 50 Longshot bias: fit y ~ a + b·logit(p). Bias found only if the 98.33% range of b excludes 1 (b > 1 means favourites are underpriced).
  - 51 Home underdog: games with p < 0.5. Bias found only if the range of mean(y − p) is entirely above 0.
  - 52 Leafs tax: Toronto games, with y and p from Toronto's side. Tax found only if the range of mean(y − p) is entirely below 0. Low power (about 150 games) is said up front.
  - Any 2026-27 numbers are PROGRESS ONLY.
- **I. Risk lab (53–58, 60, 61):** CLV becomes the headline number of the market section. Kelly fractions (1/8, 1/4, 1/2, full), 10,000 bankroll paths, risk of ruin (bankroll below 50 from 100) and a sizing grid (flat 1%, quarter Kelly, capped Kelly) run on SIMULATED games: true probabilities from D66's calibrated-edge setup (edges 0.005 and 0.01) and prices from the recorded market rows once there are at least 300; until then, the D67 market-free setup. Day-level simultaneous Kelly (58) and the Sharpe with its bootstrap range (60). The deflated Sharpe (61, Bailey and López de Prado 2014) counts its number of trials from `docs/TRIES.md`.
- **J. Honesty (62–66, 84, 85):** `docs/TRIES.md` lists every model and test tried since the MVP, fails included. A Rules page on the site copies D51, D58, D68, D73 and D79. Each night, an OpenTimestamps stamp of `live/predictions.csv` (free; no personal data sent; only a file hash), with the `.ots` file committed under `live/stamps/`, continue-on-error. Brier decomposition (calibration, resolution, uncertainty) in the graders. 85 = the existing elo shadow, shown as the "beat Elo" bar. 84 only if A finds a free public game-forecast source whose terms allow use as a benchmark; otherwise parked.

**D80 — 2026-12-08 — Wave 1 first batch accepted: W1-A1, W1-A2, W1-A3 (report), W1-B3, W1-I1.**
- Manager checks: full suite 253 pass. The `market.csv` upgrade run on a copy of the real file gives 52 rows x 12 columns, the grader loads it, and the real `live/` is untouched. No live, shadow, market or dashboard code assumes 82 games.
- **Fact: 2026-27 is an 84-game season** (A's check: every team's games played + games left = 84; 1,344 games). The season sim and any future code must use `season_data.GAMES_PER_TEAM`, never 82. The V5 test window is defined by dates (D58), so it is unaffected.
- Lottery rules are from the official NHL 2026 Draft Lottery guide (URL and date in `season_data.py`). The second-draw rule is A's labelled reading (the guide prints only the pick-1 table). Accepted as a shortcut.
- Overtime share 0.2224 (2021-22 to 2025-26), stored in `live/season_constants.json` (small; allowed under D58's live/ rule).
- Risk lab accepted with B's assumptions on record: simulated market edge 0.012 and overround 4.5% until 300 real rows exist; bet rate unrealistically high (about 55% of games) because model and market are independent in the simulation. Information only, never a plan. Worth knowing: under these assumptions the D68 paper rule (capped quarter Kelly) ruins 21% of seasons at edge 0.01, flat 1% only 4%. D68 is not changed.
- TRIES ledger: 428 trials (grid cells counted). The Intern's open checks (LightGBM grid only in B's status; grid winners not in D entries) are noted; no change to results.
- 84 (public-model benchmark): no free source with clear terms (MoneyPuck needs approval by email). **User chose to park it.** The market and the elo shadow remain the benchmarks.

**D81 — 2026-12-09 — Wave 1 complete: W1-B1, W1-B2, W1-I2, W1-I3 accepted.**
- Manager checks: full suite 285 pass, 3 skip (pinned requirements install clean). Season sim run on a copy of the real `live/` (20,000 seasons): 32 rows, totals exactly 16 / 1 / 4 / 1. Page built from that copy: no failed section; the only "pass"/"fail" words are in the PROGRESS ONLY banner, the sim-study sentence and the Rules page.
- Accepted choices: B's `FINAL_DATE` 2028-05-01 for the bias tests (fixed now, before any final run); line movement starts at our first snapshot (we have no opening line). B found and fixed a bug from W1-A2 (`market_grade.load` blanked the new columns even in an upgraded file); regression test added. The Intern changed three exact counts in B's dashboard test because of the new beat-Elo note (accepted).
- The new nightly steps (season sim, stamp) are continue-on-error, but their files are checked by the blocking guardrail step. Accepted, because each writes in one move after its own checks (the sim asserts its totals before appending; the stamp file is moved in whole). Watch the first run.
- Known limits: the guardrail's 1e-6 total check relies on 100,000 seasons (every chance is then a multiple of 0.00001, so 5-decimal rounding is exact); do not change `--n` in the nightly. OpenTimestamps stamps stay "pending" until `ots upgrade` is run: an upgrade step goes into Wave 2 (K). The page shows 99.999% as "100.0%" (cosmetic).

**D82 — 2026-12-09 — Wave 2 design agreed (user chose A: Plotly, self-hosted).**
- **Replaces D75's "no JavaScript":** charts may use Plotly, with `plotly.min.js` copied into `site/` from the pinned Python package (no CDN, no outside scripts, fonts or trackers). Every chart still shows its range and its "not enough games yet" state, and the page still never shows a pass or fail before the end of 2027-28.
- **L:** 76 team pages (32); 77 game pages (one per predicted game); 78 "why this pick" = the exact split of the V5 logit into intercept + home-rating term + away-rating term; 79 Leafs page (Toronto page plus playoff odds, Leafs-tax progress, goalie form only if the live shot data keeps the goalie); 80 phone layout and 81 dark mode (CSS, follows the device setting); 82 Atom feed of each day's picks; 83 JSON API: our predictions, shadows, season odds and the no-vig market probability only. **No prices of any kind in the API** (D69).
- **K:** 67 monthly calibration chart and 68 a banner when a month's slope is outside 0.8 to 1.2 (information only, never retrains); 69 drift watchdog (shots per game, goal rate, rating spread vs their 2021-22 to 2025-26 ranges); 70 NHL API retries with waits plus results backfill (predictions are never backfilled); nightly `ots upgrade` of pending stamps; 92 Dockerfile plus a GitHub test check on pushes that touch code (not the bot's `live/` commits); 93 a checksum list of `data/` files kept in git (no DVC); 94 append-only `reports/runs.csv` written by the training scripts (settings, score, commit; no MLflow).
- Unchanged: V5 and the shadows frozen; odds never model input; nothing new blocks the predictions.

**D83 — 2026-12-09 — Wave 2 reviewed: W2-A1, A2, A3, W2-B1, W2-I1 accepted; W2-I2 accepted with one follow-up.**
- Manager checks: full suite 330 pass, 4 skip. Site built from a copy of the real `live/` in 1.5 s: index, 32 team pages, 10 game pages, Leafs page, feed, API. All 44 script tags load our own `plotly.min.js`; no CDN. `api/market.json` holds only game_id, snapshot_utc, kind, home_nv_prob (D69, D82 kept). The Intern's hand-typed `ABBR` map checked against the NHL standings: 32 of 32 match.
- `live_update.py` (live path) reviewed line by line: it now scans the whole season's schedule each run and appends only missing games; failed downloads are skipped and retried; predictions are never backfilled; written rows never change. New file `live/game_shots.csv` (team shots and goals per game). The first nightly after the push re-downloads about 500 games for it (about 2 to 3 minutes). Accepted.
- Accepted choices: B's `why_pick` check is against the unrounded probability (the file stores 6 decimals); monthly banner uses `range_outside_band` (the whole 95% range outside 0.8 to 1.2), not the point slope; drift "watch" = 3 of the last 7 judged days outside the range on the same side, rules fixed before any live data; rating-spread range covers 2023-24 to 2025-26 only (honest xG, D53). `docs/data_manifest.txt` (6,581 files) stays in docs/.
- Not checked: the Docker image was never built (no Docker here); the Plotly charts were checked as markup, not by eye.
- **Follow-up W2-I3 (Intern):** the drift panel still shows "not switched on yet"; wire it to `drift_flags.drift_flags()` (B's part 3 is done). Honest "no data yet" until `live/game_shots.csv` exists.

**D84 — 2026-12-09 — Live goalie file approved (user chose A).**
- `live/goalie_games.csv`: game_id, game_date, season, team_id (defending team), goalie_id, shots_against, goals_against, xg_against; one row per goalie per team-game; append-only; same backfill as W2-A1. It feeds only the goalie and Leafs pages (live goals saved above expected, shrunk as in the goalie evaluator). **Goalie id is never a model feature**: a guardrail checks that no model or prediction code reads this file.

**D85 — 2026-12-09 — W2-A4 (live goalie file) and W2-I3 (drift panel) accepted.**
- Manager checks: full suite 337 pass, 7 skip. `live_update.py` diff read: the goalie rows come from the shots already parsed, append-only, part of the same backfill check. A's real-data run on a copy: 1,038 rows, 493 games, 81 goalies; shots, goals and xG tie out to the team files; a second run adds 0 rows. Guardrails include "no model or prediction code mentions goalie_games" (D84, goalie id never a feature).
- Known edge: a game whose every shot lacks a goalie id would never enter the goalie file and would be re-downloaded each night (none seen in about 1,000 team-games; harmless, logged by a WARNING).
- Goalie names are not in `live/`; the Leafs page needs a name source (NHL player endpoint, to be checked on a real response by the Intern in W2-I4).
- Risk on record: `live_update.py` runs before the predictor, so a crash there would cost a day of predictions. Mitigated by the retries, the skip-and-retry of failed games, and A's full real-data backfill run on a copy.
- Pushed 2b6eedf (user OK). First GitHub test check (run 48228217791): 328 pass, 16 skip (data-only tests skip on GitHub, as expected).

**D86 — 2026-12-09 — W2-I4 accepted. Wave 2 complete.**
- Manager checks: full suite 346 pass, 7 skip. **Real-data run (D72 lesson):** `live_update.run` on a scratch copy of `live/` with the real NHL API: 9 new games, 988 shot rows, 1,040 goalie rows, 0 failed downloads. Site built from that copy with no failed section. Leafs page: two Toronto goalies (427 and 468 shots), shrunk goals saved above expected near 0 with 95% ranges of about ±4, both "not ranked yet" (D26's 500-shot floor). Drift panel: all three numbers within range, no watch.
- Accepted shortcut: the goalie variance uses each goalie's average xG per shot (the file keeps no per-shot probabilities); it slightly overstates the variance, so the ranges are a little wide, never too narrow. Names come from the NHL player endpoint through `nhl_api` (2 tries, falls back to the id).
- Cosmetic, noted: the table shows both "goals saved above expected" and "above the average goalie". They differ because the average goalie this season allows more goals than xG expects. Both are labelled.

**D87 — 2026-12-09 — First scheduled nightly with Waves 1 and 2: all steps passed.**
- Run 48329638464: every step succeeded and Pages deployed. Results for Dec 8 added (10 games); backfill wrote 990 shot-count and 1,043 goalie rows; 3 main and 9 shadow predictions for Dec 9 (the schedule has 3 games that day); season sim 32 rows; first stamp written (pending, as expected); morning odds 3 of 3 matched (credits used 12, remaining 488); `market.csv` upgraded to 12 columns, new columns filled from the first new row; guardrails 20 pass, 2 skip. Site live, including `leafs.html`.
- **Finding: GitHub started the 13:00 UTC schedule at 14:54 (about 2 hours late).** Hourly odds runs were also late (the 02:45 slot ran at 04:00). The predictor only predicts games not yet started, so a long delay on a day with an early game (about 17:00 UTC on weekends) could cost that game's prediction. Raised with the user.

**D88 — 2026-12-09 — Nightly moved from 13:00 to 10:00 UTC (user chose A).**
- Reason: D87 (GitHub started the 13:00 schedule about 2 hours late). 10:00 UTC is 05:00 in New York: the same calendar day there, so "today's games" (D62) is unchanged; every game from the night before is final; about 7 hours of buffer before the earliest weekend puck drop. The morning odds snapshot moves with it and is still "the price when the model predicts" (D68). Rows already written keep their times; nothing in the frozen model changes.

**D89 — 2026-12-09 — Eastern time for people, UTC for files (user's request).**
- Everything a person reads (chat, the dashboard, team, game and Leafs pages, the feed) shows times in Eastern (America/New_York, daylight saving handled by the time-zone library), labelled "ET". Stored files, cron lines and the JSON API stay UTC (append-only files cannot be rewritten; GitHub schedules are UTC; the API keeps one unambiguous time).

**D90 — 2026-12-09 — Wave 3 design agreed (user chose A). Test rules fixed before any result is seen.**
- **3a. Feature menu (fixed, 8 items; a 9th only if added BEFORE any run):** (1) rest days and back-to-backs; (2) games in the last 7 days; (3) travel distance and time zones crossed since the last game; (4) special-teams xG (power play for, penalty kill against); (5) score-adjusted xG ratings; (6) per-arena home advantage, shrunk toward the league value (altitude is read from it, not tested alone); (7) opponent-adjusted ratings; (8) team goalie form = the likely starter's shrunk goals saved above expected (a rating; goalie id is never a feature). Possible (9) referee crew, only if A shows the crew is published BEFORE puck drop and B adds it to the spec before any run.
- **Procedure:** B first posts the exact formula and settings of every feature (windows, shrinkage, how the "likely starter" is picked, using only earlier events). The Manager freezes that spec in its own D entry. Only then is the test run, ONCE.
- **Test:** each feature is added alone to the V5 recipe (xG logistic, W 40, K 20, ratings reset each season, coefficients fitted on the single prior season, intercept fixed at the logit of the two prior seasons' home-win rate; feature 6 replaces the fixed intercept with shrunk per-arena values fitted on prior seasons only). Walk-forward on 2024-25 (fitted on 2023-24) and 2025-26 (fitted on 2024-25), the honest-xG seasons (D59). A feature is KEPT only if (a) the paired bootstrap (2,000 resamples, seed 42) of per-game log loss (V5 minus V5+feature), pooled over both seasons, has a **99.375% range entirely above 0** (Bonferroni for 8; 99.44% if a 9th is added), and (b) V5+feature's calibration slope is in 0.8 to 1.2. All results go into `docs/TRIES.md`, kept or not.
- **v7cand:** V5 plus every kept feature, fitted by the same recipe on 2025-26, frozen, and run live as a shadow from its freeze day (refit in September 2027 with the same recipe, as the other shadows). Graded ONCE at the end of 2027-28 on games from its freeze day: it wins only if the **99% range** of (main minus v7cand) log loss is entirely above 0 AND its slope is in 0.8 to 1.2. Said openly: this adds a fourth challenger to D73's three, so the chance of a false promotion across all four is at most about 6%, not 5%. D73's own rule is not changed. If no feature is kept, there is no v7cand, and that result is logged.
- **3b. Bet types:** one Poisson engine (team scoring rates from the xG ratings) gives moneyline, puck line and totals; research only, never replaces V5. Totals odds: once a day at the morning run only, in a NEW file `live/market_totals.csv` (game_id, snapshot_utc, start_utc, line, over_nv_prob, n_books, over_med_price, under_med_price; derived only, the line most books share; no book names; D69 kept). About 31 more credits a month (about 403 of 500); the credit floor (60) still applies. OT and shootout model (chance of OT, then who wins). Player props (shots, saves, goal scorer): calibration against outcomes only; no prop odds (not on the free plan). The totals engine vs the market's no-vig over probability: information only at the end of 2027-28, no promotion.
- **3c. In-game:** win chance by score, period and time left from 2021-22 to 2025-26 play-by-play; a post-game win-chance chart on each game page (needs a small live file of goal times, written by `live_update`); goalie-pull optimizer from real empty-net goal rates, as a table and chart.
- **3d. Player value:** on-ice xG for and against per player, only if A confirms the NHL shift data is free and usable.
- **Parked:** 8 injuries, 9 line chemistry (revisit with 35), 59 parlays, 86 AHL call-ups.

**D91 — 2026-12-09 — Wave 3 feature spec FROZEN. W3-A1, A2, A3, W3-B1, W3-B3 and T-I1 accepted.**
- **Frozen:** `docs/w3-feature-spec.md` as committed in 286457a (SHA-256 starts 14f8e2c750160a50). Eight features, settings as written (rest cap 3; 7-day load; travel cap 4,000 km and UTC-offset zones; special teams on the V5 smoother; score states -2..+2 with prior-season weights; arena shrinkage M = 400; opponent adjustment by the opponent's plain V5 rating; goalie form K = 3,000 pseudo-shots with the "most starts in the last 10, back-to-back swap" rule). Range 99.375% (8 features). Any later change is a new try and a new freeze.
- **Added at freeze (a check, not a feature):** before any feature result is printed, the base model in the test code must reproduce the V5 two-season walk-forward numbers (pooled log loss and slope from `v5_walkforward.py`) exactly; if not, stop and report.
- **Referee crew (feature 9) is OUT:** A found the crew is empty in the NHL feed 8.6 hours before puck drop, and we predict about 14 hours before (D88). No probe is built.
- **Accepted (information only, no promotion):** B's Poisson engine (moneyline log loss 0.6762 vs V5 0.6772, gap range -0.0014 to +0.0033; slope 1.10 vs V5 0.79; OT model no better than a constant; totals tails off), and the props lab (skater shots and goals clearly beat a constant; goalie saves mixed; no ice time). These are tries for `docs/TRIES.md`. Worth noting for later: the engine is better calibrated than V5; it is NOT a challenger now (adding one would be a new pre-registered decision).
- A: arena table (Wikipedia list plus each arena's coordinates, Open-Meteo elevation; second-source check not done), totals at the morning call only (real credit cost to be read on the first run; any failure writes nothing and never blocks), `live/game_goals.csv` (real backfill on a copy: 3,118 goals, ties out to every final score), in-game tables in `data/processed/`. `parse_shots.parse_goals` is a new function; `parse_game` is unchanged, so the shots table and the frozen shot model are untouched.
- Intern T-I1: times for people in ET.
- Full suite 392 pass, 1 skip.
- **Open for the user:** A found `Content-Signal: search=yes, ai-train=no, use=reference` in the robots.txt of the NHL API hosts (applies to the play-by-play the project has used since the MVP, and to the shift data that player value would need).

**D92 — 2026-12-09 — NHL API content signal: keep current use, no shift data (user chose A).**
- Checked by the Manager: both `api-web.nhle.com` and `api.nhle.com` robots.txt carry `Content-Signal: search=yes,ai-train=no,use=reference` for all user agents, no `Disallow` for the API paths. The project keeps its current use (play-by-play, schedule, standings for statistical models, non-commercial), and the ambiguity is written into the report's limits (section 7). **Not widened:** no bulk shift-chart download; 35 player value is parked with 86 and 9. W3-B5 is cancelled.

**D93 — 2026-12-09 — Manager tiny fix: a guardrail would have blocked tomorrow's predictions (D72 again).**
- `test_no_odds_in_live_code_or_csv_headers` fails any `live/*.csv` with a column named `line`. A's new `live/market_totals.csv` (D90) has exactly that column. The first morning run after the push would have written the file, failed the blocking guardrail step and lost that day's predictions. Proved on the real test file: old guardrail 1 failed; fixed guardrail 23 pass.
- Fix: that check skips `market_totals.csv` only; a new exact-header guardrail for it (D90 columns) is added. A's real-data run did not catch it because no key exists locally, so the totals file was never written. Lesson for the team: when a step cannot run locally, write a sample of its output and run the guardrails on that.

**D94 — 2026-12-09 — Feature test done: NO feature kept, NO v7cand. W3-B2, W3-B4, W3-I1 accepted.**
- Checked: `docs/w3-feature-spec.md` is unchanged since the freeze (286457a). The base reproduced the V5 walk-forward bit for bit (log loss 0.67724, slope 0.795) before any feature score was printed. The test ran once (`reports/feature_test_done.txt` guard). Every 99.375% range includes 0; the largest point gains were rest (+0.0023) and load (+0.0018). Result logged in TRIES (now 446 trials). Per D90 there is no v7cand and no new shadow.
- Data mapping by B, accepted with its limit: Arizona (team 53, to 2023-24) mapped to Mullett Arena with coordinates typed without a cited source; Utah 2024-25 (team 59) to the Delta Center. Only features 3 and 6 used them, and neither was near the bar.
- W3-B4: win curve = Poisson by minute (rule fixed before scoring; 2025-26 log loss 0.5175, slope 0.97). Post-game chart function ready for `live/game_goals.csv`. **Goalie-pull optimizer FAILED its own reality check** (trailing by 1 at minute 50: real 31.8% tied or ahead at the end of regulation vs the model's 20.7% to 24.9%). Decision: the site shows the win curves and post-game charts; the pull optimizer appears only as a short "tried, failed its reality check" note with a link to `reports/ingame.md`, never as a chart or advice.
- W3-I1: `live/game_goals.csv` guardrails. Manager ran them on a real goal file built with the real NHL API on a scratch copy (3,118 goals): 26 pass, 2 skip.

**D95 — 2026-12-09 — W3-I2 accepted. Gap found by the Intern: the engine's totals must be recorded live.**
- Manager checks: full suite 433 pass, 6 skip; site built from the real `live/` with no failed section; research page shows "None kept", the one-line pull note (no advice), and an honest empty state for totals. Prices never read (allow-list, tested).
- **Gap (Manager's miss in D90):** the end-of-2027-28 comparison of the engine's totals with the market needs the engine's numbers written BEFORE each game, like every other prediction. Nothing writes them. Fix: a nightly step (continue-on-error, after the shadows, BEFORE the odds step) appends to `live/engine_predictions.csv`: game_id, made_at_utc, lambda_home, lambda_away, p_home, p_ot. The two expected-goal numbers fix P(over) for ANY line later, so the engine never reads a betting line (odds are never model input). Engine frozen as fitted on 2025-26 for 2026-27 (refit September 2027 with the same recipe). Information only; no promotion.
- Player value is out (D92); the TASKS line is corrected.

**D96 — 2026-12-09 — W3-B6 and W3-I3 accepted after a Manager tiny fix. Wave 3 complete.**
- B froze the Poisson engine on 2025-26 (`live/engine/engine_2026.json`) and built `engine_predict.py` (today's games, the `live_predict` cut, never reads a market file; matches the walk-forward engine to 1e-9 on a past day). The Intern added the nightly step (after shadows, before odds, continue-on-error), 7 guardrails, and the engine-vs-market totals table at the market's own line (no prices).
- **Bug (third of its kind, after D72 and D93):** the "made before puck drop" engine guardrail looked up start times only in `live/schedule.csv`, which holds upcoming games only. On day 2 yesterday's engine rows would have had "no scheduled game", the blocking guardrail step would have failed, and that day's predictions would not have been committed. The Intern's real-data check covered day 1 only. **Fix:** start times from `predictions.csv` plus `schedule.csv`. Proved on a simulated day-2 file: old check fails, new check passes. Lesson added: test guardrails on day 2, not only day 1.
- The Intern reported briefly running scratch edits in the real repo; Manager checked `git status`: clean apart from the reviewed commits.

**D97 — 2026-12-09 — Wave 4 design agreed (user chose A): sharing.**
- Made in the repo: 98 case study (`docs/case_study.md` plus a site page; first); 96 four posts in `posts/` (1 Leafs goaltending, from `article.md`; 2 an honest xG model; 3 pre-registering a sports model; 4 eight features, zero winners); 97 a notebook that downloads its own small sample from the NHL API (no NHL data is uploaded anywhere, D92); 99 a 15-minute talk (Markdown slides plus PDF); 100 a paper (PDF in the repo); 95 a pip-installable package of the evaluation tools (calibration slope, paired bootstrap, CLV, Kelly and risk of ruin, deflated Sharpe) with tests.
- **The user does every upload** (blog, Kaggle, arXiv, PyPI); nothing is published by the team. Byline: the user's full name; until the user gives it, every file uses the single placeholder `{{AUTHOR}}` (one replace before publishing).
- **Honesty rules:** every number in every write-up traces to a file under `reports/` or `docs/DECISIONS.md` (number audit, Intern); live results always "progress only, graded at the end of 2027-28"; no betting advice; "fake money only" wherever paper trading appears; no raw odds or prices.

**D98 — 2026-12-09 — Wave 4 accepted: case study, posts 1 to 4, paper, talk, notebook, package.**
- Manager checks: full suite 470 pass, 11 skip. The number audit checks that every number in a marked block appears in the file it cites (not only that a marker exists); limit stated in the test (a number can match by coincidence). Scans of all write-ups: no "beat the market", "profitable" or "guarantee" claims; no email addresses; byline `{{AUTHOR}}` in every post, the paper and the talk (the user has not yet given the name).
- Manager's edit to `docs/case_study.md` (mine): one bullet for the live quant layer (market benchmark, fake money only, graded after 2027-28), and a shorter link label to stay under the one-page limit (600 words). Audit passes.
- Not checked by the Manager: every sentence of posts 2 to 4, the paper and the talk (read by the audit and scans only); the notebook's run on the real API (its test may skip without network); the PDFs by eye.
- Publishing stays with the user (D97): blog, Kaggle, arXiv (needs an endorser), PyPI.

**D99 — 2026-12-09 — Byline: Kyle Lai.**
- The user gave the name. Manager's tiny fix: `{{AUTHOR}}` replaced by "Kyle Lai" in posts 1 to 4, `paper/paper.md` and `talk/talk.md`; `tests/test_w4_b1.py` now checks the name; `paper.pdf` and `talk.pdf` rebuilt with the same commands as W4-B1 and W4-I2. Full suite 470 pass.
- Old entries and status files keep the placeholder wording as history. `paper/build_pdf.py --author` still works but is no longer needed.

**D100 — 2026-12-09 — Second 100 ideas: all approved, six waves.**
- The user asked to build all 100 (accuracy and dashboard list, bold titles). Order picked: A, six waves.
  - Wave 5, test bench: 39-46, 48 (grading), 50-56 (data guards), 97 (shadow plug-in kit), 98 (health page).
  - Wave 6, challengers: 1-16 (inputs), 17-28 (model types). One frozen spec, Bonferroni over every candidate, survivors go live as shadows only.
  - Wave 7, uncertainty: 29-38, 47 (market check for grading only; odds never input).
  - Wave 8, model dashboard: 57-72. After Waves 5-7.
  - Wave 9, hockey dashboard: 73-87. Runs beside Waves 6-7.
  - Wave 10, polish and running: 88-96, 99, 100, and 49 if its source is settled.
- V5 stays frozen to the end of 2027-28 (D58). No challenger replaces it before then.
- Upgrades, not rebuilds: 57, 61, 66, 80, 81, 82.
- Open rulings, asked one at a time before the wave that needs them: 1 (starter GSAx as an input, near the goalie-id rule), 20 (PyMC outside Version 3), 49 (starter source terms), 12 (use the last game's lineup), 28 (no pass data: rush flag only), 30 (conformal coverage is on average; word it so).
- Each wave: Manager design, user OK, handoffs, review, push only with the user's OK.

**D101 — 2026-12-09 — Wrap up: Waves 5 to 10 cancelled.**
- After the honest answer on beating the market (public data, a strong closing line, a 4-5% fee, Wave 3 kept no feature), the user chose to wrap up the project and cancel all new features. D100 is cancelled before any design or code; no tickets were written.
- The 100-idea list stays in this file's history (D100) as possible future work only.
- Still open for the user: the external uploads (D97) and whether the nightly live test keeps running.
- Nightly ruling: keep it running (user, option A). The V5 live test continues untouched to the end of 2027-28. Only failures get attention; hand runs stay emergency-only (D77). Checkpoints kept: April 2027 progress note, September 2027 refit (D61), final verdict after 2027-28.
