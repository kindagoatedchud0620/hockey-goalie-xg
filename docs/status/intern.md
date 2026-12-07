# INTERN status (Haiku)

## DONE
- I1: .gitignore checked. Has `.venv/`, `data/`, `__pycache__/` (plus `*.pyc`, `.pytest_cache/`). Status file made. (Manager has ticked it.)
- I2: README.md skeleton written: title, goal, folder layout, setup, results placeholders, limits placeholder. Added `.DS_Store` to .gitignore (user asked). Commit 54d8792. Manager has NOT ticked I2 yet; waiting for review.
- I3: tests/test_guardrails.py written. 8 tests. Run with `.venv/bin/python -m pytest tests/test_guardrails.py -q`: **8 passed**. Uses only code constants (src/features.py, src/split.py) and the fake fixture. No real data opened. Checks:
  - goalie_id not in FEATURES, and in FORBIDDEN
  - no id-style columns in the feature matrix
  - is_goal, goals, shot_id not in FEATURES
  - no xG or MoneyPuck columns in FEATURES
  - HELD_OUT == 2025, and 2025 not in validation train/calib/test
  - no season in two slices (validation and final recipes)
  - slices run forward in time

## DOING
- Nothing. I6 done. Handed off.

## DONE (I5, run on user's direct request)
- `.venv/bin/python src/check_shots.py`, exit code 0. Output exactly as printed:

```
Rows: 389,191  games: 6,560

Rows and goal rate by season:
  2021: 82,498 rows, goal rate 9.29%  ok
  2022: 81,508 rows, goal rate 9.56%  ok
  2023: 78,994 rows, goal rate 9.65%  ok
  2024: 73,666 rows, goal rate 10.00%  ok
  2025: 72,525 rows, goal rate hidden (held-out)  ok

Goal rate by distance band (closer should score more), seasons 2021-2024:
distance
[0.0, 15.0)     17.94%
[15.0, 30.0)    13.57%
[30.0, 50.0)     6.11%
[50.0, inf)      1.98%

Goal rate, rebound vs not:
  no rebound: 9.02%   rebound: 17.99%

Missing values (share of rows):
  shot_type: 0.02%

Net direction (a wrong net would push goal distances far out):
  median distance: goals 17.7 ft, all shots 32.1 ft

All sanity checks passed.
```
- Note: the 2025 row count (72,525) IS printed by the script. Goal rate for 2025 is hidden. Flagged earlier; user asked for the run anyway.

## DONE (V3-I2): team split guardrails on real output
- Added 2 tests to tests/test_guardrails.py (now 14 tests, all pass: `.venv/bin/python -m pytest tests/test_guardrails.py -q` → 14 passed).
  - `test_team_split_pieces_add_up_on_real_output`: per season, N̄ = mean N over teams, ḡ = league GA / league N (D43). Checks volume + quality + goalie = GA − N̄×ḡ for every row, to 1e-6.
  - `test_team_split_has_32_teams_per_season`: every season has exactly 32 distinct team_id.
  - Both skip with a message if data/processed/team_split.parquet is missing.
- Real file checked: 96 rows, seasons 2023, 2024, 2025, 32 teams each. Largest gap in the sum check: 2.8e-14.
- Note: the file includes 2025 rows by design (D43 covers 2023 to 2025). The test reads them, as the Manager asked for the real output.

## DONE (V3-I1): PyMC pinned and tested
- Python in .venv: 3.14.10. Newest PyMC release: 6.4.0. Installs fine on Python 3.14.
- Dry run first: 6.4.0 changes NO other pinned package (numpy, pandas, scipy, scikit-learn, lightgbm, pyarrow, requests, matplotlib, pytest all unchanged). Only adds PyMC and its own dependencies (pytensor, arviz, numba, etc.).
- Added `pymc==6.4.0` to requirements.txt (only change; file kept alphabetical).
- Installed into .venv. Pins re-checked after install: numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, scikit-learn 1.9.1, lightgbm 4.7.0, pyarrow 26.0.1, requests 2.34.2, matplotlib 3.11.2, pytest 9.2.0. All unchanged.
- Output of import + tiny test model (2 chains, 500 tune, 500 draws, seed 42), exactly as printed:

```
Initializing NUTS using jitter+adapt_diag...
Sequential sampling (2 chains in 1 job)
NUTS: [mu, sigma]
Sampling 2 chains for 500 tune and 500 draw iterations (1_000 + 1_000 draws total) took 0 seconds.
pymc.__version__ = 6.4.0
mu mean = 1.472  (true 1.5)
sigma mean = 0.888  (true 1.0)
divergences = 0
```
- Whole process took about 10.5 s wall time.
- Guardrail tests: 12 passed (MoneyPuck "2025" check is green now after Engineer A's rewording in 92f0a8b).

## DONE (V2-I2) with one FAILING check (now resolved by 92f0a8b)
- Added to tests/test_guardrails.py (now 13 tests; 11 pass, 1 fails):
  - `test_no_moneypuck_feature_names`: no feature has "moneypuck", "xgoal" or "p_moneypuck". PASS.
  - `test_moneypuck_code_never_loads_2025`: for the 3 MoneyPuck files: no `load_FINAL_TEST_ONLY`, and no text "2025". Missing file = pytest.skip. All 3 files exist, so none skipped.
- Result: **FAIL on "2025" text**. The `load_FINAL_TEST_ONLY` check passes for all 3 files.
  - `src/download_moneypuck.py` line 1 (docstring): "...seasons 2022, 2023, 2024 (V2, D39). Never 2025."
  - `src/moneypuck_match.py` line 5 (docstring): "...2025 is never read." Line 56 comment: "# 2021-2024 only: 2025 rows never enter memory" (comment).
  - `src/compare_moneypuck.py`: no "2025".
- I did NOT edit src/ (not mine). Options for Manager:
  (a) Engineer A/B change those comments to not say "2025", or
  (b) I relax the test to ignore comments. Your call. Test stays red until then.

## DONE (V2-I1)
- Added 2 tests to tests/test_guardrails.py (now 10 tests at the time):
  - `test_shooter_skill_code_never_loads_2025`: reads source of src/shooter_skill.py and src/try_shooter_skill.py. Fails if any has `load_FINAL_TEST_ONLY`.
  - `test_shooter_skill_not_in_mvp_features`: `shooter_skill` not in features.FEATURES.
- Result now: **9 passed, 1 FAILED**. The failure is expected: `src/try_shooter_skill.py` does not exist yet (V2-B1 not landed). Test says "missing (V2-B1 not landed yet)". It will go green when B1 lands and has no 2025 loader.
- I did NOT make the missing-file case skip. A skip would pass silently.

## DONE (I7)
- README "How to run" section added under Setup, before Results. Command block copied from "How to reproduce" in reports/report.md by script (verbatim check: True). Added the Manager's one line under it. Handed off.

## DONE (I6)
- README "Results" section filled with the Manager's exact text from docs/status/manager.md (REQUESTS, To INTERN). Checked: block matches README verbatim. Links checked: reports/goalie_ranking.png and reports/report.md exist.

## BLOCKED
- Nothing.
- (Old I6 wait note removed.)
  - Manager note in TASKS.md: "I6 comes after M7, with the exact numbers I give you."
  - M7 (Manager report) is still open. No "final numbers" have been handed to intern.
  - I will not copy numbers from DECISIONS.md or the Manager status. Brief says fill exactly as given.
  - Ready to do I6 once the Manager posts the exact README numbers here or in the status file.
- (Earlier I5 stop is resolved by the user's direct request. Old note: src/check_shots.py prints 2025 row count; commit bd4432c says it should be hidden.)
  - What is wrong: `src/check_shots.py` line ~29, `df.groupby("season")` runs on the full table before any held-out filter. It prints a row count for EVERY season, including 2025. Only the 2025 goal rate is hidden.
  - Commit bd4432c says "hide held-out goal rate, rows per season". So the 2025 row count should be hidden too. The code does not do that.
  - Why I stopped: pasting the output would show held-out (2025) row counts. Brief says never look at 2025, and if something looks wrong, write it here and stop.
  - Fix needed (Engineer A's file, not mine): hide 2025 row count too, or drop 2025 before the per-season table. Then I run I5.
  - Also: the script's header and pooled checks are fine. Only the per-season table is the issue.

## QUESTIONS / NOTES FOR MANAGER
- Plain `python3` has no pytest. Use `.venv/bin/python -m pytest`. Fine to put this in README if you want.
- The brief's file names do not match the repo. Real files: `Team.md` and `Tasks.md` at root (now docs/TEAM.md and docs/TASKS.md, as you moved them). I used the real ones.
- I3 said to ask about a feature list file. `src/features.py` exists, so I did not ask.
- I5 done. check_shots still prints the 2025 row count. Engineer A may want to hide it.
