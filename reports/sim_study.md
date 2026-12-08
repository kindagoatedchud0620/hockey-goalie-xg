# V6-C1: is the edge real? A simulation study (D65)

One script (`src/sim_study.py`), seed 42, 2,000 simulations per cell, bootstrap 500 resamples inside each simulation (the real tests use 2,000). Every cell reports its Monte Carlo error (the ± is one standard error).

**World.** True home-win probability per game = resampled 2025-26 walk-forward predictions of the frozen V5 recipe (mean 0.5648, sd 0.0906). Outcomes are drawn from the truth. Baseline = a constant equal to the true mean. A perfect model's true edge over this baseline is only **0.0170** in log loss. Scored with `game_eval.py`; D51.1 = log loss below baseline and the 95% bootstrap range of the gap above 0; D51.2 = slope in [0.8, 1.2].

## Q1. Power: how often does a model with a true edge pass D51?

Edges 0.005 and 0.01, three ways. (a) **Calibrated partial information (the main case, D66)**: signal = logit(truth) + N(0, sigma); the model is the logistic fit of the outcome on the signal, fitted once on a large independent simulated sample (400,000 games, own fixed seed); sigma is solved so the model's true edge hits the target. Its true slope is about 1. (b) **Edge + noise, overconfident**: truth plus logit noise with no recalibration. It has the right edge but is overconfident by construction (true slope shown), so its D51.2 and 'both' rates mostly show D51.2 working, not bad luck. (c) **Truth shrunk** toward the mean (factor s solved for the target): a quiet, efficient forecaster, underconfident (true slope far above 1), so its small edge is easy to detect (a best case). The true slope of every model is measured on one large simulated sample (400,000 games). A perfect model cannot reach 0.02 in this world, so for that row the world's logit spread is stretched by 1.090 until the truth's own edge is 0.02, and the model is its truth. Edge 0: truth plus independent noise (logit sd 0.381) whose expected log loss equals the baseline's: real per-game differences, no real edge.

| model | true slope | n | D51.1 | D51.2 | both |
|---|---|---|---|---|---|
| edge 0 (truth + noise) | 0.49 | 700 | 0.025 ± 0.004 | 0.019 ± 0.003 | 0.018 ± 0.003 |
| edge 0 (truth + noise) | 0.49 | 2000 | 0.028 ± 0.004 | 0.001 ± 0.000 | 0.001 ± 0.000 |
| edge 0 (truth + noise) | 0.49 | 2624 | 0.034 ± 0.004 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, + noise, overconfident (true slope 0.58) (sd 0.320) | 0.58 | 700 | 0.088 ± 0.006 | 0.082 ± 0.006 | 0.075 ± 0.006 |
| edge 0.005, + noise, overconfident (true slope 0.58) (sd 0.320) | 0.58 | 2000 | 0.163 ± 0.008 | 0.012 ± 0.002 | 0.012 ± 0.002 |
| edge 0.005, + noise, overconfident (true slope 0.58) (sd 0.320) | 0.58 | 2624 | 0.192 ± 0.009 | 0.003 ± 0.001 | 0.003 ± 0.001 |
| edge 0.01, + noise, overconfident (true slope 0.70) (sd 0.244) | 0.70 | 700 | 0.242 ± 0.010 | 0.295 ± 0.010 | 0.236 ± 0.010 |
| edge 0.01, + noise, overconfident (true slope 0.70) (sd 0.244) | 0.70 | 2000 | 0.522 ± 0.011 | 0.172 ± 0.008 | 0.172 ± 0.008 |
| edge 0.01, + noise, overconfident (true slope 0.70) (sd 0.244) | 0.70 | 2624 | 0.676 ± 0.010 | 0.139 ± 0.008 | 0.139 ± 0.008 |
| edge 0.005, truth shrunk (s=0.157), best case | 6.41 | 700 | 0.998 ± 0.001 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, truth shrunk (s=0.157), best case | 6.41 | 2000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, truth shrunk (s=0.157), best case | 6.41 | 2624 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 2.85 | 700 | 0.984 ± 0.003 | 0.001 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 2.85 | 2000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 2.85 | 2624 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.0170 (truth itself) | 1.01 | 700 | 0.694 ± 0.010 | 0.655 ± 0.011 | 0.515 ± 0.011 |
| edge 0.0170 (truth itself) | 1.01 | 2000 | 0.986 ± 0.003 | 0.892 ± 0.007 | 0.892 ± 0.007 |
| edge 0.0170 (truth itself) | 1.01 | 2624 | 0.996 ± 0.001 | 0.929 ± 0.006 | 0.929 ± 0.006 |
| edge 0.02 (world stretched, model = its truth) | 1.00 | 700 | 0.789 ± 0.009 | 0.720 ± 0.010 | 0.629 ± 0.011 |
| edge 0.02 (world stretched, model = its truth) | 1.00 | 2000 | 0.997 ± 0.001 | 0.922 ± 0.006 | 0.922 ± 0.006 |
| edge 0.02 (world stretched, model = its truth) | 1.00 | 2624 | 1.000 ± 0.000 | 0.953 ± 0.005 | 0.953 ± 0.005 |
| edge 0.005, calibrated partial information (sd 0.588) | 0.99 | 700 | 0.260 ± 0.010 | 0.407 ± 0.011 | 0.011 ± 0.002 |
| edge 0.005, calibrated partial information (sd 0.588) | 0.99 | 2000 | 0.613 ± 0.011 | 0.636 ± 0.011 | 0.442 ± 0.011 |
| edge 0.005, calibrated partial information (sd 0.588) | 0.99 | 2624 | 0.711 ± 0.010 | 0.698 ± 0.010 | 0.579 ± 0.011 |
| edge 0.01, calibrated partial information (sd 0.317) | 1.00 | 700 | 0.464 ± 0.011 | 0.527 ± 0.011 | 0.236 ± 0.009 |
| edge 0.01, calibrated partial information (sd 0.317) | 1.00 | 2000 | 0.883 ± 0.007 | 0.777 ± 0.009 | 0.766 ± 0.009 |
| edge 0.01, calibrated partial information (sd 0.317) | 1.00 | 2624 | 0.963 ± 0.004 | 0.854 ± 0.008 | 0.854 ± 0.008 |

## Q2. The slope check

| model | n | D51.2 pass rate | slope 2.5% | median | 97.5% |
|---|---|---|---|---|---|
| perfect model (true slope 1) | 700 | 0.646 ± 0.011 | 0.593 | 1.005 | 1.435 |
| perfect model (true slope 1) | 2000 | 0.880 ± 0.007 | 0.758 | 0.999 | 1.251 |
| perfect model (true slope 1) | 2624 | 0.926 ± 0.006 | 0.782 | 1.005 | 1.224 |
| overconfident (true slope 0.75) | 700 | 0.384 ± 0.011 | 0.452 | 0.755 | 1.062 |
| overconfident (true slope 0.75) | 2000 | 0.317 ± 0.010 | 0.571 | 0.753 | 0.936 |
| overconfident (true slope 0.75) | 2624 | 0.269 ± 0.010 | 0.592 | 0.750 | 0.906 |

## Q3. Too many tries

Candidates = truth plus independent logit noise of the same size (sd 0.381), so all have the same expected log loss and none is truly better. Table: the chosen candidate's measured log loss minus its true expected log loss on the same games (negative = it looks better than it is). V5 keep rule: when several fixes are kept, the best single one is used (the combination step is not simulated). Independent noise makes candidates less alike than the real V5 fixes (which are variants of one model), so this is the harsher case for V5.

| selection | n | mean | 5th percentile | chosen is not the first/plain |
|---|---|---|---|---|
| V4: 3 candidates, D52 rule | 1312 | -0.00389 ± 0.00016 | -0.01597 ± 0.00039 | 0.546 ± 0.011 |
| V4: 3 candidates, D52 rule | 2624 | -0.00279 ± 0.00011 | -0.01117 ± 0.00027 | 0.499 ± 0.011 |
| V5: plain + 4 fixes, keep rule | 1312 | -0.00613 ± 0.00015 | -0.01733 ± 0.00033 | 0.801 ± 0.009 |
| V5: plain + 4 fixes, keep rule | 2624 | -0.00433 ± 0.00011 | -0.01260 ± 0.00019 | 0.788 ± 0.009 |

Plots: `sim_power.png`, `sim_slope.png`, `sim_selection.png`.

Information only. No pass line or rule of V4 or V5 is changed because of these results (D65).
