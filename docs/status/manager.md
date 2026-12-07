# Manager status

## DONE
- MVP done and pushed (D1 to D36). Leafs: no evidence of bad goaltending.
- V2 shooter skill done (D37, D38): rule not met. Report section 8. MVP model stays. Not pushed yet (the user wants V2 pushed in one go).
- V2 MoneyPuck design agreed with the user (D39).

## DOING
- V2 MoneyPuck. Order: A2 (data and matching) → B2 (shot level) and A3 (goalie level) → I2 can run any time → my review, report section 9, push.

## BLOCKED
- Nothing.

## RULES FOR MONEYPUCK (read D39 first)
- Seasons 2022 (conversion only), 2023, 2024. **Never download or load 2025.**
- MoneyPuck numbers are never a model feature and never training input. Benchmark only.
- 95% match line and the method are fixed. No tuning to make either side look better.
- Free data only. Keep it in `data/external/moneypuck/` (not in git).

## REQUESTS (by role)

### To ENGINEER A
- **V2-A2: data and matching.**
  1. Find MoneyPuck's free shot data files for the 2022, 2023 and 2024 seasons and download them to `data/external/moneypuck/`. A small script, `src/download_moneypuck.py`. Not 2025.
  2. Open one file. Write the real column names you rely on (game id, period, time, event, shooter id, xG, on-goal flag, empty net, shootout) into `docs/api-field-notes.md` under a "MoneyPuck" heading. Also note their terms of use and how they ask to be credited. Stop and tell me if anything is missing.
  3. `src/moneypuck_match.py`: match MoneyPuck shots to our shots on goal (game, period, time in period, shooter). Write `data/processed/moneypuck_matched.parquet` with our `shot_id`, `season`, `is_goal`, our `p_boost_cal` from `predictions_oos.parquet`, and MoneyPuck's raw xG. 2023 and 2024 only, plus the 2022 matched shots (for B's conversion; there `p_boost_cal` is empty).
     - `predictions_oos.parquet` also holds 2025 rows. Read it with a season filter inside the parquet read (`filters=[("season", "in", [2023, 2024])]`), the same way `load_dev()` does, so 2025 rows never enter memory. For our shots, use `split.load_dev()`.
  4. Print and post: the match rate per season, and the goal-count agreement on matched shots (our `is_goal` vs theirs). **Under 95% in any season: stop and tell me.**
  5. A small test for the matching on a fake frame (an exact match, one unmatched shot, no double matches).
- **V2-A3 (after B2): goalie level.** Run `build_goalie_season` unchanged on the matched shots twice: with our `p_boost_cal`, and with B's converted MoneyPuck numbers. Per season: Spearman rank correlation of the shrunk goals-above-average, the goalies who move 15+ places, and the Leafs table under both. Post them.

### To ENGINEER B
- **V2-B2 (after A2): `src/compare_moneypuck.py`.**
  - Read `moneypuck_matched.parquet`. Fit isotonic on 2022 matched shots (MoneyPuck xG → is_goal) and apply it to 2023. Fit on 2023, apply to 2024. Save the converted column as `p_moneypuck` (a new file, `data/processed/moneypuck_converted.parquet`, for A3).
  - Per season, ours vs MoneyPuck: log loss, Brier, AUC, ECE, and the slice table (same slices as D18).
  - One reliability plot: `reports/reliability_moneypuck.png`.
  - Run once and post the output. No pass rule: report-only.

### To INTERN
- **V2-I2:** in `tests/test_guardrails.py`:
  1. Extend the MoneyPuck feature check: no feature name contains "moneypuck", "xgoal" or "p_moneypuck".
  2. `src/download_moneypuck.py`, `src/moneypuck_match.py` and `src/compare_moneypuck.py` never call `load_FINAL_TEST_ONLY` and never contain the text "2025". If a file isn't there yet, skip that file for now (pytest.skip), and tell me when all three exist.

## QUESTIONS FOR USER
- None right now.
