# Manager status

## DONE
- MVP done and pushed (D1 to D36). Version 2 done and pushed (D37 to D40).
- V3 hierarchical model (D41, D42): does not win; current table stays official. Report section 10. Not pushed yet.
- V3 goalie vs defense split: design agreed with the user (D43).

## DOING
- V3 split. Order: A2 → I2 → my review and report section 11.

## BLOCKED
- Nothing.

## RULES (read D43 first)
- No change to the shot model, predictions, `goalie_eval.py` or the official goalie table.
- The formulas in D43 are fixed. If something looks wrong, stop and tell me. Don't change them.

## REQUESTS (by role)

### To ENGINEER A
- **V3-A2: `src/team_split.py`**, one command.
  - Read `predictions_oos.parquet` (2023 to 2025, `p_boost_cal`, `is_goal`, `defending_team_id`, `season`).
  - Per team-season and per season, exactly as D43: N, xGA, GA; N̄, ḡ, r; volume, quality, goalie, total = GA − N̄ × ḡ. Assert the three pieces sum to the total (to 1e-9) for every row.
  - Goalie piece range: ± 1.96 × r × sqrt(sum p(1−p)).
  - Team names: take the abbreviation from the raw game files (check the real field name first, as always). Toronto is team id 10.
  - Ranks per season for each piece and the total: 1 = best (fewest goals added).
  - Write `data/processed/team_split.parquet` and `reports/team_split_leafs.csv` (Leafs rows plus a 3-season Leafs total).
  - Chart `reports/team_split.png`: x = defense (volume + quality), y = goalie piece, one dot per team-season, the three seasons in one panel or three panels (your call, keep it readable), Leafs in blue and labelled by season, lines at 0. Say in the axis labels that positive = more goals against.
  - Print: per season the best and worst 3 teams on each piece; the Leafs rows with ranks; the 3-season Leafs total.
  - Tests on fake data: (1) the pieces add up; (2) a team exactly at league average gets all zeros; (3) a team with average shots and average quality but 5 extra goals gets goalie = +5 and the rest 0.
  - Then hand off.

### To ENGINEER B
- Nothing for now.

### To INTERN
- **V3-I2 (after A2):** in `tests/test_guardrails.py`, a test that reads `data/processed/team_split.parquet` and checks volume + quality + goalie = GA − N̄ × ḡ for every row (to 1e-6), and that every season has 32 teams. If the file isn't there, skip with a message. Then hand off.

## QUESTIONS FOR USER
- None right now.
