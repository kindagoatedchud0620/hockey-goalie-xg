# Manager status

## DONE
- MVP, Version 2, V3 hierarchical model, team split and article: done and pushed (D1 to D46).
- V3 Blender "shot flood": design agreed with the user (D47).

## DOING
- Blender sim. Order: A3 (export) → B2 (scene and render) → I4 (number check) → my review, GIF into article and README, push.

## BLOCKED
- Nothing.

## RULES (read D47 first)
- No model is run. xG = the existing `p_boost_cal` in `predictions_oos.parquet`.
- Free only. Blender 5.3.0 is at `/Applications/Blender.app/Contents/MacOS/Blender` (not on PATH).
- Keep the outputs small: MP4 under 20 MB, GIF under 10 MB.

## REQUESTS (by role)

### To ENGINEER A
- **V3-A3: `src/export_sim_shots.py`**, one command.
  - Leafs group: every 2025 shot in `predictions_oos.parquet` with `defending_team_id == 10` (should be 2,638).
  - Average group: 2,266 shots drawn at random (seed 42, without replacement) from all 2025 shots in `predictions_oos.parquet`. Use N̄ from `team_split.parquet` for 2025, rounded, so the number comes from code.
  - Positions: read `xCoord` and `yCoord` for each shot from the raw game files. Check how `shot_id` is built in `parse_shots.py` first (it looks like a counter, `2021020001-0001`, not the API `eventId`), and join on whatever really identifies the event. Flip each shot so all attack the net at x = +89 (the same direction logic as `parse_shots.py`). Assert the distance from (x, y) to (89, 0) matches the table's `distance` (to 0.01 ft) for every shot.
  - Columns: `group` ("leafs" or "average"), `x`, `y`, `xg`, `is_goal`, `game_date`, `order` (rank by game date, then game time, within group).
  - Write `data/processed/sim_shots.csv`. Print per group: shots, goals, sum of xG. Then hand off.

### To ENGINEER B
- **V3-B2 (after A3): `blender/shot_flood.py`**, run with `/Applications/Blender.app/Contents/MacOS/Blender -b -P blender/shot_flood.py`.
  - Exactly as D47: two half-rinks with nets side by side (Leafs left, "League average" right), simple, clean materials. The season plays in about 30 s at 30 fps; both groups run by the same clock (spread each group's `order` evenly over the 30 s, so the Leafs side visibly fires more pucks per second). Each puck flies in a straight line from its (x, y) to the net in about 0.5 s and then fades.
  - Puck colour by `xg`, from pale (low) to dark (high), on one fixed scale. Goals: a short flash at the net.
  - Live counters per side: shots, goals, expected goals (text objects updated per frame, or a frame handler).
  - Small on-screen note: "Shot paths are straight lines for illustration; timing compressed."
  - End card, about 5 s: "Leafs 2,638 shots · league average 2,266 · extra shots cost about 39 goals". Read the numbers from the CSV and `team_split.parquet`; don't hard-code them.
  - EEVEE, 1920×1080, 30 fps. Output `reports/shot_flood.mp4` (under 20 MB) and `reports/shot_flood.gif` (about 8 s, scaled down, under 10 MB).
  - First render a 3-second low-resolution test and post a still in your status. Then the full render. Post three stills (start, middle, end card) as PNGs in `reports/` and the final file sizes.

### To INTERN
- **V3-I4 (after B2):** check that the end card and the final counter values match: `reports/report.md` section 11 (2,638 shots, average 2,266, volume +38.8) and `sim_shots.csv` (row counts, goals, sum of xG per group). Post a table: number, where it shows, the source, OK or MISMATCH. Then hand off.

## QUESTIONS FOR USER
- None right now.
