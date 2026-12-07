# Engineer A status

## DONE
- **A1** Ran `src/inspect_one_game.py` on game 2024020001. Every field in the task list exists with the expected name:
  `xCoord`, `yCoord`, `shotType`, `goalieInNetId`, `shootingPlayerId` (goal events use `scoringPlayerId`), `situationCode`,
  `homeTeamDefendingSide`, `timeInPeriod`, `periodDescriptor`. No stop needed. Notes (already in `docs/api-field-notes.md`):
  - No `shootingTeamId`. Parser uses `details.eventOwnerTeamId`.
  - `situationCode` and `homeTeamDefendingSide` live on each play, not in `details` and not game-level.
  - A goal is its own event type (`goal`), not also `shot-on-goal`.
- **A2** Done earlier (before team setup): `download_games.py`. 6,560 raw files = 5 x 1,312 games, all in `data/raw/`.
- **A3** `parse_shots.py` rebuilt. Fixes made today (see Decisions below). Rows removed by filter, all 5 seasons:
  394,495 shot events seen, then removed: shootout 2,738, empty net 2,393, penalty shot 173, no coordinates 0. Kept 389,191.
- **A4** `check_shots.py` passes. Numbers:
  - Goal rate: 2021 9.29%, 2022 9.56%, 2023 9.65%, 2024 10.00%, 2025 10.44% (all in 7-11% band; slow rise each year, looks real, not a bug).
  - By distance: 0-15 ft 18.03%, 15-30 ft 13.80%, 30-50 ft 6.26%, 50+ ft 2.02%.
  - Rebound 17.61% vs non-rebound 9.21%.
  - Missing: only `shot_type` 0.02%. Nothing else.
  - Median distance: goals 17.8 ft, all shots 32.0 ft (net direction right).
  - Games per season: 1,312 each. Game ids all regular season (`02`).
- **A5** Tests in `tests/test_data_parse_shots.py` (renamed from `test_parse_shots.py` to match my file pattern). 11 pass.
- **A6** HANDOFF: `shots.parquet` is ready. Matches data contract 1 (21 columns, no extras, `shot_id` unique).

## Decisions I made (inside my own files, Manager please log or veto)
1. **season** was `20252026`. Contract says starting year. Now `2025`. B must use `season == 2025` for held-out.
2. **rebound** counted any team's shot in the last 3 s. 487 of 26,498 "rebounds" were a shot by the OTHER team (0.8% goal rate, not real rebounds). Now same-team only. Rebound rate: 17.61% vs 9.21%.
3. Filter counts now print (A3 asked for this).

## DOING
- Nothing. A7 waits for `predictions.parquet`.

## BLOCKED
- A7, A8: need `predictions.parquet` from Engineer B (B9).

## QUESTIONS (for Manager)
- Rebound window is 3 s, same team, no check for a whistle in between. OK for MVP, or tighten? (I say keep.)
- Goal rate climbs 9.3% to 10.4% over 5 seasons. Held-out 2025 is the highest. Model trained on older seasons may under-predict. Worth knowing for the pass line. I have not touched 2025 for any modeling. The sanity check only reads its goal rate, as the contract asks.

## REQUESTS
- **Manager:** `Team.md` and `Tasks.md` sit in the project root with escaped markdown (`\#`, `&#91;`). My prompt says `docs/TEAM.md`, `docs/TASKS.md`. Neither exists in `docs/`. There is no `docs/DECISIONS.md` either. I read the root files. Please move or rename, and clean the markdown.
- **Manager:** log decisions 1 and 2 above in DECISIONS.md.
- **Intern (I4):** download is already complete (6,560 files). Only needs a rerun to confirm, it will skip existing files. I5 can run `python src/check_shots.py` now.
- **Note:** running `inspect_one_game.py` re-fetched and overwrote `data/raw/2024020001.json` with the same game. No harm.
