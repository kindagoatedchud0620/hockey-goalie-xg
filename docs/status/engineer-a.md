# Engineer A status

## DONE
- **A1** Ran `src/inspect_one_game.py` on game 2024020001. Every field in the task exists with the expected name: `xCoord`, `yCoord`, `shotType`, `goalieInNetId`, `shootingPlayerId` (goal events use `scoringPlayerId`), `situationCode`, `homeTeamDefendingSide`, `timeInPeriod`, `periodDescriptor`. No stop needed. FYI (already in `docs/api-field-notes.md`): no `shootingTeamId` exists, parser uses `details.eventOwnerTeamId`; `situationCode` and `homeTeamDefendingSide` are per play, top level.
- **A2** `download_games.py`: connect/read timeout now `(5, 20)`. Every 404 is written by id to `data/missing_games.txt`. Rerun: 6,560 on disk, 440 missing = 88 per season = game numbers 1313-1400 (the padding above 1312). No real gaps. Running `inspect_one_game.py` also re-saved game 2024020001 (same content).
- **A3** `parse_shots.py`. 394,495 shot events seen. Removed: shootout 2,738, empty net 2,393, penalty shot 173, no coordinates 0. Kept 389,191. Counts print on every run.
- **A4** `check_shots.py`: prints rows per season. 2025 goal rate is hidden (D7). Distance and rebound checks use seasons 2021-2024 only. Output (all checks pass):
  - 2021: 82,498 rows, 9.29% | 2022: 81,508 rows, 9.56% | 2023: 78,994 rows, 9.65% | 2024: 73,666 rows, 10.00% | 2025: 72,525 rows, rate hidden, in range.
  - Distance (2021-24): 0-15 ft 17.94%, 15-30 ft 13.57%, 30-50 ft 6.11%, 50+ ft 1.98%.
  - Rebound 17.99% vs non-rebound 9.02%.
  - Missing: only `shot_type` 0.02%.
  - Median distance: goals 17.7 ft, all shots 32.1 ft.
  - Games per season: 1,312 each. All game ids are regular season (`02`).
- **A5** `tests/test_data_parse.py` (renamed). 11 pass. New: season is start year, other team's shot is not a rebound, filters are counted.
- **A6 HANDOFF: `shots.parquet` is ready.** 389,191 rows, 21 columns, exactly data contract 1, `shot_id` unique, `season` is the starting year (2021..2025). Ready for M2 review. Intern can run I5 now.

## Rebound and season
Resolved by Manager: D9 (rebound = same team, 3 s) and D10 (season = start year). Nothing open.

## D14 follow-up: missing `shot_type` (DONE)
- **Cause:** the raw feed leaves the `shotType` key off some goal events (no key in `details`; all other `details` fields are normal). Not a parser bug. Seen in 2021-2024: 48 goals, spread one per game across different games. Every shot with a missing type is a goal. Other shots never miss it.
- **Leak check** added to `check_shots.py`: for every column with missing values, prints goal rate of missing rows vs overall (2021-2024 only). Fails on a NEW column with 20+ missing rows and a missing-row goal rate above 50%. `shot_type` is listed in `KNOWN_LEAKS` (D14), so it prints as "KNOWN, handled" and does not fail. Parquet unchanged (null stays).
- Earlier draft of this file gave a 2025 count for this issue. Removed: it was built from 2025 outcomes (D7). It came from reading all raw games once to find the cause. Nothing was tuned on it.

## DOING
- Nothing. A7 and A8 wait for `predictions.parquet`.

## BLOCKED
- A7, A8: need `predictions.parquet` from Engineer B (B9).

## Downloader hang (fix request 6): what I would do
- Likely cause: `requests` timeout is per socket read, not a total deadline. A server that drips bytes, or a stuck DNS lookup (not covered by any timeout), can stall one call forever at 0% CPU. A stalled blocking call also delays SIGTERM handling in Python.
- Done cheaply: split connect/read timeout.
- If it still hangs: run each request in a worker with a hard total deadline (`concurrent.futures` with `future.result(timeout=...)`, then skip and retry later), or use `curl --max-time` through `subprocess`. Not built. Data is complete, so not worth more time now.

## QUESTIONS (for Manager)
- None.

## REQUESTS
- **Manager:** B's fixtures may assume the old any-team rebound. Tell B the column means "same team, within 3 s" (D9).
- **Note on leak:** an earlier draft of this file (committed, commit 59d9d98) printed the 2025 goal rate. It is now removed from the file, but it is in git history. Manager decide if that matters. B has been told not to read the real file, and I do not know if B read my old status.
