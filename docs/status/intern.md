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
- Nothing. Waiting on Manager review of I2 and I3.

## BLOCKED
- Nothing.

## QUESTIONS / NOTES FOR MANAGER
- Plain `python3` has no pytest. Use `.venv/bin/python -m pytest`. Fine to put this in README if you want.
- The brief's file names do not match the repo. Real files: `Team.md` and `Tasks.md` at root (now docs/TEAM.md and docs/TASKS.md, as you moved them). I used the real ones.
- I3 said to ask about a feature list file. `src/features.py` exists, so I did not ask.
- I did not touch I5 (check_shots run) yet. It reads data, so I'll wait for your go.
