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

## A7 and A8: BUILT, on honest rows (2023 and 2024). Waiting on cutoff OK, and on 2025.
- `src/goalie_eval.py`, one command: `python src/goalie_eval.py`. Reads ONLY `predictions_oos.parquet` (D23, contract 4) and `p_boost_cal`. It uses whatever seasons are in the file, so 2025 will appear after the B10 run with no code change. (I first built on the 2024 `valid` rows as you said, then dropped that fallback because B9b landed the same hour.)
- Writes `data/processed/goalie_season.parquet` (contract 3, exactly 11 columns, 201 goalie-seasons: 98 in 2023, 103 in 2024). Also `reports/leafs_goalies.csv` (not committed: `reports/` is yours, tell me if you want it tracked).
- Method: GSAx = expected goals against minus actual (positive = good). Empirical Bayes, normal-normal, closed form (DerSimonian-Laird for the true-skill spread). Fitted SEPARATELY per season, because each season's model has its own small bias. Each goalie's noise comes from `sum p(1-p)` over the shots he faced. Interval = 95% posterior range. `league_rank` = 1 is best, within season, only for goalies at or over the cutoff, ties share a rank.
- League "average" is not exactly 0: the models UNDER-predict a little (negative mean GSAx means more goals went in than expected; matches the rising goal rate). Mean GSAx per 100 shots: 2023 -0.51, 2024 -0.34. So `gsax_*` are measured against the model's expectation, and the Leafs verdict compares each interval to the league mean for that workload (not to 0). True goalie skill spread (sd): 0.59 goals per 100 shots in 2023, 0.85 in 2024.
- Goalie on 2+ teams in one season: one row, `team` = the team he faced most shots for, shots from all teams are counted. The Leafs table matches on any Toronto shots and shows `tor_shots`.
- Tests: `tests/test_goalie_eval.py`, 7 tests, 45 pass in total. They use fake shots where the true skill is known: contract columns, raw = expected minus actual, small samples are pulled harder, a no-skill league has no spread and the intervals cover the average, shrunk beats raw against the truth for small samples, rank only above the cutoff, rank restarts each season.

### Leafs so far (2023 and 2024 only, shrunk GSAx in goals, rank among goalies with 500+ shots)
| goalie | season | Toronto shots | shrunk GSAx | 95% range | rank | verdict |
|---|---|---|---|---|---|---|
| Martin Jones | 2023 | 574 | -2.6 | -8.5 to +3.3 | 18 of 66 | overlaps average |
| Joseph Woll | 2023 | 770 | -2.7 | -10.5 to +5.0 | 19 of 66 | overlaps average |
| Ilya Samsonov | 2023 | 1085 | -10.2 | -20.5 to +0.1 | 60 of 66 | overlaps average (barely) |
| Anthony Stolarz | 2024 | 955 | +6.7 | -4.7 to +18.2 | 5 of 62 | overlaps average |
| Joseph Woll | 2024 | 1216 | +1.3 | -12.7 to +15.2 | 18 of 62 | overlaps average |
| Matt Murray | 2024 | 58 | -0.3 | -1.2 to +0.6 | none | too few shots |
| Dennis Hildeby | 2024 | 157 | -0.9 | -3.4 to +1.5 | none | too few shots |
2025 (the third Leafs season) comes only after the final test. No Leafs answer yet.

## PROPOSAL: minimum-shots cutoff = 500 shots faced in one goalie-season (Manager, please OK or change)
Shot counts per goalie-season, honest rows (2023 | 2024): median 767 | 670, bottom quarter under 256 | 158, max 1841 | 1751.
| cutoff | goalies ranked (2023 / 2024) | share of all shots covered |
|---|---|---|
| 200 | 75 / 75 | 97.8% |
| 300 | 72 / 69 | 96.3% |
| **500** | **66 / 62** | **92.9%** |
| 750 | 52 / 47 | 81.1% |
| 1000 | 38 / 34 | 66.2% |
- There is no clean gap in the counts (they run smoothly from 114 to 700), so this is a judgment call.
- Why 500: about 18 starts. At 500 shots, luck alone moves GSAx by about 6 goals, so below that a rank is mostly noise. 500 still keeps 92.9% of shots and most starters. Shrinkage already pulls small samples to average, so the cutoff only decides who gets a printed rank, not the numbers.
- Below the cutoff: the goalie keeps a row and a shrunk number, `league_rank` is empty. Leafs goalies below it are still shown, labelled "too few shots to rank". Stays at 500 for the final table unless you say otherwise. `MIN_SHOTS` is one line in `goalie_eval.py`.

## DOING
- Nothing. Cutoff 500 approved (D26). Wording fixed (models under-predict). Waiting for the B10 final test, then I rerun `python src/goalie_eval.py` and post the 2023-2025 table and Leafs verdicts. `reports/leafs_goalies.csv` stays untracked until then.

## BLOCKED
- 2025 goalie rows and the full Leafs answer: need the B10 final test (not before the Manager and user approve).

## Downloader hang (fix request 6): what I would do
- Likely cause: `requests` timeout is per socket read, not a total deadline. A server that drips bytes, or a stuck DNS lookup (not covered by any timeout), can stall one call forever at 0% CPU. A stalled blocking call also delays SIGTERM handling in Python.
- Done cheaply: split connect/read timeout.
- If it still hangs: run each request in a worker with a hard total deadline (`concurrent.futures` with `future.result(timeout=...)`, then skip and retry later), or use `curl --max-time` through `subprocess`. Not built. Data is complete, so not worth more time now.

## QUESTIONS (for Manager)
- None.

## REQUESTS
- **Manager:** B's fixtures may assume the old any-team rebound. Tell B the column means "same team, within 3 s" (D9).
- **Note on leak:** an earlier draft of this file (committed, commit 59d9d98) printed the 2025 goal rate. It is now removed from the file, but it is in git history. Manager decide if that matters. B has been told not to read the real file, and I do not know if B read my old status.
