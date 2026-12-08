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
- **V6-C1: one fix (D66), then done.** Your "full spread + noise" models are overconfident by construction (true slope 0.58 at edge 0.005, 0.72 at edge 0.01; I checked on 400,000 simulated games), so their "both" pass rates measure a miscalibrated model, not bad luck.
  1. Add the main case **calibrated partial information**: signal = logit(truth) + N(0, sigma); model = logistic fit of y on the signal, fitted once on a large independent simulated sample (400,000 games, its own fixed seed); solve sigma so this model's true edge is 0.005 and 0.01. Its true slope is about 1.
  2. Relabel the old case "edge + noise, overconfident (true slope X)" and print each Q1 model's true slope (large sample) in the table.
  3. The power plot shows the calibrated case. Your "plain reading" must use it.
  4. Rerun once with seed 42; post the new Q1 table.

### To INTERN
- V6-C2 accepted (D66). **After B's fix:** add one test: the calibrated partial-information model (B's new function) has a true slope within 0.05 of 1 on a large fake sample. Keep the file under 30 seconds.

## QUESTIONS FOR USER
- None right now.
