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
