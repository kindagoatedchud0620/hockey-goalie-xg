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

## A7 FINAL: 2025 added. FULL LEAFS ANSWER, 2023-24 to 2025-26
Rerun: `python src/goalie_eval.py` on `predictions_oos.parquet` (2023, 2024, 2025; 225,185 shots). `goalie_season.parquet`: 299 goalie-seasons, contract 3 columns, ranked at 500+ shots: 66 (2023), 62 (2024), 65 (2025). 51 tests pass. 2025 rows come from the single B10 run (`train2022-2023_cal2024`), nothing re-run.
League mean GSAx per 100 shots: 2023 -0.51, 2024 -0.34, **2025 +0.23**. 2025 flips sign: the final model slightly OVER-predicted 2025 (more shots expected than went in), while 2023 and 2024 UNDER-predicted. Per-season fits handle this, so ranks are not hurt, but raw 2025 numbers are not comparable to 2024 without the league mean.

### Leafs goalies (shrunk GSAx in goals, 95% range, rank among 500+ shot goalies; "average" = that season's league mean)
| goalie | season | Toronto shots | raw GSAx | shrunk GSAx | 95% range | rank | verdict |
|---|---|---|---|---|---|---|---|
| Martin Jones | 2023 | 574 | -1.2 | -2.6 | -8.5 to +3.3 | 18 of 66 | overlaps average |
| Joseph Woll | 2023 | 770 | +0.8 | -2.7 | -10.5 to +5.0 | 19 of 66 | overlaps average |
| Ilya Samsonov | 2023 | 1085 | -19.5 | -10.2 | -20.5 to +0.1 | 60 of 66 | overlaps average (average for his workload is about -5.6, inside his range) |
| Anthony Stolarz | 2024 | 955 | +17.7 | +6.7 | -4.7 to +18.2 | 5 of 62 | overlaps average |
| Joseph Woll | 2024 | 1216 | +6.1 | +1.3 | -12.7 to +15.2 | 18 of 62 | overlaps average |
| Matt Murray | 2024 | 58 | -2.2 | -0.3 | -1.2 to +0.6 | none | too few shots |
| Dennis Hildeby | 2024 | 157 | -3.9 | -0.9 | -3.4 to +1.5 | none | too few shots |
| Dennis Hildeby | 2025 | 548 | +11.1 | +3.9 | -3.0 to +10.8 | 28 of 65 | overlaps average |
| Joseph Woll | 2025 | 1220 | +0.8 | +1.9 | -11.4 to +15.2 | 36 of 65 | overlaps average |
| Anthony Stolarz | 2025 | 708 | +0.7 | +1.4 | -7.3 to +10.0 | 41 of 65 | overlaps average |
| Cayden Primeau | 2025 | 80 | -6.0 | -0.2 | -1.3 to +1.0 | none | too few shots |
| Artur Akhtyamov | 2025 | 82 | -0.5 | +0.2 | -1.0 to +1.3 | none | too few shots |
No Leafs goalie is clearly below or clearly above average in any season. Ranks: best 5 of 62 (Stolarz 2024), worst 60 of 66 (Samsonov 2023). Woll is in the middle three years running (19, 18, 36). Full file: `reports/leafs_goalies.csv` (untracked, as agreed).

### Toronto as a team (all goalies together, new `leafs_team()` in `goalie_eval.py`, test added)
| season | shots | goals against | expected | GSAx | vs average goalie | 95% shot-noise range |
|---|---|---|---|---|---|---|
| 2023-24 | 2429 | 246 | 226.1 | -19.9 | -7.5 | -34.5 to +19.6 |
| 2024-25 | 2386 | 209 | 226.7 | +17.7 | +25.8 | -0.9 to +52.5 |
| 2025-26 | 2638 | 271 | 277.1 | +6.1 | -0.1 | -29.4 to +29.2 |
| 3 seasons | 7453 | 726 | 729.9 | +3.9 | +18.2 | -29.8 to +66.1 |
(3-season row now comes from code: `leafs_combined()` in `goalie_eval.py`, run `python src/goalie_eval.py`. It prints 7453 shots, 726 goals against, 729.9 expected, GSAx +3.9, vs average goalie +18.2, range -29.8 to +66.1. Range = sum +/- 1.96 x square root of the summed variances. Test added.)

### Answer: bad or unlucky?
- **Not bad, by this model.** Over 3 seasons Toronto allowed 726 goals; the model expected 730. Against an average goalie on the same shots they were +18.2 goals, with a range wider than that (-29.8 to +66.1). Every year's range includes average.
- **Not clearly good either.** 2024-25 looked good (+26) and 2023-24 looked poor (-7.5), but both are inside the noise.
- **Honest limit:** about 2,400 shots a season gives a shot-noise range of roughly +/-27 goals. A real gap of 10 to 15 goals a season would NOT show up. So "no evidence of bad" is not "proof of average". Across the league, only 3 of 193 ranked goalie-seasons are clearly above average (2 in 2024, 1 in 2025) and none are clearly below, so one season is rarely enough for anyone.
- 2023-24 is the weakest season to trust: its predictions come from a model trained on one season only (D23).

### Limits to put in the report
- Final test result (D29): D17 passed, D18 failed on tip-ins (+4.0 pts, model over-rates tip-ins). Tip-ins are about 7% of shots, so GSAx shifts a little for goalies who face many tips. Not corrected.
- Shrinkage treats every goalie-season as independent. A goalie who repeats across seasons is not pooled (Version 3 hierarchical model).
- No shooter or screen data, so shot quality has a public-data ceiling.
- Goalie on 2+ teams in a season: one row, `team` = most shots; Leafs table uses any Toronto shot, and `tor_shots` shows the Toronto share.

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
| Ilya Samsonov | 2023 | 1085 | -10.2 | -20.5 to +0.1 | 60 of 66 | overlaps average (average for his workload is about -5.6, inside his range) |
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

## W4-A1 DONE: walkthrough notebook and installable package (NOT pushed)
- **Notebook** `notebooks/xg_walkthrough.ipynb`: downloads games 2024020001 to 2024020050 through `nhl_api.get_json`, builds shots with `parse_game`, splits by time (first 35 games train, last 15 test), fits `train_models.fit_logreg`, shows log loss vs "always average" and a 5-bin calibration chart. Saved with outputs (the chart is embedded, 53 KB). It writes no files. Real run: 50 games, 2,872 shots, 293 goals, 851 test shots, log loss 0.2917 vs 0.3124 for always-average, AUC 0.712. Ran in 6 to 28 seconds (limit was 5 minutes).
- **Package** `pyproject.toml` (setuptools, name `hockey-goalie-xg`): `src/hockey_xg/__init__.py` only re-exports `game_eval` functions and the `market_grade` and `risk_lab` modules (no maths copied). Because those modules import each other by flat name, their import chain ships too (11 top-level modules, listed in `pyproject.toml`; marked with a `shortcut:` comment).
- **Proof:** `tests/test_package_install.py` makes a fresh venv, runs `pip install --no-deps .`, then imports `hockey_xg` under `python -I` from another folder and checks it is the same function object as `game_eval.log_loss`. Skips itself if setuptools cannot be downloaded (offline). I also did a full `pip install .` with dependencies by hand in a scratch venv: it worked. `tests/test_notebook_walkthrough.py` checks the notebook compiles, writes no files and never mentions `goalie_id`.
- **Tests:** 461 passed, 10 skipped with `tests/test_number_audit.py` deselected. That Intern test fails right now (their work in progress; not mine).
- **Touched outside my list:** `.gitignore` gets `build/` and `*.egg-info/` (pip leaves them behind). `requirements.txt` shows an edit that is not mine (markdown-it-py, mdurl), so I did not commit it.
- **Limits:** `pip install .` installs generic module names at the top level (`game_eval`, `risk_lab`, ...), so they could clash with other packages. The notebook needs the repo checkout (it adds `../src` to the path) and the live NHL API. `pyproject.toml` leaves versions unpinned; `requirements.txt` stays the pinned list.

## W3-A1, A2, A3 DONE (commit 92c97e5, NOT pushed). Two findings need a Manager decision (first and fourth bullets of W3-A1).
384 pass, 1 skip. Real-data runs on scratch copies (D72): the goal file on the real NHL API (134 s, a second run added 0); guardrails run with the real new goal file placed in `live/` (39 pass), then removed.

### W3-A1 (1): arena table, `live/arenas.csv` (32 rows)
- **`data/arenas.csv` did not exist** (the task said to commit it from there), so I built it: `python src/build_arenas.py` (needs the network, run once). Columns as asked: `team_id, arena, lat, lon, tz, elevation_m, source`.
- **Sources (one wording in every row's `source` column):** arena per team = Wikipedia "List of National Hockey League arenas", Current arenas table (32 of 32 parsed); lat/lon = the coordinates in each arena's own Wikipedia article (32 of 32 had them); elevation = Open-Meteo elevation API (a 90 m terrain model: good to a few metres at best, only meant to separate Denver 1,587 m, Salt Lake City 1,303 m, Calgary 1,046 m, Edmonton 665 m, Las Vegas 650 m from the coast); `tz` = IANA zone of the arena's city, typed by me in the script (Eastern 16 teams, Central 6, Mountain 4, Pacific 6; Detroit, Toronto, Winnipeg, Edmonton, Vancouver use their own city zones).
- **Not checked:** the Wikipedia coordinates were not compared with a second source; I only checked they land in the right city range. Names are as Wikipedia has them on 2026-12-09 (Utah Mammoth: Delta Center; Minnesota: Grand Casino Arena; Philadelphia: Xfinity Mobile Arena). Test: `tests/test_data_arenas.py` (32 teams = the 32 ids, ids unique, real time zones, altitude spot checks).

### W3-A1 (2): referees, **not published early enough for the 10:00 UTC prediction**
- **Where:** `https://api-web.nhle.com/v1/gamecenter/{gameId}/right-rail`, field `gameInfo.referees` (and `linesmen`), each `{fullName.default, sweaterNumber}`. The play-by-play and `landing` also carry officials after the game; `boxscore` does not.
- **Real responses:** finished games from every season have a full crew (2 referees, 2 linesmen): checked 2021-22, 2023-24, 2025-26 and the 2026-27 opener. **Not-started games have empty lists.** At 15:21 UTC on 2026-12-09 tonight's three games (first puck drop 00:00 UTC = 8 h 39 min later) all had `referees: []` and `linesmen: []`.
- **What I cannot say:** whether the crew appears closer to puck drop (an hour or two before). The NHL API gives no hint, and the first game is more than 8 hours away. **For the model it does not matter:** the nightly predicts at 10:00 UTC, 14 hours before the first game, and the crew was empty even 8.6 hours before. So **feature (9), referee crew, is not usable as a feature known before puck drop at our prediction time** (D90: a 9th feature needs this to be true). History is fine for a post-game study only, not for the prediction. If you want to know the real publication time, I can add a tiny probe to the hourly job that logs when the list first becomes non-empty; that costs nothing but is new work, so I did not build it.

### W3-A1 (3): shift data, report only
- **Endpoint:** `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gameId}` (the stats host, not `api-web`; the same-looking path on `api-web` returns nothing). No key. One call per game, 0.1 to 0.2 s each.
- **Fields (one row per shift):** `playerId, firstName, lastName, teamId, teamAbbrev, period, shiftNumber, startTime, endTime, duration` (all "MM:SS" within the period), `typeCode` (517 = a shift; 505 = a goal-event row), `gameId`, `eventNumber`, `detailCode`, `eventDescription`, `eventDetails`. About 750 to 1,120 rows per game, 38 players.
- **Seasons:** checked 2007-08 (empty), 2010-11 (760 rows), 2013-14, 2016-17, 2019-20, 2021-22, 2023-24, 2025-26, 2026-27 (all full). So at least 2010-11 to now; we only need 2021-22 on, which is 6,560 games, about 1 hour to download politely (a bit over 2 hours at a 1 s pause).
- **Free?** Yes: no key, no sign-up, no stated rate limit, same family of hosts as the play-by-play we already use. **Terms: unclear, flag for the user.** I found no published terms for the unofficial NHL API. **But `robots.txt` on both `api.nhle.com` and `api-web.nhle.com` carries a Cloudflare notice with `Content-Signal: search=yes, ai-train=no, use=reference`.** `ai-train=no` reserves the right against using the content to train AI models. A hockey xG model (logistic regression, gradient boosting) is a statistical model, not an AI language model, and it is probably not what that line is aimed at, but **it is ambiguous, and it applies equally to the play-by-play data the whole project already uses.** The Manager and the user should decide whether to go on; I did not touch it. Nothing was downloaded in bulk for this report (about 15 single calls).
- **Use:** enough to build on-ice time and who was on the ice for every shot (D90 player value). Not built.

### W3-A2: morning totals odds (`src/market_fetch.py`)
- **What changed:** the MORNING call now asks `markets=h2h,totals` (hourly `pre` calls stay `h2h`). **Real credit cost not measured yet** (no `ODDS_API_KEY` on this machine; it is a GitHub secret). The Odds API doc says cost = markets x regions, so I expect **2 credits per morning call instead of 1 (31 more a month)**. The nightly log already prints "cost of this call"; **the first morning run after the push will show the real number; please read it there.** If totals are not on the free plan or cost more, the totals step just writes nothing.
- **Credit floor:** if `odds_quota.txt` says the credits are low this month, the morning call drops totals and asks for `h2h` only. The morning moneyline call is still never skipped (D68 unchanged).
- **`live/market_totals.csv` header (for the Intern's guardrail), exactly:** `game_id,snapshot_utc,start_utc,line,over_nv_prob,n_books,over_med_price,under_med_price`. Derived only: no book names, no raw odds, no event id. Rule: the **line most books share** (a tie goes to the lower line); then, over the books at that line that have both Over and Under prices above 1: median no-vig Over probability, number of books, median Over price, median Under price. A book listing several lines counts once, at the line where its two prices are closest. Same matching to the schedule as the moneyline (home, away and start time); started games are skipped.
- **Append-only,** one row per game per snapshot, a (game_id, snapshot_utc) pair already in the file is skipped, header checked before writing. **Cannot block anything:** the totals step runs after `market.csv` is written, is wrapped so any error prints `WARNING: totals not recorded: <class>` and the run still ends with exit 0; the nightly's odds step is still `continue-on-error`. `git add live/` in the nightly already picks the new file up.
- **Tests (+6 in `tests/test_data_market_fetch.py`):** shared line and the books at it; tie goes to the lower line, junk prices ignored; derived-only rows with no book names; morning asks `h2h,totals`, pre asks `h2h`, rows not duplicated; low credits drop totals; a broken totals step never stops the moneyline run. Not tested: a real response with a totals market. I know its shape only from the API doc (`outcomes` of `name` Over/Under, `price`, `point`).

### W3-A3: goal file and in-game tables
- **`live/game_goals.csv`**, written by `live_update.py` from the play-by-play it already downloads, backfilled the same way (a game missing only from this file is filled; tested): `game_id, period, seconds_elapsed, team_id, home_score, away_score, empty_net, strength`. One row per goal in regulation and overtime, **empty-net goals included** (the shot table drops them, so I parse goals separately: `parse_shots.parse_goals`); shootout goals are not goals and are left out. `seconds_elapsed` = game seconds (period 2 starts at 1,200); `team_id` = the scoring team; scores are AFTER the goal; `empty_net` = 1 if the net the goal went into had no goalie; `strength` = scorer skaters v defender skaters (so **"6v5" means the scorer's own goalie was pulled**).
- **A game with no goal rows is "done"** once the shot file shows 0 goals for it. Real case: 2 of the 495 games this season were 0-0 shootouts (2026020075, 2026020307); without this rule they would be re-downloaded every night. Known tiny gap: a game whose only goals were penalty shots or empty-net goals would show 0 in the shot file; none can exist without a regular goal first, so I accept it.
- **Real-data run (scratch copy, 134 s):** 3,118 goal rows, 493 of 495 games (the 2 are the 0-0 shootouts), 179 empty-net goals. Tie-out: the last goal row matches `home_win` in every non-shootout game; 2,937 shot-file goals + 181 (empty-net and penalty-shot goals) = 3,118. Strengths: 5v5 2,040, 5v4 603, 5v6 171, 6v5 75, 4v5 68, 3v3 48. No duplicate rows. Second run added 0.
- **In-game tables for B, `python src/ingame_tables.py` (about 45 s), written to `data/processed/` (not in git), 2021-22 to 2025-26, 6,560 games:**
  - `goals.parquet`: 40,471 goals, same columns and rules as the live file plus `game_date, season`. Tie-out: the final goal-row score equals the game's final score in all 6,085 non-shootout games. Empty-net goals per season: 476, 438, 447, 524, 508.
  - `score_by_minute.parquet`: one row per game per minute mark 0 to 60: `home_goals, away_goals` scored BEFORE game second 60*m (a goal at exactly 60*m is not yet counted), `home_win` (shootout winners count), `end_type`. Overtime is not on the grid; minute 60 is the score at the end of regulation (22.2% of games are tied there).
  - `empty_net_spells.parquet`: 10,995 spells when a net was empty: `team_id` (who pulled), `period, start_sec, end_sec, pulled_diff` (pulling team's goals minus the other's, before the spell), `skaters_at_start, goals_for, goals_against, ended_by` (goal = an empty-net goal against, goalie_back, end_of_period). 7,307 are in the third period; the usual third-period pull is 3,098 trailing by 1 and 2,637 trailing by 2.
  - **Limits, read before using:** the feed has no "goalie pulled" event, so a spell starts at the first play that SHOWS the empty net (a few seconds late at most); the median spell lasts 12 s because many are not late-game pulls but extra-attacker moments on a delayed penalty (all periods; filter to period 3 and `pulled_diff` below 0 for the real pull); a spell ended by a goal against is cut at that goal. The table does not say who won after a pull; B joins `score_by_minute` or `goals`.
  - `docs/data_manifest.txt` re-written (it now lists these three files and B's `player_games.parquet`, 6,585 files).
- **Tests:** `tests/test_data_ingame_tables.py` (4: a spell cut by an empty-net goal, a spell still open at the period end, the minute grid counts goals before the mark, and a tie-out of the real goal rows to every non-shootout final score; the last skips without `data/`); `tests/test_data_live_update.py` +4 (empty-net goal file written, shootout goal ignored, a game missing only from the goal file is filled, a 0-goal game is not downloaded again, `parse_goals` strength and shootout rules).
- **First nightly after the push:** it creates `live/game_goals.csv` (backfill of the season, from the same single download as the other files; no extra time).
HANDOFF: (1) **Manager and user:** `ai-train=no` in the NHL hosts' robots.txt before any shift-data download (and note it covers the data we already use); (2) **Manager:** feature (9) referee crew is out unless you want the probe; (3) **Intern:** guardrails for `live/market_totals.csv` (header above) and `live/game_goals.csv` (header above; append-only; no model or prediction code mentions `game_goals` or `market_totals`); (4) **B:** W3-B4 can start from the three tables above; (5) read the real totals credit cost in the first morning log.

## W2-A4 DONE: `live/goalie_games.csv` (D84) (NOT pushed)
- **File:** `game_id, game_date, season, team_id, goalie_id, shots_against, goals_against, xg_against`. `team_id` is the DEFENDING team. One row per goalie per team-game, so a team that used two goalies has two rows. `xg_against` is the frozen live shot model's xG on the shots that goalie faced (5 decimals). Written by `live_update.py` from the shot rows it already parses, appended only, filled by the same whole-season backfill (a game missing only from this file is added without touching the other files; tested).
- **Choices:** a goalie who faced no shot has no row (no row means no shots; goalie time on ice is not in the feed I use). If a shot ever has no goalie id the shot is left out and a `WARNING` line names the count (none among the 986 team-games checked, and none in the 40 earlier). A game is "done" for this file once it has at least one goalie row.
- **Real-data run (scratch copy of `live/`, real NHL API, 133 s):** 1,038 rows, 493 games, 81 goalies. 52 of 986 team-games (5.3%) used two goalies. **Totals tie out exactly to the team files:** shots against 26,785 = team shot counts; goals 2,922 = 2,922; xG 2,841.546 vs 2,841.548 (rounding). A second run added 0 rows. Goalie ids run 8473503 to 8485545 and every row has at least 1 shot. As a sanity check, goalies with 300 or more shots so far run from 13.9 goals worse than expected to 12.6 better, plausible for a third of a season (information only; the shrinkage the goalie page needs is the goalie evaluator's, not done here).
- **Guardrails** (added to `tests/test_guardrails_live.py`, 4, all skip until the file exists): exact header; append-only against the last commit; sane numbers (no goalie twice in one team-game, shots above 0, goals not above shots, ids look like NHL player ids); and **no model or prediction code mentions `goalie_games`** (`live_predict`, `live_shot_model`, `game_xg_logit`, `v5_fixes`, `features`, `train_models`, `build_game_xg` and every `shadow_*.py`). **Run against the real file first:** I put the real-data copy in `live/`, the live and V4 guardrails passed (35 pass, 4 skip), and I removed it again; `live/` has no goalie file in git.
- **Tests (live_update +3, guardrails +4):** goalie rows in the first run checked by hand (home team 2 faced 2 shots, goalie 102, xG 0.2; every shot has a goalie row); a team with two goalies gets two rows that add up; a shot with no goalie is left out and counted; a game missing only from the goalie file is filled. Full suite: see below.
- **As with `game_shots.csv`:** I did not commit any `live/` data rows. The first nightly after the push creates the file and backfills the season (the same 2 to 3 minutes of downloading as the shot-count backfill, once, not twice: both files are filled from the same download).
- **For the goalie and Leafs pages (Intern):** read it with the goalie evaluator's shrinkage; never from model code. Goalie names are not in the file (only ids); `goalie_names` in `goalie_eval.py` reads the raw files, which GitHub does not have, so the page needs a name source (the NHL API `/v1/player/{id}/landing` has `firstName` and `lastName`, not yet checked or built).
HANDOFF to Manager.

## W2-A1, A2, A3 DONE (commit fe94c8c, NOT pushed)
317 pass, 3 skip. Guardrails run against the REAL data first (D72 lesson): I put the real-data `game_shots.csv` into `live/`, ran the live and V4 guardrails (pass), and removed it again.
**Read first - what the nightly will do the first time after the push:** it creates `live/game_shots.csv` and backfills the whole 2026-27 season so far (about 500 games re-downloaded, 982 rows; **took 134 s** on my run). I did NOT commit local `live/` data rows, because the bot appends to `results.csv` and `game_xg.csv` every day and a committed copy would collide on the next push. So `live/game_shots.csv` does not exist in git until that run; code that reads it (drift inputs) needs a scratch copy until then.

### W2-A1: one shared NHL API helper, retries, results backfill
- **`src/nhl_api.py`:** `get_json(url, allow_404=False)`. 5 tries, waits 1, 2, 4, 8 s (15 s at most, no wait after the last try). Retries a dropped connection or timeout, HTTP 429 and 5xx, and a reply that is not valid JSON. Other 4xx stop at once (the request is wrong). A 404 returns `None` only when the caller allows it (a game with no play-by-play yet). At the end one `NhlApiError` with the URL, the number of tries, the waiting time and the last problem (the NHL API is public, so no secret can be in the URL).
- **Used by:** `download_games.fetch_json` (old name and signature kept), `live_update` (schedule calls, which had NO retry before; game downloads), `season_data` (standings and schedule, also had none). `live_predict.py` makes no API calls. `market_fetch.py` is the Odds API, not the NHL, and keeps its own rule (never print the URL, it holds the key).
- **Backfill:** `live_update` now reads the WHOLE current season's schedule every run (it used to look back 3 days from the newest result, so a game that failed on night 1 and was followed by newer results was never retried). Any final game missing from `results.csv`, `game_xg.csv` or `game_shots.csv` is filled. Rows are appended, so a backfilled game sits below newer ones; nothing already written is touched. A game whose download fails after the retries is skipped with a `WARNING` line and counted (`download_failed`) and retried the next night; it no longer stops the other games. **Predictions are never backfilled** (`live_predict.py` untouched). Cost: about 10 schedule calls now, up to about 28 late in the season.
- **Tests with a fake failing server** (`tests/test_data_nhl_api.py`, 7; live_update +2): busy server then dropped connection then bad JSON then good (waits 1, 2, 4); 429 and timeouts; never recovers (message has the URL, "gave up after 5 tries", "HTTP 503", "15 s of waiting"; exactly 5 calls, waits 1, 2, 4, 8); 404 is `None` only when allowed and never retried; 400 stops at once; `fetch_json` uses the helper. In `test_data_live_update.py`: an early game fails on night 1, a much later game is recorded, the server comes back on night 2 and the early game is appended while every old byte stays; and a game missing only from the shot file is filled without duplicating the others.
- Known edge: the first nightly after the push also has to download every 2026-27 game for `game_shots.csv`. If the NHL API is slow that night the job still finishes (failed games are skipped and retried).

### W2-A2 (1): does the live shot data keep the goalie in net? **No.**
- `live_update.py` parses every shot with `parse_shots.parse_game`, so `goalie_id` is in memory for each shot (checked on 40 real 2026-27 games: 2,152 shots, 0 missing goalie ids, 50 different goalies, only 1 of 80 team-games used two goalies). But it throws the shot rows away after summing them: `game_xg.csv` has team totals, `game_shots.csv` has team shot and goal counts. **No goalie anywhere in `live/`.**
- **How hard to add:** small. One more append-only file, `live/goalie_games.csv`: `game_id, game_date, season, team_id (the defending team), goalie_id, shots_against, goals_against, xg_against`, one row per goalie per team-game, from the same shot rows (about 15 lines in `live_update.py`, one test, same backfill mechanism; about 2,700 rows and 130 KB a season). The existing 2026-27 games fill automatically on the first run. Cost: one more file and one more guardrail (Intern). Hard rule to repeat: goalie id stays out of every model feature; this would feed the goalie page and the Leafs goalie form only. **Needs the Manager's go before I add it** (new file in `live/`; D82 says the Leafs goalie form depends on it).

### W2-A2 (2): data checksum list
- `python src/data_manifest.py --write` writes `docs/data_manifest.txt`: SHA-256, size, file date (UTC), path under `data/`, sorted, no time stamp (written twice on the same data gives the same bytes). **6,581 files, 698 KB**, 1.1 GB hashed in about 30 s. `python src/data_manifest.py` (no flag) checks `data/` against it: exit 1 on a changed hash or size, a missing file or an extra file; a different file DATE alone is only printed. `.DS_Store` and `*.tmp` are not listed. It matches right now.
- Rebuilt files (every parquet) change when a pipeline is rerun on purpose; whoever rebuilds runs `--write` and commits the new list. I changed `parse_shots.py` earlier, so this list is the first after that.
- Tests: `tests/test_data_manifest.py`, 3 (clean tree and same bytes on rewrite; a same-size changed file, a deleted file and an extra file all caught; a date change alone does not fail).

### W2-A3: drift inputs, `src/drift_inputs.py`
- **Call:** `daily, ranges = drift_inputs()` (optionally `drift_inputs(live_dir)`). `daily`: one row per game day of the live season with `season, game_date, games, shots_per_team_game, goal_rate, rating_spread, day_number, enough_games, warm_up`. `ranges`: from `live/drift_ranges.json` (written once from `data/`, which GitHub does not have): for each of the three numbers `p01, p99, median, min, max, days, source`.
- **Definitions:** shots per team per game = shots on goal by a team in a game, both teams pooled (about 27 to 30; per-game total is twice that). Goal rate = goals / shots on goal (shootout goals and empty-net shots are not in the table). Rating spread = standard deviation over the day's team-games of the V5 rating before the game (`rate_for - rate_against`, W 40, K 20, the model's own `add_ratings`, so it only uses earlier games).
- **New live file for it:** `live/game_shots.csv` (`game_id, game_date, season, team_id, shots, goals`, per team-game), written by `live_update.py` in the same run. `live/` had no shot counts or goals before.
- **1st to 99th percentile ranges (days with at least 5 games; rating spread also skips the first 20 game days of a season):**
| number | 1st | 99th | median | days | source |
|---|---|---|---|---|---|
| shots per team per game | 25.01 | 34.19 | 29.91 | 626 | shots table 2021-22 to 2025-26 |
| goal rate | 0.0667 | 0.1316 | 0.0983 | 626 | shots table 2021-22 to 2025-26 |
| rating spread | 0.1263 | 0.3611 | 0.2645 | 336 | `game_xg.csv` 2023-24 to 2025-26 only |
- **Two limits to know:** (1) Rating spread needs honest xG, which exists only for 2023-24 to 2025-26 (D53), so its range is over three seasons, not five. (2) The spread is near 0 on opening days by construction (ratings start shrunk to the league mean) and builds through the season (about 0.03 in the first 5 days, about 0.28 after day 40), so the file marks `warm_up` days and the range ignores them; **do not flag warm-up or light days** (`enough_games` False; one-game days have goal rates from 0 to 15% by chance).
- **Season-level shifts are real:** shots per team per game fell from 31.4 (2021-22) to 27.6 (2025-26) and the goal rate rose from 9.3% to 10.4%, so the five-season range is wide and a current season near its edge is normal. 2026-27 so far (69 game days, scratch copy): 27.2 shots per team-game, goal rate 10.9%; of its 31 full non-warm-up days, 0 are outside the shots range, 2 outside the goal-rate range and 1 outside the rating-spread range, about what chance gives.
- Tests: `tests/test_data_drift_inputs.py`, 6 (the arithmetic by hand; spread 0 on day 1 then growing and flags correct; no time travel: changing later xG never moves an earlier day's spread; ranges leave out light and warm-up days; the function reads the live files; the stored ranges file is sane).
HANDOFF to Manager: (a) go or no-go on the goalie file; (b) `docs/data_manifest.txt` is a docs file, please accept or move it.

## W1-A1, A2, A3 DONE (A1 and A2 committed, A3 is a report; NOT pushed)
253 tests pass. **Read first: 2026-27 is an 84-game season, not 82.** On the real data (2026-12-08) every one of the 32 teams has gamesPlayed + games left = 84 (1,344 games in all; 2021-22 to 2025-26 had 82 and 1,312). My integrity check found it (it failed with 82). `season_data.GAMES_PER_TEAM = 84`. The season sim (B1) and anything else that says 82 or 1,312 for the live season must not assume it. (`build_games.py` still asserts 1,312 per season, but only for the five finished seasons, so it is unaffected.)

### W1-A2 (commit 75ed37b): `market.csv` gets `med_margin`, `home_best_price`, `away_best_price`
- New header (12 columns): `game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob, n_books, home_med_price, away_med_price, med_margin, home_best_price, away_best_price, kind`. `MARKET_COLS` in `market_fetch.py` is the single source; the grader already imports it.
- `med_margin` = median over the counted books of the overround (1/home + 1/away − 1), 5 decimals. `home_best_price` / `away_best_price` = the highest price on each side over the same books, 4 decimals. No book name and no per-book row is stored (checked in a test).
- **Old rows get blanks, by an automatic upgrade, not a committed file.** `market_fetch.migrate_market` rewrites a 9-column file in place the first time any `market_fetch` run starts (before the key check or any call; temp file then swap). Old rows keep their exact text; the three new cells are empty. I did NOT commit a migrated `live/market.csv`: the bot appends rows every hour, so a committed rewrite would collide with the next push. The upgrade happens on the first run after the push. If the odds step fails that night, the file stays old-layout and everything still works (see below).
- **Guardrail** (`tests/test_guardrails_live.py`): the exact header is now the 12 columns, and the old 9 columns are also accepted until the upgrade has happened (Intern: drop `LEGACY_HEADER` afterwards). The append-only test used to demand the old file as a text prefix; a header change breaks that, so it now compares per column: every committed row must keep its values in the columns it had, and no row may be lost. Same strictness for old data, tolerant of new columns.
- **Grader** (`market_grade.py`): reads an old-layout file by treating the three new columns as blank, so a night where the upgrade did not run cannot crash the dashboard. Any other column difference still stops it.
- **Run against the real `live/market.csv` (D72 lesson):** I upgraded a working copy of the real file (52 rows), ran the guardrails (30 pass), loaded it with `market_grade.load` (52 x 12) and imported the dashboard, then restored the file with `git checkout`. Also ran the guardrails against the real OLD file: they pass.
- **Test hygiene bug found and fixed:** two of my tests called `main()` with the default live folder, so the new upgrade touched the real `live/market.csv` during a test run. They now use a temp folder. (I restored the real file; `git status` shows it clean.)
- Tests: 3 new or changed in `test_data_market_fetch.py`: best prices and margin by hand (median margin 3.175%, best 1.83 / 2.15), the upgrade keeps old text and blanks the new cells (and a second run does nothing), the file still takes new rows after the upgrade.
- The paper line at best prices is B2's; it can read `home_best_price` / `away_best_price` from the first new row on. Rows before the upgrade have blanks there.

### W1-A1 (commit a91d7e9): `src/season_data.py`
1. **Standings and remaining schedule** (`load_standings`, `load_remaining`). Field names checked on a real response. Standings (`/v1/standings/now`): `teamAbbrev.default`, `teamName.default`, `conferenceAbbrev` (E, W), `divisionAbbrev` (A, M, C, P), `gamesPlayed`, `points`, `wins`, `regulationWins`, `regulationPlusOtWins`, `goalFor`, `goalAgainst`. **There is no team id in the standings**; ids come from `market_fetch.TEAM_IDS` by team name (32 of 32 match). Output columns: `team_id, abbrev, conference, division, games_played, points, wins, reg_wins, row, goal_diff` (`row` = regulation + overtime wins). Remaining: regular-season games not OFF/FINAL from today to `regularSeasonEndDate` (2027-04-10): today 853 games. `check_games_total` compares games played + games left with the season length per team (empty list = the two sources agree; it is empty today with 84). Division sizes: 8 and 8 in each of the 4 divisions.
2. **Overtime share, 2021-22 to 2025-26: 0.2224** (1,459 of 6,560 games went past regulation: 984 OT, 475 shootouts). Per season: 0.2195, 0.2302, 0.2073, 0.2066, 0.2485. Stored once in `live/season_constants.json` (small, committed) because `data/` is not on GitHub; `python src/season_data.py --write-constants` rebuilds it. Definition: ended in OT or shootout.
3. **Draft lottery: checked against the official NHL source, which I found.** NHL "2026 NHL Draft Lottery" guide (pages 3 and 29), https://media.nhl.com/site/asset/public/ext/2025-26/2026DraftLotteryGuide.pdf, read 2026-12-08 (URL and date are in the module docstring). I downloaded the PDF and read its text myself; I did not rely on search summaries (two of them contradicted each other).
   - 16 participants (teams that missed the playoffs), seeded fewest points first.
   - Odds to win the first draw by seed 1 to 16 (the "2022 - Present" column; they sum to exactly 100%): **18.5, 13.5, 11.5, 9.5, 8.5, 7.5, 6.5, 6.0, 5.0, 3.5, 3.0, 2.5, 2.0, 1.5, 0.5, 0.5** (1,000 combinations).
   - **Two draws** (first pick, second pick); the other 14 teams take picks 3 to 16 in inverse order of points. "The odds for the remaining teams will increase on a proportionate basis for the 2nd Lottery Draw."
   - **A team can move up at most 10 spots**, so only seeds 1 to 11 can get the first pick. The guide's table of odds for the first pick gives seeds 12 to 16 0.0% and seed 1 25.5% (= 18.5 + the 7.0 that was theirs); seeds 2 to 11 are unchanged.
   - The code has `LOTTERY_ODDS`, `lottery_pick1_odds()` (equals the guide's printed pick-1 table, tested) and `lottery_order(rng)`, which returns one lottery as seeds in pick order, so B1 does not have to re-implement it.
   - **Not in the guide, labelled as my reading (docstring "SHORTCUTS"):** the guide prints only the pick-1 table. For the second draw I apply the same two rules to the teams still in (seeds 13 to 16 cannot reach pick 2, and their share goes to the worst remaining seed). This is a guess for pick 2; it moves pick-2 odds by a few tenths of a percent at most. If you want it exact, someone must read the NHL's pick-2 numbers, which I could not find printed.
   - Trades (e.g. Toronto's pick conditional to Boston) are about who owns a pick, not about the draw, so the sim should ignore them.
- Tests `tests/test_data_season_data.py`, 7, on saved small responses (`tests/fixtures/standings_small.json`, 3 real teams; the existing schedule fixture plus an end date): ids from names, remaining games exclude final and playoff games, the 82/84 check names the teams that do not add up, overtime counting, the stored constants match our 6,560 games, lottery odds sum to 100 and equal the official pick-1 table, 40,000 simulated lotteries (nobody moves up more than 10, seed 1 gets pick 1 about 25.5%, seed 6 about 7.5%, seeds 12 to 16 never get pick 1, seeds 13 to 16 never get pick 2, picks 3 to 16 in seed order).

### W1-A3: free public NHL pregame win-probability source (report only, nothing scraped)
I read only static pages and terms (robots.txt, data page, about page, terms). No data was collected. **Result: there is no source that is clearly free, public, machine-readable and licensed for this use. One is possible with a permission email; the rest fail.**
| source | what it has | terms (read) | verdict |
|---|---|---|---|
| **MoneyPuck** (moneypuck.com) | A pre-game model: home win probability for each game, shown on the home page and in game previews. Its own description: the favourite won 60.4% (2024-25), 61.1%, 60.6%, 64.1%, 60.1% of regular-season games. | moneypuck.com/data.htm: "The data below is free to use for non-commercial purposes and by journalists for ad-hoc use. Please clearly credit MoneyPuck.com in all cases where you are showing anything using our data as an input." And: "Non-approved scraping of the MoneyPuck website will be blocked. Please message us for approval before scraping any data not listed on this page." The data page lists shot, player, goalie, line, team and game-by-game files; **game win probabilities are not on that list** (the predictions page is playoff and Cup odds only). | **Possible, but needs their approval.** Our use is non-commercial (a free portfolio project), the benchmark use is the same as the MoneyPuck xG comparison already in the project, and we would credit them. The home-page probabilities are not a listed download, so scraping them needs a message to the address on their data page. **I did not send anything; that is the user's call.** Format if approved: HTML on the home page, no CSV found. |
| **HockeyStats.com** (Patrick Bacon) | NHL win odds by simulation (methodology page), live per game. | Terms of Use: forbids "systematically copy, scrape, or bulk-download data", forbids "any automated tool, bot, scraper, or spider", part of the site is Patreon-only. | **No.** A nightly collection is exactly what it forbids. |
| **HockeyViz** | Game predictions and visuals. | robots.txt disallows `/game` and `/live`. I found no terms page (the usual URLs are 404). | **No** (no licence found, and the game pages are blocked to bots). |
| **FiveThirtyEight NHL forecasts** | Game win probabilities, public data. | Not re-read; it was discontinued in 2023, so it has nothing for 2026-27. | **No** (history only). |
| NHL.com / ESPN | In-game win probability only. NHL Terms: non-commercial personal use, scraping restricted. | restricted | **No.** |
Not checked: Natural Stat Trick, Evolving-Hockey (paid model), The Athletic's model (paywalled), Dratings and other tipster sites (commercial and mostly paywalled or odds-based). I did not read their terms.
**What I would do (Manager's call):** (1) park D79 item 84, or (2) ask the user whether they want to email MoneyPuck for approval to read the daily game win probabilities; a yes would also need a decision on whether those numbers go in the public repo (the data page says to credit them; a derived comparison such as a log-loss gap is the safe thing to publish, not their raw numbers).

**Not checked / limits:** the second-draw rule (above); the season length of 84 is an observation from the API, so if the NHL later changes the schedule the check will say so; the first nightly after the push is the real test of the market.csv upgrade and the first morning row in the new layout.
HANDOFF to Manager. Nothing pushed.

## V6-A2 part 2 DONE (committed, NOT pushed): morning step, hourly close job, credit floor, median-price columns (D69, D70)
190 tests pass. Both workflow files parse as YAML (checked with Ruby's parser). Nothing has run on GitHub yet.
1. **`nightly.yml`:** new step after `live_predict.py` and before the guardrails: `python src/market_fetch.py --kind morning`, `continue-on-error: true`, secret passed as `ODDS_API_KEY`. Nothing else in the file changed. If the odds step fails, the job goes on to the guardrails and the commit.
2. **`.github/workflows/market_close.yml` (new):** cron `45 16-23 * * *` and `45 0-2 * * *` (8 + 3 = 11 runs a day), plus the manual button. Same Python and pinned requirements as nightly. Runs `python src/market_fetch.py --kind pre` (no `--raw-dir`), then commits and pushes with the message `market <UTC time>`. Nothing to commit is fine. It does `git pull --rebase` before the push, and if the push is refused it pulls and pushes once more; a failed rebase is aborted and fails the job. `concurrency` group `market-close` stops two market runs overlapping (a manual press during a cron run). It adds `live/` with `git add -A` because that is the only place this job writes, and the only files it changes are `market.csv` and `odds_quota.txt`.
3. **Credit floor (`QUOTA_FLOOR = 60`):** every call's `x-requests-remaining` header is read. Under 60: `live/odds_quota.txt` is written (`remaining=`, `month=YYYY-MM`, a note). A `pre` run that sees that file for the current UTC month makes **no call**, prints "Credit floor: ... No call made; this snapshot is a gap", and exits 0 (a gap, not an error). When the UTC month changes it calls again; if that call reports 60 or more the file is deleted. If the header is missing the count is unknown: it calls and writes no file. **`morning` runs always call** (D70 says `pre` only; this keeps the daily morning price coming, at 1 credit).
4. **No raw files:** `--raw-dir` is now optional and off by default; neither workflow uses it. Nothing raw is written anywhere (D69). The old `odds_raw/` path is only for local debugging.
5. **Two new columns, `home_med_price` and `away_med_price`:** median decimal price per side over the same books counted for `home_nv_prob` (no per-book price, no book name). Header is now: `game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob, n_books, home_med_price, away_med_price, kind`. Prices rounded to 4 decimals. For B: the paper-trade price is the morning row's `home_med_price` or `away_med_price`.
**Tests (3 new, 3 changed):** floor trips at 59, then a `pre` run in the same month makes no call, a `morning` run still calls, a new month calls again and removes the file; unknown remaining calls and writes no file; no raw file unless asked; the median price per side checked by hand (1.80 and 2.10); the CSV still has no book names.
**Risks and things I could not check**
- **The month rule is my simplification.** The API's quota may reset on a billing day, not on the 1st. If it resets mid-month, the floor keeps skipping until the 1st, and we lose some closes. If it resets later than the 1st, we could call again too early and drop under 60 again (the file is rewritten, so it self-corrects, at a cost of a few credits). Say if you know the real reset day.
- **The nightly and the close job both write `live/market.csv`.** They run at different times (13:00 UTC and 16:45+ UTC), so the rebase should be clean. A manual press at the same moment as the nightly could conflict; the job would fail loudly, nothing is lost, and the next hourly run picks up.
- A failed odds call makes `market_close` red (exit 1), by design. If the API is down for a day that is up to 11 failure emails; tell me if you want it quieter.
- Guardrails: the Intern's `tests/test_guardrails_live.py` still passes with the new header (checked by logic and the full suite; no `market.csv` exists yet to scan). V6-A4 will add the market rules.
- The first runs from GitHub are still the real test of the commit-and-push step and of rebasing against the nightly push.
Not pushed, as asked: I review nothing further myself; the Manager reviews and the user OKs the push.
HANDOFF to Manager.

## V6-A2 DONE (code only): `src/market_fetch.py` and the manual test workflow (D68)
**Not run live: no `ODDS_API_KEY` here.** Without the key the script prints "ODDS_API_KEY is not set" and exits 2 (checked). The user must store the secret (V6-A1), then press the button on **odds_test**.
**Field names: checked against the official docs only, NOT a real response** (this network cannot reach the API, D68; Context7's copy of the v4 guide). Used: event `id`, `commence_time` (ISO UTC), `home_team`, `away_team`, `bookmakers[].key`, `.markets[].key` = `h2h`, `.outcomes[].name`, `.outcomes[].price` (decimal). Usage headers: `x-requests-used`, `x-requests-remaining`, `x-requests-last`. The first real run is the real check; **if any name differs, the odds_test log and artifact will show it and I fix it then.**
**What it does** (`ODDS_API_KEY=... python src/market_fetch.py --kind morning|pre [--raw-dir odds_raw]`)
1. One GET to `/v4/sports/icehockey_nhl/odds` with `regions=us`, `markets=h2h`, `oddsFormat=decimal`. The key is read only from the environment. The API wants the key as a URL parameter, so a failed call is reported by exception class or HTTP status only, never with the URL (test proves the key never reaches output).
2. Prints the credit counters: used, remaining, cost of this call.
3. Saves the raw response (with the counters) to `--raw-dir` (`odds_raw/odds_<stamp>.json`). Never written under `live/`.
4. Matches each event to our `game_id` using `live/schedule.csv`: same home and away team (name table below) AND start times within 12 hours. **Unmatched events are printed (`UNMATCHED: away @ home time (reason)`), never guessed.** Events that already started are dropped (in-play prices are not a pre-game price).
5. Appends derived rows to `live/market.csv`: `game_id, snapshot_utc, start_utc, minutes_before_start, home_nv_prob, n_books, kind`. `home_nv_prob` = median over bookmakers of `(1/home) / (1/home + 1/away)`; a book counts only if it has both prices above 1.0. `start_utc` comes from our schedule (the NHL's time), not the odds feed. No prices, no book names. Append-only: the header is checked, a (game_id, snapshot_utc) pair already there is skipped, old rows are never rewritten.
**Team-name table:** in the code (`TEAM_IDS`), 32 names to NHL ids, matching exactly the 32 teams in `live/results.csv` for this season (test checks it). Names are lower-cased, accents and dots removed, so "Montréal Canadiens" and "St. Louis Blues" match. "Utah Mammoth" and "Utah Hockey Club" both map to id 68. A new or renamed team shows up as UNMATCHED (unknown team name) and the table needs one line.
**Things for the Manager and B (A3)**
- A game gets a `morning` row on each morning it is on `schedule.csv` (today and 2 days ahead), so a game can have up to 3 morning rows. **B should take the LAST `morning` row before puck drop as "the morning snapshot", and the last row of any kind before `start_utc` as the close.** I did not narrow it to one day; say if you want only today's slate recorded in the morning.
- `schedule.csv` is rewritten at 13:00 UTC by the nightly job and is the game list the hourly snapshots match against. A game postponed after 13:00 simply stops producing a close.
- Exit codes: 0 recorded, 1 odds call failed, 2 no key. **The hourly workflow must treat nonzero as non-fatal** (`continue-on-error`) so odds never block predictions (D68). The nightly job is untouched.
- The no-vig step removes each book's margin by simple proportional scaling. Two-way h2h only. If a book ever lists a third outcome (draw, 3-way), it is ignored; both home and away prices are still needed.
- `odds_raw/` is not in `.gitignore` (not my file). The test workflow commits nothing, so it is safe, but please add `odds_raw/` to `.gitignore`.
**Workflow `.github/workflows/odds_test.yml`:** manual button only (`workflow_dispatch`), `contents: read`, same Python and pinned requirements as nightly, passes the secret as `ODDS_API_KEY`, runs the fetch once, uploads `odds_raw/` as a private artifact named `odds-raw` for 90 days (`if: always()`). Commits nothing. **I did not add the hourly workflow and did not touch `nightly.yml`.** YAML parsed by eye only (no yaml library here): please let the first run be the syntax check.
**Tests** `tests/test_data_market_fetch.py`, 7, all on a saved fake response with no network: no-vig maths (hand value 0.53846, median of 3, a one-sided book ignored); matching by teams and time (accent and "St." spellings; an unknown team and a started game); append-only, byte-identical on a repeat, old rows untouched, no book name or price in the CSV; a failed call never prints the key; no key gives exit 2; the name table equals this season's 32 team ids; a good call saves the raw file outside `live/` and prints the counters. 187 pass in total.
**Not checked:** the real response shape, the real credit cost (500 a month is the plan; D68 expects about 12 calls a day, which is about 360 a month at 1 credit each), whether the API lists NHL games at all hours, and whether GitHub's servers can reach the API.
HANDOFF: user stores `ODDS_API_KEY`, runs odds_test, posts the log; then Manager decides on the hourly workflow.

## V5-A2 DONE: live update (`src/live_update.py`, D61)
**Command:** `python src/live_update.py` (optional `--today YYYY-MM-DD`; default today in New York). Needs the network, `requests`, and the package versions pinned in `live/shot_model/recipe.json`. It reads and writes only `live/`; nothing in `data/` is touched. One-time `--seed` filled `live/results.csv` for 2023-24 to 2025-26 from `games.parquet` (already done, 3,936 games); it refuses to overwrite.
**What one run does**
1. Asks the schedule API (`/v1/schedule/{date}`, one week per call) for games from 3 days before the newest game in `results.csv` (or the season's first day, `regularSeasonStartDate`, if there is no row for this season yet) up to 2 days ahead.
2. Takes regular-season games (`gameType` 2) with `gameState` `OFF` (official final) that are missing from `results.csv` or from `game_xg.csv`. Downloads each play-by-play with `download_games.fetch_json` (retries; 404 means skipped, tried again next night).
3. Parses with the same functions as the main pipeline: `build_games.parse_game` (stops on a tie, a non-final or a playoff game) and `parse_shots.parse_game` (same filters: no empty net, shootout or penalty shot). Scores the shots with `live/shot_model/`. Builds team-game rows with `build_game_xg.team_rows`, the same code as A1.
4. **Appends** to `live/results.csv` (game_id, game_date, season, home_id, away_id, home_win, end_type) and `live/game_xg.csv` (same 8 columns as A1, 5 decimals). Each file skips game ids it already holds, so a rerun never duplicates. Rows already written are never rewritten (append mode; the header is checked first and a changed layout stops the job). xG is written before results, so if a run dies between the two files, the next run repairs it.
5. Rewrites `live/schedule.csv`: `game_id, game_date, start_utc, home_id, away_id` for games not yet started (`FUT` or `PRE`) from today to 2 days ahead, sorted by start time. This file is a snapshot, not history: it is replaced each night, so a postponed game or a moved start time updates. `game_date` is the schedule's local date; `start_utc` is the puck-drop time to compare with the git commit time. For B3: filter to the day you predict; `game_date` also tells you which games are on the same date.
**First real run (done, committed):** 2026-27 is already underway (started 2026-09-29), so the first run backfilled it: **485 games, 970 team-game xG rows**, game dates 2026-09-29 to 2026-12-07, ids 2026020001 to 2026020485 with no gap. A second run added 0. Schedule ahead: 24 games (2026-12-08 to 12-10). Endings: 383 REG, 63 OT, 39 SO. Mean xG per team-game 2.875 (home 2.996, away 2.753). No duplicates; every game has 2 xG rows and one results row. Files: `results.csv` 4,421 games (3,936 + 485), `game_xg.csv` 8,842 rows, `schedule.csv` 24; **`live/` is 1.4 MB in total**, and the CSVs grow about 30 KB a week.
**Rerun and no-rewrite proof (real data, in a scratch copy first):** the 7,872 old xG rows are byte-identical after the backfill; second run changes no file.
**Tests (no network, no real model):** `tests/test_data_live_update.py`, 4: first run adds the games, xG (a home team's xg_for and xg_against checked by hand) and the schedule with only the not-yet-started games; a rerun leaves every file byte-identical; an old row (with a fake `XX` ending) is kept untouched and a crash between the two files is repaired; playoff games and games with no play-by-play are skipped. They use a saved real schedule response (`tests/fixtures/schedule_2026-12-07.json`, trimmed to 4 games) and fake play-by-play. 168 pass in total.
**Things to know (risks, not blockers)**
- The nightly job must run AFTER the last game of the night is final. Games ending after the job runs are caught next night (3-day lookback), but then the xG row exists later than the result, so B3's ratings for the next day's games must wait for the finished games or accept one day of lag. West-coast games end about 01:30 New York time, so I suggest the job runs about 09:00 New York (13:00 UTC). Intern's call.
- If the API marks a game final before the play-by-play is complete, the shots are short and xG is under-counted forever (rows are never changed). I only take `OFF`, which was `OFF` for every past game I saw, and I did not see a case of this in the 485 games.
- The model file reads the pinned package versions; the workflow must install from `requirements.txt`.
- `home_win` is written as `True`/`False` text, the same as the seed. Read it with pandas (it parses to bool).
- Shootout results: score includes the added goal, as in `games.parquet` (A1 note).
- A game with no shots at all would get two xG rows of 0. None among the 485.
- The schedule API is unofficial like the rest; I checked its field names on a real response (`gameWeek[].date`, `games[].id`, `gameType`, `gameState`, `startTimeUTC`, `homeTeam.id`, `awayTeam.id`, `regularSeasonStartDate`).
HANDOFF to Manager (B3 can start; Intern V5-I1 can wire the workflow around `python src/live_update.py`).

## V5-A1 DONE: game xG history and the frozen live shot model (D58, D59)
**1. `live/game_xg.csv`** (`python src/build_game_xg.py`, a few seconds)
- **7,872 rows** (3,936 games x 2), **423 KB**, CSV. Columns as asked: `game_id`, `game_date`, `season`, `team_id`, `opp_id`, `is_home`, `xg_for`, `xg_against` (5 decimals).
- Seasons 2023-24, 2024-25, 2025-26 only, 2,624 rows each. These are the only seasons with honest xG (D53, D59); 2021-22 and 2022-23 are left out on purpose.
- xG = step-forward `p_boost_cal` from `predictions_oos.parquet` (recipes train2021_cal2022, train2021-2022_cal2023, train2022-2023_cal2024). `xg_for` = xG of shots BY the team. A game with no shot for a side gets 0 (none happened).
- Checks in the build: every shot belongs to a game in `games.parquet`; every game has exactly 2 rows; total xG in the file equals total xG in the predictions (nothing lost or doubled).
- Mean xG for a team per game: 2.76 (2023-24), 2.75 (2024-25), 2.97 (2025-26). Home beats away every season by about 0.1 to 0.2.
- **Note:** `games.parquet` was read directly, not through `load_games_dev()`, because D58 made 2025-26 development data. The loader still hides 2025; the Intern's V4 guardrail may need loosening (not my file).
**2. Frozen live shot model** (`python src/live_shot_model.py`, `src/live_shot_model.py`)
- Recipe `train2023-2024_cal2025`: **train 152,660 shots** (2023 + 2024), **calibrate 72,525 shots** (2025). Same code path: `train_models.fit_lgbm` with the frozen `LGBM_PARAMS` (D12, 400 rounds, no tuning) and `fit_isotonic_by_group` on the rebound flag (D24).
- Saved to `live/shot_model/`: `lgbm.txt` (710 KB, LightGBM text model) and `recipe.json` (9 KB: recipe name, seasons, row counts, LightGBM settings, both isotonic curves, package versions lightgbm 4.7.0, scikit-learn 1.9.1, numpy 2.5.5, pandas 3.1.2). **Total 719 KB.** No pickles.
- `load(dir)` returns `predict(shots_df) -> p_boost_cal`. The isotonic curves are applied with `np.interp`, which equals sklearn's "clip" mode. A test checks the loaded model matches `run_recipe` to 1e-9 on fake shots.
- **ECE on the 2025 calibration shots: 0.00000** (under 0.010, passes the sanity check). Read it carefully: the isotonic curves were fitted on those same shots, so a near-zero value is guaranteed and says little.
- **A more honest check (not saved, not a test):** I fitted the isotonic on the first half of 2025 by date and scored the second half. ECE **0.00455** calibrated vs 0.00536 for the raw boost scores. Also under 0.010.
- Package versions are pinned in `recipe.json`. LightGBM text models can differ slightly across versions, so the nightly job (A2) must install the same versions.
**Tests:** `tests/test_data_live_shot_model.py` (1) and `tests/test_data_build_game_xg.py` (1). 149 pass in total.
**For the Manager to commit:** nothing extra. `live/` is not git-ignored; I committed `live/game_xg.csv` and `live/shot_model/` with this task. Raw `data/` stays out.
HANDOFF to Manager (B1 and B2 can use `live/game_xg.csv`).

## V4-A2 DONE: rung 1, Elo (`src/game_elo.py`, D50)
Command: `python src/game_elo.py` (about 1 second). Reads games ONLY through `build_games.load_games_dev()`, so 2025-26 results are never in memory; nothing from 2025-26 is predicted or printed. Scoring uses the Intern's `game_eval.py` as is.
**Method (standard Elo, no goal margin):** every team starts at 1500. `p_home = 1 / (1 + 10^(-(r_home + HOME - r_away) / 400))`. After the game `r_home += K x (home_win - p_home)` and `r_away -= the same`. At the first game of each new season every rating moves REVERT of the way back to 1500. A team that is new to the data (Utah, 2024-25) starts at 1500. A team plays once a day, so a game's two ratings only changed on earlier dates. OT and SO wins count as wins.
**Fit, 2021-22 and 2022-23 games only (2,624 games), 384 combinations, log loss:**
- Grid: K in {2, 4, 6, 8, 10, 12, 16, 20}; HOME in {0, 10, 20, 30, 40, 50, 60, 70}; REVERT in {0, 0.1, 0.2, 0.3, 0.4, 0.5}. Full grid saved to `data/processed/elo_grid.csv` (git-ignored).
- Best log loss for each value (others free): K: 2 0.67694, 4 0.66935, 6 0.66516, 8 0.66279, 10 0.66135, 12 0.66056, **16 0.66026**, 20 0.66105. HOME: 0 0.66225, 10 0.66085, **20 0.66026**, 30 0.66046, 40 0.66147, 50 0.66327, 60 0.66586, 70 0.66922. REVERT: 0 0.66102, 0.1 0.66073, 0.2 0.66044, 0.3 0.66028, **0.4 0.66026**, 0.5 0.66036.
- Top 5: (K16, HOME20, REVERT0.4) 0.66026; (16, 20, 0.3) 0.66028; (16, 20, 0.5) 0.66036; (16, 20, 0.2) 0.66044; (16, 30, 0.4) 0.66046.
- **WINNER: K = 16, HOME = 20, REVERT = 0.4.** Inside the grid on every setting (no edge). The surface is flat near the top (REVERT 0.2 to 0.5 differ by 0.0002), so the exact winner is not fragile. HOME 20 Elo points is about 53% for two equal teams, close to the real home rate. Fit-period baseline (always the home-win rate 0.5301): 0.69133. Settings are now frozen.
**Forward run:** one pass through 2021-22 to 2024-25 with the frozen settings, each game predicted before its result updates the ratings. Wrote `data/processed/pred_elo.parquet` (`game_id`, `p_home`), 2,624 rows, 2023-24 and 2024-25 only.
**2024-25 validation numbers from `game_eval.py` (1,312 games, home won 56.25%):**
| | Elo | baseline (always 0.5338) |
|---|---|---|
| log loss | **0.67284** | 0.68698 |
| Brier | 0.24006 | 0.24692 |
- Baseline minus Elo log loss: **+0.01413**, 95% bootstrap range (2,000 resamples, seed 42) +0.00231 to +0.02697. Entirely above 0, so Elo beats the baseline on 2024-25.
- Calibration slope **0.775** (under 1: overconfident; D51's final-test band is 0.8 to 1.2, and this is just under it). Predictions run from 0.189 to 0.856, mean 0.5264. K = 16 swings ratings a lot; a lower K would calm the slope but the fit period preferred 16. I did not retune to the validation numbers.
- For context, 2023-24 (also forward, never in the fit): Elo 0.66609 vs baseline 0.69000, gap +0.02391 (+0.01046 to +0.03696), slope 0.872.
**Which baseline? (Manager please confirm):** D51 says "taken from the training games". For 2024-25 I used ALL earlier games (2021-22 to 2023-24, rate 0.5338). Using only 2023-24 (rate 0.5412) gives baseline log loss 0.68623 and gap +0.01339. Both lead to the same reading. Tell me which one the report should use.
**Leak checks I ran on the real data (not committed, all clean):** (1) shuffling the outcomes inside each season gives log loss 0.69874, worse than the baseline 0.68979, so there is no hidden signal; (2) flipping EVERY result from 2024-01-01 on changes no earlier prediction (largest change 0.0); (3) final rating spread: sd 65 Elo points, 1306 to 1617, believable for the NHL.
**Tests:** `tests/test_data_game_elo.py`, 8 pass (115 in total): equal teams give 0.5; home bonus lifts home; a home win raises home and lowers away by exactly K x 0.5; an away win does the opposite; the rating total stays at 4 x 1500 inside a season; a new season moves ratings back by the REVERT share (exact value); changing later results never moves earlier predictions; input row order does not matter.
**Notes:** the rating total is constant while the set of teams is fixed. A new team (Utah) enters at 1500, and Arizona's rating stays stored but unused. Elo ignores scores, rest, travel and players, by design: it is rung 1. Ratings can be carried through 2025-26 later by calling `run_elo` on the full table; I have not done that.
HANDOFF to Manager (rung 1 done; B's rungs 2 and 3 compare against `pred_elo.parquet`).

## V4-A1 DONE: `src/build_games.py` -> `data/processed/games.parquet` (D50)
Command: `python src/build_games.py` (a few seconds). 6,560 games, 1,312 per season, 2021 to 2025 (season = starting year), 32 teams a season, no repeats, no ties. Same game ids as `shots.parquet` (checked). Sorted by date then id.
**Real field names (checked on a real game, then surveyed over all 6,560 files; none missing, nothing to stop for):**
| need | real field | notes |
|---|---|---|
| game id | `id` | 10 digits, kept as text like `shots.parquet` |
| season | `season` | `20242025`; we store the starting year |
| game date | `gameDate` | local date, `YYYY-MM-DD` (also `startTimeUTC`, not used). Several games share a date |
| home / away team id | `homeTeam.id`, `awayTeam.id` | |
| abbreviation | `homeTeam.abbrev`, `awayTeam.abbrev` | e.g. BUF, NJD. Not stored in the table (your column list has none); Elo and the rest use ids |
| final score | `homeTeam.score`, `awayTeam.score` | present in all 6,560 |
| how it ended | `gameOutcome.lastPeriodType` | `REG` 5,101, `OT` 984, `SO` 475 |
| finished | `gameState` | `OFF` = official final, in all 6,560 |
| regular season | `gameType` | 2 in all 6,560 |
**Columns, exactly as asked:** `game_id`, `season`, `game_date`, `home_id`, `away_id`, `home_goals`, `away_goals`, `end_type` (REG, OT, SO), `home_win` (bool; OT and SO count).
**Printed per season** (2021 to 2024; 2025-26 shows the game count only, 1,312, no outcomes):
| season | games | home-win rate | OT | SO |
|---|---|---|---|---|
| 2021-22 | 1,312 | 53.7% | 14.2% | 7.8% |
| 2022-23 | 1,312 | 52.4% | 15.8% | 7.2% |
| 2023-24 | 1,312 | 54.1% | 14.5% | 6.2% |
| 2024-25 | 1,312 | 56.2% | 14.8% | 5.9% |
| 2025-26 | 1,312 | not shown (held out) | not shown | not shown |
**Asserts in the build (stop on failure):** each game is regular season, final, a known ending, and not tied; ids unique; exactly 1,312 games a season.
**Things the later rungs need to know:**
- Shootout scores include ONE added goal for the winner. Every OT and SO game is decided by exactly one goal (checked on all 1,459). So for the Poisson rung (B2), the score of an SO game is NOT goals scored in play (the real in-play score is a tie), and OT scores include the overtime goal.
- Home-win rate is 52% to 56% a year, so the baseline (always the training home-win rate) is already about 54%.
- Same-day games exist, so "only games on earlier dates" means strictly earlier `game_date`, not earlier `game_id`.
**Held-out hygiene (hard rule):** the file holds 2025-26 results, by design, because the final test needs them. To keep them out of memory I added `load_games_dev()` (parquet filter `season < 2025`, same idea as `split.load_dev()`). **Please tell Intern, Engineer B and me to read games only through it until the final test is approved**, and add a guardrail. I read the 2025-26 raw files to build the table (unavoidable) and printed nothing from them but the count.
**Contracts:** `games.parquet` is not in `docs/TEAM.md`. Please log it as contract 5 (Engineer A writes it).
**Tests:** `tests/test_data_build_games.py`, 8 cases: one fake game each for REG home win, OT away win (counts as a home loss), SO home win; ties, unfinished, playoff and unknown endings all stop the build; the dev loader never returns 2025. 114 pass, 1 skipped (not mine).
HANDOFF to Manager (V4-A2 waits for I1, `game_eval.py`).

## V3-A3 DONE: `src/export_sim_shots.py` -> `data/processed/sim_shots.csv` (D47)
Command: `python src/export_sim_shots.py` (a few seconds). 4,904 rows, no empty cells. Reads positions and the existing `p_boost_cal`; runs no model.
| group | shots | goals | sum of xG |
|---|---|---|---|
| leafs | 2,638 | 271 | 277.1 |
| average | 2,266 | 236 | 250.3 |
- **Leafs** = every 2025-26 shot in `predictions_oos.parquet` with `defending_team_id == 10`: 2,638, and its goals (271) and xG (277.1) equal the Leafs 2025-26 row of the team split (section 11). The script asserts the count against the predictions.
- **Average** = 2,266 shots, drawn at random from all 72,525 shots of 2025-26 (`DataFrame.sample`, seed 42, no repeats, sorted by `shot_id` first, so the draw repeats exactly). 2,266 is read from `team_split.parquet`: mean shots allowed per team in 2025-26 (2,266.4), rounded. It is drawn from ALL shots, so it can include shots against the Leafs. (This is as D47 wrote it.)
- **How `shot_id` really works:** it is `game_id-counter` (e.g. `2025020001-0007`), a running count of the shots that PASS the filters in that game, not the API `eventId`. So a join on a raw id is not possible. I added an opt-in flag `keep_xy=False` to `parse_shots.parse_game`. When off (the default, and in `build_table`) the rows are exactly as before. When on, the rows also carry `_x`, `_y` (raw rink spot) and `_target` (which net was attacked). The export reruns that same function on the 1,312 raw 2025-26 games, so every `shot_id` is by construction the one in `shots.parquet`. I rebuilt `shots.parquet` with the changed parser: still 389,191 rows and 21 columns. A test checks the new columns appear only when asked.
- **Flip:** `x' = target * x`, `y' = target * y`, where `target` is +1 or -1 (the net the shooter attacks, same logic as `parse_shots.py`). That is a 180-degree turn, not a mirror, so left and right stay as the shooter sees them. Every shot then attacks the net at x = +89.
- **Checks that stop the export if wrong (all passed):** for every shot, the distance from (x', y') to (89, 0) equals the table's `distance` to within 0.01 ft; `is_goal` from the raw files equals the one in the predictions; every chosen shot has a spot.
- **Columns, exactly as asked:** `group`, `x`, `y`, `xg`, `is_goal` (0 or 1), `game_date`, `order`. `order` runs 1 to n within each group, sorted by game date, then game id, then game time (games on the same date are ordered by id, which is arbitrary but fixed). No shot id column, so the CSV is not tied to a row in the table; say so if you want one.
- **For Engineer B (Blender):** coordinates are whole feet. After the flip, x runs from -95 to +99 and y from -42 to +42 (rink is 200 by 85 ft). x above 89 means the shot came from BEHIND the goal line (x up to 99), and negative x means a long shot from the shooter's own half. Median distance: Leafs 31.9 ft, average 30.9 ft. Goals come from closer in (median 19.7 ft Leafs, 15.1 ft average).
- **Tests:** 4 new, 97 pass in total. `tests/test_data_export_sim.py` (3): a shot at the minus net is rotated to the plus net with its distance kept, both groups are built in time order with every shot at +x and the seed 42 draw repeats, a spot that disagrees with the table's distance stops the export. `tests/test_data_parse.py` (1): `keep_xy`.
- **Hygiene:** the 2025-26 rows are read for positions only, per D47. The shot model and the final-test result are untouched. The file lives in `data/processed/` (git-ignored), as your spec said.
HANDOFF to Manager (V3-B2 can start).

## V3-A2 DONE: `src/team_split.py` (D43), goalie vs defense split
Command: `python src/team_split.py` (about 5 seconds). Reads ONLY `predictions_oos.parquet` (2023 to 2025, `p_boost_cal`). Pieces exactly as D43, per season: volume = (N - Nbar) x gbar; quality = r x xGA - N x gbar; goalie = GA - r x xGA; total = GA - Nbar x gbar. An assert in `build_split` checks volume + quality + goalie = total on every row (it ran: biggest gap 3e-14). Goalie luck range = +/- 1.96 x r x sqrt(sum p(1-p)). Ranks: 1 = fewest goals added, within season, for volume, quality, goalie, total (and `rank_defense` for the chart's x-axis). Positive = MORE goals against = worse.
- **Team names:** real field `homeTeam.abbrev` / `awayTeam.abbrev` (id in `.id`), checked on a real game. Names are keyed by (season, id) because Arizona is id 53 in 2023 and Utah is id 59 from 2024. Toronto = id 10 in all three seasons. 32 teams in each season (asserted).
- **Files:** `data/processed/team_split.parquet` (96 rows, git-ignored; columns season, team_id, team, N, xGA, GA, volume, quality, goalie, total, goalie_low, goalie_high, defense, and the five rank columns); `reports/team_split_leafs.csv` (3 Leafs rows + a 3-season total row, untracked, yours to commit); `reports/team_split.png` (untracked).
- **Chart:** one panel, 96 grey dots (x = defense = volume + quality, y = goalie piece), Leafs three dots in blue with a goalie luck bar and a season label, dashed lines at 0, both axis labels say "positive = MORE goals against (worse)", corner notes "good defense, good goalie" (bottom left) and "bad defense, bad goalie" (top right).
- **Tests:** `tests/test_goalie_team_split.py`, 6 pass (91 total): (1) pieces add up on a messy league and the league sums to 0; (2) three identical teams give all zeros; (3) a team with average shots and quality and 5 extra goals gets volume 0, quality 0, goalie +5 x 31/32 = +4.84 (see note); (4) double shots moves only volume, harder shots scored as predicted move only quality; (5) rank 1 = fewest goals, luck range brackets the piece; (6) Leafs 3-season total adds the seasons and combines the range in quadrature.
- **Note on test 3:** your spec said goalie = +5 exactly. It cannot be: the league average (r) includes the team itself, so with 32 teams the piece is 5 x 31/32 = 4.84 and each other team gets -5/32. I tested that exact value. D43's formulas are unchanged.

**Leafs (goals above average, positive = more goals against; rank out of 32, 1 = best):**
| season | shots | goals against | volume | quality | goalie (luck range) | total | ranks: vol / qual / goalie / total |
|---|---|---|---|---|---|---|---|
| 2023-24 | 2,429 | 246 | -3.8 | +3.2 | +8.4 (-20.0 to +36.8) | +7.8 | 16 / 23 / 23 / 20 |
| 2024-25 | 2,386 | 209 | +8.4 | -7.2 | -22.5 (-49.8 to +4.7) | -21.3 | 25 / 8 / 4 / 7 |
| 2025-26 | 2,638 | 271 | +38.8 | -6.6 | +2.2 (-26.3 to +30.6) | +34.4 | 32 / 6 / 17 / 30 |
| 3 seasons | 7,453 | 726 | +43.4 | -10.6 | -11.9 (-60.5 to +36.6) | +20.8 | n/a |
(3-season range: pieces added up; goalie range combined as the square root of summed squares. Computed by the script and written to the CSV.)

**Plain reading for the Leafs:**
- Over three seasons the Leafs allowed about 21 goals more than an average team. That comes from SHOT VOLUME (+43), partly offset by easier-than-average shot quality (-11) and a slightly good goalie piece (-12).
- 2025-26 volume is the worst in the league (32 of 32, +38.8 goals, 2,638 shots). Their shot quality allowed was good (6th). Goalie piece about average (17th).
- The goalie piece never clears its luck range in any season, nor over three seasons (-60.5 to +36.6). So this split does not say the goaltending was bad. It points at the volume of shots allowed, which is defense, not goalie.
- League picture, for scale: the biggest single pieces in any season are about 35 to 50 goals (goalie best: WPG -40.9 in 2023, worst PHI +51.2 in 2024).

**Compare with report section 6 (goalie table):** the goalie piece uses the league ratio r = goals / xG, section 6 subtracts each season's league mean GSAx. Leafs goalie piece vs section 6 "vs average goalie" (same sign): 2023 +8.4 vs +7.5, 2024 -22.5 vs -25.8, 2025 +2.2 vs +0.1; three seasons -11.9 vs -18.2. They agree on sign and story, but differ by up to 3.3 goals a season and 6.3 over three seasons. Reason: r is the league's raw goals/xG, while section 6 uses a precision-weighted league mean (D26). Both are fair; the report should name which one it quotes.
**Limits to state:** shots on goal only (no missed or blocked shots, so "volume" is volume of shots that reach the goalie). Score effects: a team that leads allows more shots, so volume is not purely defense. The model sees only pre-shot facts, so a defense that makes shooters take worse shots no one recorded is invisible. Defense and goalie can blur (a goalie who rebounds poorly creates volume and quality). The goalie piece has a luck range; volume and quality have none (D43).
**For the Intern (V3-I2):** facts to guard, true now: 96 rows; each season has exactly 32 distinct `team_id` and 32 distinct `team`; |volume + quality + goalie - total| < 1e-9 on every row; each piece (volume, quality, goalie, total) sums to 0 across the 32 teams within a season (to 1e-6); ranks run 1 to 32 with no gaps unless there are ties; Toronto (id 10) has exactly 3 rows.
HANDOFF to Manager (V3-M2), then Intern V3-I2.

## V3-A1 DONE (Manager chose option 1: higher `target_accept`, same model and priors)
**Fit checks (D41). Honest record of every attempt, seed 42, 4 chains, 2,000 tune, 2,000 draws, nothing else changed:**
| `target_accept` | divergences | max R-hat | min bulk ESS | result |
|---|---|---|---|---|
| 0.80 (default, first run) | 205 | 1.007 | 555 | FAIL |
| 0.95 | 2 | 1.004 | 1033 | FAIL (needs 0) |
| **0.99** | **0** | **1.003** | **1007** | **PASS** |
The table below comes from the 0.99 fit. `fit_hier` now defaults to `target_accept=0.95`; `main` tries 0.95, then 0.99, prints both, and stops only if both fail. **Engineer B: for any fit, pass `target_accept=0.99` (`TARGET_ACCEPTS[1]`) and run `fit_checks`; 0.95 had 2 divergences on the full data.**
Command: `python src/goalie_hier.py` (about 10 seconds). Writes `data/processed/goalie_hier.parquet` (299 rows, git-ignored) and `reports/leafs_goalies_hier.csv` (untracked, yours to commit).

**How much goalies differ, in goals above average per 100 shots (95% range):**
- `tau_career` (steady skill between goalies): 0.343 (0.029 to 0.614). About 3.4 goals per 1,000 shots.
- `tau_season` (one-year ups and downs): 0.470 (0.138 to 0.725). About 4.7 goals per 1,000 shots.
- Plain reading: a goalie's year-to-year swing is as big as, or bigger than, the steady gap between goalies. And the career spread is not pinned down well (its range reaches almost 0). So one season says little about who is good. Many "good" and "bad" seasons are just a season of luck.

**Hierarchical vs current ranks (500+ shots):**
| season | ranked goalies | Spearman | move 15+ places |
|---|---|---|---|
| 2023 | 66 | 0.905 | 5 |
| 2024 | 62 | 0.958 | 2 |
| 2025 | 65 | 0.929 | 4 |
Goalies who move 15+ (move > 0 = hierarchical ranks them worse; goals above average, current then hierarchical):
Vasilevskiy 2023 56 to 25 (-2.6 to +1.6); Thompson 2023 41 to 14 (-0.6 to +3.2); Sorokin 2023 26 to 9 (+1.0 to +4.3); Mrazek 2023 13 to 28 (+3.4 to +1.4); Primeau 2023 25 to 41 (+1.2 to -0.3); Swayman 2024 55 to 36 (-5.2 to -0.2); Soderblom 2024 26 to 43 (+1.4 to -1.2); Hellebuyck 2025 38 to 9 (-0.5 to +4.2); Ullmark 2025 50 to 34 (-2.1 to +0.6); Stolarz 2025 36 to 21 (-0.3 to +2.1); Grubauer 2025 23 to 42 (+2.6 to +0.2). The pattern is simple: a goalie with a strong other season is pulled up in a weak one (Hellebuyck, Vasilevskiy, Swayman), and a goalie with one hot year is pulled back (Mrazek, Soderblom, Grubauer).

**Leafs, current method vs hierarchical (goals above the average goalie, 95% range, rank among 500+ shot goalies):**
| goalie | season | current | hierarchical |
|---|---|---|---|
| Ilya Samsonov | 2023 | -4.6 (-14.9 to +5.7), 64 | -5.3 (-16.1 to +4.9), 63 |
| Joseph Woll | 2023 | +1.2 (-6.5 to +8.9), 24 | +1.6 (-5.8 to +9.3), 26 |
| Martin Jones | 2023 | +0.3 (-5.6 to +6.3), 36 | +0.3 (-5.8 to +6.7), 35 |
| Anthony Stolarz | 2024 | +10.0 (-1.5 to +21.5), 8 | +7.5 (-1.6 to +17.2), 7 |
| Joseph Woll | 2024 | +5.4 (-8.6 to +19.3), 17 | +3.7 (-7.3 to +15.2), 16 |
| Anthony Stolarz | 2025 | -0.3 (-8.9 to +8.3), 36 | +2.1 (-5.8 to +9.8), 21 |
| Joseph Woll | 2025 | -0.9 (-14.2 to +12.3), 44 | +0.6 (-11.0 to +11.8), 35 |
| Dennis Hildeby | 2025 | +2.6 (-4.3 to +9.5), 22 | +1.7 (-4.2 to +7.7), 27 |
| Hildeby 2024, Murray 2024, Primeau 2025, Akhtyamov 2025 | too few shots to rank | about 0, all ranges include 0 | |
**No Leafs verdict changes: every range includes average under both methods.** Hierarchical ranges are a little narrower for goalies with 3 seasons (Stolarz 2024: 23.0 wide to 18.8 wide, Woll 2025: 26.5 to 22.8).

**Career levels (goals above average per 1,000 shots, 95% range):** Woll +1.1 (-4.5 to +7.7); Stolarz +3.7 (-2.1 to +12.2); Samsonov -2.3 (-9.8 to +3.6); Hildeby +0.8 (-5.9 to +8.3). All four include 0. Stolarz has the best central number and Samsonov the worst, but the ranges overlap heavily.

**Plain answer for the Leafs:** the hierarchical model says the same thing as the current table: no Leafs goalie is clearly good or clearly bad, by season or by career. It does shift Stolarz 2025 from slightly below average (-0.3) to slightly above (+2.1), because his strong 2024 counts.
**Limits:** the shot-noise `se` is treated as known. Goalies on two teams in one season are one row. Career is treated as fixed across 2023 to 2025. The `tau_career` range is wide (0.03 to 0.61), so the "steady skill" spread is itself uncertain. The prediction test (does this model forecast 2025 better?) is V3-B1's job, not mine.
Tests: `tests/test_goalie_hier.py`, 3 pass; 82 pass in total.
HANDOFF to Manager (V3-M1).

## V2-A3 DONE: goalie-level MoneyPuck comparison (D39, report-only)
Command: `python src/moneypuck_goalies.py` (new file; `goalie_eval.py` and `build_goalie_season` are UNCHANGED). Reads B's `moneypuck_converted.parquet` (2023 and 2024, 152,168 matched shots, asserts nothing else is in it). Runs `build_goalie_season` twice on the SAME shots: with our `p_boost_cal`, and with B's converted MoneyPuck number. Same 500-shot cutoff, same ranked goalies both ways (66 in 2023, 62 in 2024). Writes `reports/moneypuck_goalies_leafs.csv` (untracked).

**Rank agreement on goals above the average goalie (ranked goalies only):**
| season | ranked goalies | Spearman | move 15+ places |
|---|---|---|---|
| 2023 | 66 | 0.896 | 6 |
| 2024 | 62 | 0.960 | 0 |

**Goalies who move 15+ places** (move > 0 = MoneyPuck ranks them worse). All six are in 2023:
| goalie | shots | our rank | MoneyPuck rank | move | above avg ours | above avg MP |
|---|---|---|---|---|---|---|
| Alexandar Georgiev | 1765 | 61 | 21 | -40 | -4.0 | +1.5 |
| Andrei Vasilevskiy | 1477 | 54 | 38 | -16 | -2.5 | +0.1 |
| Stuart Skinner | 1549 | 12 | 27 | +15 | +3.8 | +0.9 |
| Elvis Merzlikins | 1262 | 41 | 59 | +18 | -0.7 | -2.7 |
| Petr Mrazek | 1719 | 13 | 32 | +19 | +3.3 | +0.7 |
| Samuel Montembeault | 1305 | 21 | 46 | +25 | +1.8 | -0.9 |
Most of these goalies sit in the middle of the pack, where a 2-to-4 goal gap is worth many places. The biggest gap in goals is Georgiev, 5.5 goals.

**Leafs goalies under both** (shrunk goals above the average goalie, 95% range, rank; only 2023 and 2024 exist here, the held-out season is not in the comparison):
| goalie | season | ours | MoneyPuck converted | verdict (both) |
|---|---|---|---|---|
| Ilya Samsonov | 2023 | -4.7 (-15.0 to +5.6), 64 of 66 | -4.0 (-14.1 to +6.1), 62 | overlaps average |
| Joseph Woll | 2023 | +1.2 (-6.5 to +9.0), 24 | +1.7 (-6.0 to +9.4), 17 | overlaps average |
| Martin Jones | 2023 | +0.4 (-5.6 to +6.4), 36 | +0.8 (-5.1 to +6.7), 31 | overlaps average |
| Anthony Stolarz | 2024 | +10.0 (-1.4 to +21.4), 8 of 62 | +10.0 (-1.6 to +21.6), 6 | overlaps average |
| Joseph Woll | 2024 | +5.6 (-8.2 to +19.4), 17 | +8.2 (-5.9 to +22.3), 13 | overlaps average |
| Dennis Hildeby | 2024 | -0.4, unranked | -0.6, unranked | too few shots |
| Matt Murray | 2024 | -0.1, unranked | -0.1, unranked | too few shots |
**0 of 7 Leafs verdicts change.** Largest Leafs shift: Woll 2024, 2.6 goals (+5.6 to +8.2); largest rank shift 7 places (Woll 2023). Leafs goals-above-average differ by 0.0 to 2.6 goals between the two models. Samsonov is last-ish and Stolarz near the top under both.

**League numbers per run (goals per 100 shots):** league mean ours -0.534 (2023), -0.383 (2024); MoneyPuck -0.622, -0.375. True-skill spread (sd) ours 0.597, 0.840; MoneyPuck 0.592, 0.888. Nearly the same spread, so the two models see about the same amount of real goalie skill.

**Plain reading:** the two shot models give nearly the same goalie ranking. Agreement is very high in 2024 (0.96, nobody moves 15 places) and good in 2023 (0.90, six goalies move). Changing the shot model does not change the Leafs answer.

**Limits to state in the report:**
- Matched shots only (99.5% to 99.9% of ours), so these numbers sit a hair off the official table. The Leafs numbers on matched shots match the official ones to within 0.2 goal (a handful of shots drops out, e.g. Samsonov 1083 vs 1085; the biggest gap is Woll 2024, +5.6 here vs +5.4 official).
- 2023 is where the models differ most. Our 2023 predictions come from a model trained on ONE season (D23), which is noisier, and MoneyPuck may have been trained on these very seasons. MoneyPuck also scores better on log loss at shot level (B2). So a disagreement here does not mean ours is right, and "agree" does not prove either is right.
- Two seasons only, so there are no 2025 numbers. The held-out season was not loaded (the converted file holds only 2023 and 2024 and the script asserts it).
- Goalie ranges are 95% ranges from the same shrinkage in both runs; "move 15+" ignores those ranges, which are 20 to 30 goals wide for most goalies. A move of 15 places can sit well inside the noise.
- Guardrail note: the Intern's test bans the literal text of the held-out year in MoneyPuck source files. My comments in `download_moneypuck.py` and `moneypuck_match.py` had it, so I reworded them ("the held-out season"). Behaviour did not change. I did not touch `test_guardrails.py`.
- Tests: `compare_ranks` is covered (identical = Spearman 1 and no movers; reversed order = Spearman -1 and 6 of 20 move 15+). 79 pass in total.
HANDOFF to Manager (V2-M2).

## V2-A2 DONE: MoneyPuck data, field check, matching (D39)
**Match rate is far above the 95% line. No stop needed.**
| season | our shots | matched | rate | our goals (matched) | MoneyPuck goals (matched) | `is_goal` disagrees |
|---|---|---|---|---|---|---|
| 2022 (fit only) | 81,508 | 81,442 | 99.92% | 7,787 | 7,787 | 0 |
| 2023 | 78,994 | 78,839 | 99.80% | 7,619 | 7,619 | 0 |
| 2024 | 73,666 | 73,329 | 99.54% | 7,351 | 7,352 | 1 |
Goal counts agree on 233,610 matched shots except ONE shot in 2024. 3 MoneyPuck shots in 2022 had no shooter id and were dropped (cannot be matched).
- **Download:** `src/download_moneypuck.py`, 2022, 2023, 2024 only (2025 never requested), the three files the MoneyPuck data page lists, one request each, 69 MB each, in `data/external/moneypuck/` (ignored by git). Resumable.
- **Fields:** checked against a real file, written under "MoneyPuck" in `docs/api-field-notes.md` (the file you asked me to put it in). Nothing missing. Key facts: `time` is seconds since GAME start (same as our `game_seconds`); `game_id` is the last 5 digits of ours; `event` is SHOT, GOAL or MISS, no blocked shots; period 5 is the shootout; playoffs have game ids from 30001.
- **Terms:** free for non-commercial use and journalists; "clearly credit MoneyPuck.com in all cases where you are showing anything using our data as an input"; non-approved scraping gets blocked, so only the listed files are fetched. This project is non-commercial. The report must carry the credit line.
- **Matching** (`src/moneypuck_match.py`, one command): their on-goal regular-season shots (no empty net, no shootout, shooter present) matched to our shots on (game, period, seconds, shooter). When several shots share that key (rebounds in one second) the n-th pairs with the n-th, so no shot matches twice. It stops with an error if any season falls under 95%.
- **Output:** `data/processed/moneypuck_matched.parquet`, 233,610 rows, 2022 to 2024. Columns: `shot_id`, `game_id`, `season`, `is_goal`, `goalie_id`, `defending_team_id`, `mp_is_goal`, `mp_xgoal`, `p_boost_cal`. The three extra id columns are so V2-A3 can feed `build_goalie_season` without another join. `p_boost_cal` is filled for 2023 and 2024 and empty for 2022 (81,442 rows), as asked. No duplicate `shot_id`s.
- **Reading 2025:** none. Our shots come from `split.load_dev()`. Predictions are read with `filters=[("season", "in", [2023, 2024])]` inside the parquet read.
- **For B's conversion:** MoneyPuck raw xG averages 0.075, 0.072, 0.072 (2022-2024) while the on-goal goal rate is 0.096, 0.097, 0.100. Raw xG is not on our footing, as D39 expected.
- **Tests:** `tests/test_data_moneypuck_match.py`, 4 tests (exact match, unmatched shot left out, wrong shooter or time does not match, no double matching in a one-second pile-up). 73 pass in total.
HANDOFF to Manager (V2-B2 can start; V2-A3 waits for B2).

## V2-A1 DONE: `src/shooter_skill.py` (D37)
- `add_shooter_skill(df, league_rate)` returns a copy of the frame plus `shooter_skill` = (past goals + 100 x league_rate) / (past shots + 100). K = 100 is a constant at the top of the file. Pure function: no file reads, nothing written, `shots.parquet` and contract 1 untouched.
- "Past" = same shooter, game_date strictly before this shot's date (same game and same day left out). Earlier seasons count if they are in the frame you pass. No past = exactly `league_rate`. Built as a per-shooter-per-day running total minus the day itself, so row order cannot matter.
- Tests, `tests/test_data_shooter_skill.py`, 6 pass (64 total): no past = league rate; 10 past shots with 2 goals = (2+10)/110; same-day shots do not count; changing later-game and same-day outcomes does not move earlier values; shuffled rows give the same values; the input frame is not changed and shooters do not mix.
- Needs `game_date` as ISO text (it is, "YYYY-MM-DD"). Caller must pass `league_rate` from training seasons only (2021+2022 goal rate is 0.0943, read through `split.load_dev()`, so 2025 was never loaded).
- **2024 shots by shooter history** (73,666 shots, history counted from 2021 on, in the dev frame):
  - 0 past shots: 197 (0.3%)
  - 1 to 99 past shots: 6,926 (9.4%)
  - 100+ past shots: 66,543 (90.3%)
  - `shooter_skill` on 2024: no nulls, min 0.037, median 0.100, max 0.191.
  - Side note for the 2021 weak spot: only 2.5% of 2021 shots have no past at all (a shooter's first game), but history is thin for most of 2021, so the feature is close to the league rate there.
HANDOFF to Manager (V2-B1 can start).

## A11 DONE (D33): `league_rank` now ranks on goals above the average goalie
1. `build_goalie_season` computes `above_avg = gsax_shrunk - league_mean_gsax` (plus `above_low`, `above_high`) and `rank_above_average()` ranks on it. Same 500 cutoff, ties share a rank, rank restarts each season. One small function, used by the build.
2. `reports/leafs_goalies.csv` now has `above_avg`, `above_low`, `above_high` (the numbers the chart plots). The chart and the verdicts read the same columns now. `goalie_season.parquet` still has exactly the 11 contract columns; the new ones are helpers and are dropped on write.
3. Tests (12 in `test_goalie_eval.py`, 58 pass overall): same goals above average but different workloads get the same rank (and the old way would not have); goalies under the cutoff get no rank.
4. Reran `python src/goalie_eval.py`. Ranked counts unchanged: 66 (2023), 62 (2024), 65 (2025).

### New Leafs table (goals above the average goalie, shrunk, 95% range; rank among 500+ shot goalies)
| goalie | season | Toronto shots | above avg | 95% range | rank | verdict |
|---|---|---|---|---|---|---|
| Joseph Woll | 2023 | 770 | +1.2 | -6.5 to +8.9 | 24 of 66 | overlaps average |
| Martin Jones | 2023 | 574 | +0.3 | -5.6 to +6.3 | 36 of 66 | overlaps average |
| Ilya Samsonov | 2023 | 1085 | -4.6 | -14.9 to +5.7 | 64 of 66 | overlaps average |
| Anthony Stolarz | 2024 | 955 | +10.0 | -1.5 to +21.5 | 8 of 62 | overlaps average |
| Joseph Woll | 2024 | 1216 | +5.4 | -8.6 to +19.3 | 17 of 62 | overlaps average |
| Matt Murray | 2024 | 58 | -0.1 | -1.0 to +0.8 | none | too few shots |
| Dennis Hildeby | 2024 | 157 | -0.4 | -2.9 to +2.0 | none | too few shots |
| Dennis Hildeby | 2025 | 548 | +2.6 | -4.3 to +9.5 | 22 of 65 | overlaps average |
| Anthony Stolarz | 2025 | 708 | -0.3 | -8.9 to +8.3 | 36 of 65 | overlaps average |
| Joseph Woll | 2025 | 1220 | -0.9 | -14.2 to +12.3 | 44 of 65 | overlaps average |
| Cayden Primeau | 2025 | 80 | -0.4 | -1.5 to +0.8 | none | too few shots |
| Artur Akhtyamov | 2025 | 82 | -0.0 | -1.2 to +1.1 | none | too few shots |
Changed vs the old table: ranks only. Samsonov 60 to 64, Stolarz 2024 5 to 8, Jones 18 to 36, Woll 2023 19 to 24, Woll 2024 18 to 17, Hildeby 28 to 22, Woll 2025 36 to 44, Stolarz 2025 41 to 36. Unchanged: verdicts (all "overlaps average"), raw and shrunk GSAx, team table, three-season Toronto row (+18.2, -29.8 to +66.1). Report lines that quote old ranks ("5 of 62", "60 of 66") need the new numbers: Stolarz 2024 is now 8 of 62, Samsonov 2023 is 64 of 66.
`reports/goalie_ranking.png` regenerated (same picture, sorted on the same quantity as the rank now). Both reports files still untracked.
HANDOFF to Manager.

## A10 DONE: `reports/goalie_ranking.png` (D32)
- `python src/goalie_eval.py` now also writes it (`ranking_plot()` in `goalie_eval.py`, no new script, smoke test added, 53 tests pass).
- One panel per season (2023-24, 2024-25, 2025-26). Every ranked goalie (500+ shots): dot = shrunk GSAx, line = 95% range. Dashed red line = league average. Leafs goalies in dark blue, bold, with names (Leafs goalies with under 500 shots are not shown). Best at top.
- x-axis is "goals above the average goalie on the same workload", so the league average is ONE vertical line at 0 (in raw goals it would slant with workload).
- Reading it: most ranges cross the line. Only 3 goalie-seasons clear it (top of 2024-25 and 2025-26 panels). Every Leafs range crosses 0.

## FINDING (RESOLVED by A11 above): `league_rank` was workload-biased
- `league_rank` sorts by `gsax_shrunk` = goals vs the MODEL's expectation. A league-average goalie scores `league_mean_gsax` = mu x shots, not 0. mu is -0.51 per 100 shots in 2023, so busy average goalies rank worse than light-workload ones. Ranking on "goals above the average goalie" (`gsax_shrunk - league_mean_gsax`) removes that.
- Size of it: rank correlation between the two orders is 0.81 in 2023, 0.97 in 2024, 0.99 in 2025. In 2023 some goalies move up to 32 places.
- Leafs ranks, table rank vs rank above average: Jones 2023 18 vs 36 (of 66), Woll 2023 19 vs 24, Samsonov 2023 60 vs 64, Stolarz 2024 5 vs 8 (of 62), Woll 2024 18 vs 17, Hildeby 2025 28 vs 22 (of 65), Woll 2025 36 vs 44, Stolarz 2025 41 vs 36.
- Verdicts do NOT change (they already compare to the league mean). Raw and shrunk GSAx numbers do NOT change. Only the printed rank numbers change, and the report quotes some of them ("5 of 62", "60 of 66").
- The chart already sorts by goals above average, so it can differ a little from `league_rank`. Its panels show no rank numbers, so nothing contradicts on the page.
- **Recommend:** change `league_rank` to rank on goals above average (one line in `build_goalie_season`) and update the report's rank numbers from the rerun. I have not done it. Tell me yes or no.

## A9 DONE (D31 follow-ups)
1. `goalie_eval.py` prints the 3-season combined Toronto row (`leafs_combined()`), labelled, with a test (52 tests pass).
2. Samsonov 2023 wording fixed: his range (-20.5 to +0.1) includes his workload's average (about -5.6) comfortably, so it is plain "overlaps average".
Method and cutoff unchanged. HANDOFF to Manager for M7.

## DOING
- Nothing. V3-A1 complete.

## BLOCKED
- Nothing.

## Downloader hang (fix request 6): what I would do
- Likely cause: `requests` timeout is per socket read, not a total deadline. A server that drips bytes, or a stuck DNS lookup (not covered by any timeout), can stall one call forever at 0% CPU. A stalled blocking call also delays SIGTERM handling in Python.
- Done cheaply: split connect/read timeout.
- If it still hangs: run each request in a worker with a hard total deadline (`concurrent.futures` with `future.result(timeout=...)`, then skip and retry later), or use `curl --max-time` through `subprocess`. Not built. Data is complete, so not worth more time now.

## QUESTIONS (for Manager)
- None.

## REQUESTS
- **Manager:** B's fixtures may assume the old any-team rebound. Tell B the column means "same team, within 3 s" (D9).
- **Note on leak:** an earlier draft of this file (committed, commit 59d9d98) printed the 2025 goal rate. It is now removed from the file, but it is in git history. Manager decide if that matters. B has been told not to read the real file, and I do not know if B read my old status.
