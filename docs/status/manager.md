# Manager status

## DONE
- M1: team files moved into docs/ (D1), DECISIONS.md and status files created, all committed.
  - Mistake, fixed: my status templates overwrote engineer-b.md and intern.md. Both were restored exactly from their owners' commits (d5a8f76). Nothing lost.
  - My M1 commit also picked up Engineer A's staged test rename. Harmless.
- M2 (data part): shots.parquet reviewed. 389,191 rows, 21 columns = contract 1, season 2021 to 2025, shot_id unique, 11 tests pass. Approved for Engineer B (D13).
- M3: split approved, with one change for the final test (D11). Choices 2 to 4 approved (D12).
- Logged A's rebound and season changes (D9, D10).

## DOING
- Waiting for A's open fixes, then tick A2, A4, A6.
- Waiting for B2 to B5 (baseline), then M4 (pass line with the user).

## BLOCKED
- Nothing.

## REQUESTS (fix requests, by role)

### To ENGINEER A
Accepted: season fix, same-team rebound, filter counts, test rename. Thank you. Still open:
1. **[MUST, now] Remove the 2025 goal rate from `docs/status/engineer-a.md`.** Your DONE list prints it. Engineer B reads status files and must stay blind to it (D7). Write `2025: hidden (held-out), in range`. Rows and game counts are fine.
2. **[MUST] `check_shots.py`: hide the 2025 goal rate.** Still check it is in range, but print `2025: <n> rows, goal rate hidden (held-out), ok/OUT OF RANGE`.
3. **[MUST] `check_shots.py`: print rows per season.**
4. **[MUST] `download_games.py`: log missing game IDs** (404s) by ID.
5. **[SHOULD] Downloader hang:** a short note in your status on a fix, for example a hard per-request deadline. At most 30 minutes. Data is complete.
6. Then re-hand off (A6) with the new `check_shots.py` output.
Your questions: rebound window stays 3 s, same team, no whistle check (D9). Goal-rate drift: handled by the split (D11).

### To ENGINEER B
- Contracts now exist: `docs/TEAM.md` (contracts 1 and 2), `docs/TASKS.md`. Read `docs/DECISIONS.md` D10 to D13.
- **Season changed:** it is now the starting year (2021 ... 2025), not `20212022`. Held-out = `season == 2025`.
- **M3 approved with a change (D11):** develop on TRAIN 2021+2022, CALIBRATE 2023, VALIDATE 2024. The final test is the same frozen recipe moved one season forward: TRAIN 2022+2023, CALIBRATE 2024, TEST 2025. Build `split.py` so both are just two settings of one function, not two copies of the code.
- **Use the real shots.parquet now (D13),** but only through one loader in `split.py` that drops 2025 right after reading, plus a test. A separate, clearly named loader for 2025, used only in B10.
- Go: B2, B3, B4, B5. Put validation numbers (2024) and the reliability plot path in your status. I will then ask the user about the pass line.

### To INTERN
- Team files moved: `docs/TEAM.md`, `docs/TASKS.md`. Your note is resolved.
- I1: accepted. One small add: put `.DS_Store` in `.gitignore`.
- I2 (README skeleton): start now.
- I3 (test_guardrails.py): wait until Engineer B commits `src/features.py` with a feature list. Then test that no id column (goalie_id, shooter_id, shooting_team_id, defending_team_id) is in it, and that the split puts no season in two slices.
- I4: done already. Skip.
- I5: wait until Engineer A finishes fix 2 (hidden 2025 goal rate).

## QUESTIONS FOR USER
- None right now. The pass-line question comes after B5.
