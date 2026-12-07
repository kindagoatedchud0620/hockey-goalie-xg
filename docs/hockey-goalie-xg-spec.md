# Hockey Goalie xG Project: Specification

## 1. Goal
Build a shot model whose probabilities are honest (calibration is the pass/fail test), then use it to evaluate every NHL goalie on one scale and answer: **is Toronto's goaltending bad, or unlucky?**

### Priorities (in order)
1. Accuracy, defined as **calibration** (when the model says 8%, about 8% of those shots go in)
2. Portfolio and resume piece
3. Answer the personal question about Maple Leafs goaltending

## 2. Scope

### Data
- **Source:** raw NHL public API play-by-play, last **5 seasons**
- **Training shots:** shots on goal only
- **Excluded:** empty-net shots, shootouts, penalty shots
- **Benchmark only:** MoneyPuck, converted to a shots-on-goal footing. It is never used as training input, to avoid leakage.

### Features (baseline)
- Distance and angle to net
- Shot type
- Rebound flag
- Time since previous event
- Strength state (5v5, power play, etc.)
- Score situation

### Deliberately excluded
- **Goalie identity:** never a feature, because the model would absorb goalie skill and leave nothing for the evaluator to measure
- **Shooter identity:** excluded from the baseline, tested later as an experiment
- Player tracking data (not publicly available)

### Split
- Most recent full season is **held out** and used once, at the end
- Earlier seasons are split **by time** (no random shuffling across seasons) into model training and calibration fitting

## 3. Modeling

### Model ladder (all scored identically)
1. Logistic regression (baseline)
2. Gradient boosting (LightGBM or XGBoost), the main model
3. Boosting plus recalibration (isotonic or Platt), the final model, with the calibration step fitted on a separate time slice

### Calibration test (pass/fail)
- Reliability plot on the held-out season
- Slice checks by shot type, distance band, rebound vs non-rebound, and strength state
- Reported metrics: expected calibration error, log loss, Brier score, and AUC as the secondary number
- **Pass line:** to be set after the baseline's results are seen, and written into this spec **before** the held-out season is evaluated

### Experiments (after the core works)
- **Shooter skill feature:** built only from each shooter's past shots (no future leakage). Report whether it improves calibration.
- **MoneyPuck comparison:** a bonus, not a requirement

## 4. Goalie evaluator
- **Metric:** goals saved above expected (GSAx) per goalie-season = expected goals against minus actual goals against
- **Uncertainty:** empirical Bayes shrinkage toward the league average, with an uncertainty range for each goalie. Goalies with few shots are pulled harder toward average.
- **Ranking:** all NHL goalies on one scale, with a minimum-shots cutoff set after inspecting the shot-count distribution
- **Leafs question:** for each Leafs goalie over seasons 2023-24 to 2025-26 (the seasons with honest step-forward predictions, see docs/DECISIONS.md D23), report league position and whether the range is clearly below average or overlaps it
- **Later, if time allows:** hierarchical model (PyMC or Stan) to check whether rankings change

## 5. Deliverable
- GitHub repository with a reproducible pipeline: download, clean, build features, train, calibrate, evaluate
- README plus a short written report with calibration plots and Leafs findings

## 6. Timeline (about one month, flexible)
| Week | Work |
|------|------|
| 1 | Data pipeline and features |
| 2 | Logistic baseline, boosting, calibration, slice checks |
| 3 | Goalie evaluator, league ranking, Leafs results |
| 4 | Shooter-skill experiment, MoneyPuck comparison, README and report |

## 7. Later (out of scope for now)
- Goalie-vs-defense split: how much of a team's goals against came from goalie saves vs the quality of shots allowed
- Blender 3D simulation driven by the model's numbers. A render is pre-made, so a live interactive version would need a web export. Decide after the results exist.
- Interactive web page

## 8. Guardrails
- No goalie identity in the model
- Time-based splits only
- Held-out season touched once
- Pass line fixed before the final test
