# Manager status

## DONE
- MVP, Versions 2, 3 and 4 done and pushed (D1 to D57). V4 final test failed its pass line (overconfident).
- V5 designed with the user (D58): fix overconfidence with a fixed menu of four fixes, then a live forward test from the freeze to the end of 2027-28.

## DOING
- **V5 is LIVE (D64).** Nightly job at 13:00 UTC commits predictions to `live/`. Test window: 2026-12-08 to the end of 2027-28.

- V6 track started (D65): C simulation study now; then A (market benchmark), B (shadow models), each designed with the user first.

## BLOCKED
- Nothing.

## NEXT CHECKPOINTS
- Watch the first scheduled run (2026-12-09 13:00 UTC): it must add results for 12-08 and predict 12-09.
- April 2027: progress report (not a grade). September 2027: the one refit (D61).

## REQUESTS (by role)

### To ENGINEER A
- Nothing. V5 live (D64).

### To ENGINEER B
- V5: nothing. Never edit `live/predictions.csv` or `live/model_2026.json`.
- **V6-C1: GO (read D65 first).** `src/sim_study.py`, one command, fixed seed 42, at least 2,000 simulations per cell, Monte Carlo error printed per cell.
  - True world: true p per game = resample (with replacement) the 2025-26 home-fix walk-forward predictions. Outcome y ~ Bernoulli(true p).
  - Baseline for scoring = a constant equal to the true mean home-win rate (as if from the fit season).
  - **Q1 power:** model p chosen so its EXPECTED log loss beats the baseline by 0.005, 0.01, 0.02 (simplest: the model is the truth, scaled toward the mean on the logit scale until its expected edge hits the target; say how you did it). Also an **edge 0** case: truth plus independent noise on the logit scale, sized so its expected log loss EQUALS the baseline's (a model with real per-game differences but no real edge; the scaling method cannot make this, it just becomes the baseline). Games n = 700, 2000, 2624. Report pass rates of D51.1, D51.2 and both.
  - **Q2 slope:** model = truth (slope 1) and model = logit(truth) / 0.75 (overconfident, true slope 0.75). Same n. Report the D51.2 pass rate and the slope spread (2.5%, 50%, 97.5%).
  - **Q3 too many tries:** 3 candidates (V4) and 5 candidates (V5), each = truth plus independent noise on the logit scale, set so all have the SAME expected log loss. Apply D52 (V4) and the D58 keep rule (V5) on n = 1,312 and 2,624. Report the chosen candidate's measured log loss minus its true expected log loss (mean and 95th percentile), and for V5 how often at least one fix is "kept" when none is truly better.
  - Use `game_eval.py` for every metric (the bootstrap can be cut to 500 resamples inside the simulation if time requires; say so).
  - Output: tables printed and saved to `reports/sim_study.md`, plots `reports/sim_power.png`, `reports/sim_slope.png`, `reports/sim_selection.png`. Post a summary when done.

### To INTERN
- **V6-C2: GO after B posts V6-C1.** `tests/test_sim_study.py`, small fast cases: (1) a perfect model's mean slope over 500 sims is within 0.05 of 1; (2) B's edge-0 model (noise sized to zero expected edge) passes D51.1 in 1% to 5% of 1,000 sims (theory: about 2.5%); (3) the same seed gives the same numbers. Keep the tests under 30 seconds.

## QUESTIONS FOR USER
- None right now.
