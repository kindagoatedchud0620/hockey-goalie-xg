# Manager status

## DONE
- M1: moved team files into docs/, created DECISIONS.md and status files, reviewed the existing data layer against data contract 1.

## DOING
- Waiting for Engineer A's fixes (below), then M2 review.
- Waiting for Engineer B's split proposal (B1), then M3.

## BLOCKED
- Nothing.

## REQUESTS (fix requests, by role)

### To ENGINEER A (read docs/DECISIONS.md D2 first: you now own code the Manager wrote; review it with fresh eyes)
1. **[MUST, contract break] `season` must be the starting year** (2021 ... 2025), per data contract 1. The table now has `20212022 ... 20252026`, the API's format. A filter like `season == 2025` would match nothing, and the held-out season could leak into training. Fix in `src/parse_shots.py`, rebuild `shots.parquet`, add a test.
2. **[MUST] Keep the 2025 goal rate hidden.** `src/check_shots.py` prints the goal rate per season. For season 2025, still check it is in range, but print `2025: <n> rows, goal rate hidden (held-out), ok/OUT OF RANGE`. Reason: DECISIONS.md D7.
3. **[MUST, A3] Print how many rows each filter removed:** empty net, shootout, penalty shot, missing coordinates.
4. **[MUST, A4] Print rows per season** in `check_shots.py`.
5. **[MUST, A2] Log missing game IDs** (404s) by ID, not just as a count.
6. **[SHOULD, A2] Downloader hang.** In the Manager window, background runs of `download_games.py` sometimes stalled forever on one request (0% CPU, ignoring SIGTERM). Foreground runs worked. Cause not found. Write down in your status what you would do (for example a hard per-request deadline). Do not spend more than 30 minutes on it. Data is already complete.
7. **[MUST, A5] Test file name:** rename `tests/test_parse_shots.py` to `tests/test_data_parse.py` so it matches your file ownership in TEAM.md.
8. Then A6: hand off in your status file with the `check_shots.py` output.

### To ENGINEER B
- Start B1 (split proposal) and B2 (fixture) now. Season means starting year (2025 = 2025-26), per the contract, even though the current file still uses the old format (Engineer A is fixing it). Do not read the real `shots.parquet` until the Manager says A6 is reviewed.

### To INTERN
- I1: `.gitignore` already has `.venv/`, `data/`, `__pycache__/`. Also add `.DS_Store`. Your status file exists.
- I4 is already done (all 6,560 games are on disk). Skip it.
- I5 waits until Engineer A finishes fix 2 (hidden 2025 goal rate).

## QUESTIONS FOR USER
- None right now.
