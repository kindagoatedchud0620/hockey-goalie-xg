# TEAM.md: how the team works

Project: hockey goalie xG. Read CLAUDE.md, docs/hockey-goalie-xg-spec.md and docs/hockey-goalie-xg-plan.md.

The board is docs/TASKS.md. Decisions are docs/DECISIONS.md. Each role has a status file in docs/status/.

## Roles and who owns which files

Only the owner edits a file. Need a change in someone else's file? Write it under "Requests" in your own status file. The Manager routes it.

- MANAGER (Opus): CLAUDE.md, docs/*, TASKS.md, DECISIONS.md, reports/report.md. Reviews everything. Writes no feature code (tiny fixes only, logged).
- ENGINEER A (Sonnet): src/download_games.py, src/inspect_one_game.py, src/parse_shots.py, src/check_shots.py, src/goalie_eval.py, tests/test_data_*.py, tests/test_goalie_*.py
- ENGINEER B (Sonnet): src/features.py, src/split.py, src/train_models.py, src/calibrate.py, src/evaluate.py, tests/test_model_*.py, tests/fixtures/
- INTERN (Haiku): README.md, .gitignore, tests/test_guardrails.py, running scripts and logging their output. Edits requirements.txt only when the Manager says so. Never edits src/.

## Data contracts (do not change without a DECISIONS.md entry)

1. data/processed/shots.parquet. Written by Engineer A. One row per shot on goal. Columns: shot_id, game_id, season, game_date, period, game_seconds, is_goal, shot_type, distance, angle, rebound, secs_since_last_event, last_event_type, shooter_skaters, defender_skaters, score_diff, shooter_is_home, shooting_team_id, defending_team_id, shooter_id, goalie_id.
2. data/processed/predictions.parquet. Written by Engineer B. One row per shot: shot_id, game_id, season, goalie_id, defending_team_id, is_goal, p_logreg, p_boost, p_boost_cal. The held-out season is NOT in this file until the Manager approves the final test.
3. data/processed/goalie_season.parquet. Written by Engineer A. One row per goalie per season: goalie_id, season, team, shots_faced, goals_against, expected_goals_against, gsax_raw, gsax_shrunk, interval_low, interval_high, league_rank.

4. data/processed/predictions_oos.parquet. Written by Engineer B. Honest step-forward predictions for goalie GSAx (DECISIONS D23). One row per shot, seasons 2023 and 2024; 2025 appended only by the final test run. Columns: contract 2's 9 columns + recipe. The goalie evaluator reads only this file.

5. data/processed/games.parquet. Written by Engineer A (D54). One row per regular-season game, 2021 to 2025: game_id, season, game_date, home_id, away_id, home_goals, away_goals, end_type (REG, OT, SO), home_win (OT and SO count). Shootout scores include the winner's extra goal. Read it only through `build_games.load_games_dev()` until the user approves the game-model final test.

season = the starting year (2025 means 2025-26).

## Hard rules (break one = stop and tell the Manager)

- Goalie id is never a model feature.
- Time-based splits only. No random shuffling across seasons.
- Held-out season (2025) is touched once, at the end, only after the Manager records the pass line in DECISIONS.md and the user approves.
- Features use only events before the shot.
- MoneyPuck is a benchmark only, never training input.
- Spend no money. Free tools only.
- New ideas go to the Version 3 list in TASKS.md. Not built now.
- Do not commit data/ or .venv/.

## Working rules

- Start every session by reading: CLAUDE.md, TEAM.md, TASKS.md, your own status file, DECISIONS.md.
- Do only tasks assigned to your role. Take the first unticked one that is not blocked.
- Small steps: write a bit, test it, commit it. Commit only your own files: `git add <your paths>` then `git commit`. If git says a lock file exists, wait 10 seconds and retry.
- After each task update your status file (docs/status/<role>.md): DONE, DOING, BLOCKED, QUESTIONS, REQUESTS. Keep it short.
- Blocked or unsure? Write it in your status file and stop. Do not guess on anything in the hard rules or data contracts.
- Only the Manager asks the user design questions (one at a time). Others may tell the user in one short line that they are blocked and where the details are.
- Talk to the user in simple caveman-style language. Short sentences.
