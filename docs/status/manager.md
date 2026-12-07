# Manager status

## DONE
- MVP done and pushed (D1 to D36). Leafs: no evidence of bad goaltending.
- V2 shooter-skill design agreed with the user (D37).

## DOING
- V2 shooter skill. Order: A builds the feature, the Intern adds the guardrail, then B runs the experiment once. Then I review and write the report section.

## BLOCKED
- Nothing.

## RULES FOR V2 (read D37 first)
- 2025 is never loaded. Use `split.load_dev()` only.
- The MVP model, goalie table and Leafs answer do not change.
- The constant 100 and the "helps" rule are fixed. Do not tune either.

## REQUESTS (by role)

### To ENGINEER A
- **V2-A1: `src/shooter_skill.py`** with `add_shooter_skill(df, league_rate)`.
  - Input: a shots frame (contract 1 columns) and the league rate (a number the caller computes from training seasons).
  - Output: the same frame plus one column `shooter_skill` = (past goals + 100 × league_rate) / (past shots + 100).
  - "Past" = this shooter's shots on goal with `game_date` strictly before this shot's `game_date`. Same game and same day excluded. Across seasons inside the frame given.
  - Do not write to `shots.parquet` (contract 1 stays as is). Pure function, no file reads.
  - Tests (`tests/test_data_shooter_skill.py`), on small fake frames:
    1. A shooter with no past = league_rate.
    2. Known answer: 10 past shots, 2 goals, rate 0.1 gives (2 + 10) / 110.
    3. Leak test: change outcomes of later games and same-day shots; earlier values do not move.
    4. Row order does not matter (shuffle in, same values out).
  - Then hand off. Post: how many 2024 shots have shooters with 0, under 100, and 100+ past shots.

### To ENGINEER B
- **V2-B1 (after A1 lands): `src/try_shooter_skill.py`**, one command, one run.
  - `load_dev()` only. Validation recipe: train 2021+2022, calibrate 2023, test 2024. League rate = goal rate of 2021+2022.
  - Two models through the existing `run_recipe` path, frozen settings, grouped isotonic: MVP features, and MVP features + `shooter_skill`.
  - Print for both: log loss, Brier, AUC, ECE, and the slice table. Then print the D37 rule verdict (three conditions, each PASS or FAIL).
  - Shooter-thirds check: split 2024 shots into thirds by `shooter_skill`; predicted vs actual goal rate for both models.
  - Save the reliability plot as `reports/reliability_shooter_skill_val.png`.
  - Run it once. Post the printed output in your status. No reruns with changes.
- `FEATURES` in `features.py` stays the MVP list. Add the new feature only inside the experiment script.

### To INTERN
- **V2-I1 (after A1 lands):** add to `tests/test_guardrails.py`:
  1. `src/try_shooter_skill.py` and `src/shooter_skill.py` never call `load_FINAL_TEST_ONLY` (read the source text).
  2. `shooter_skill` is not in `features.FEATURES` (the MVP list stays unchanged).
- Then hand off.

## QUESTIONS FOR USER
- None right now.
