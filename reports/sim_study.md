# V6-C1: is the edge real? A simulation study (D65)

One script (`src/sim_study.py`), seed 42, 2,000 simulations per cell, bootstrap 500 resamples inside each simulation (the real tests use 2,000). Every cell reports its Monte Carlo error (the ± is one standard error).

**World.** True home-win probability per game = resampled 2025-26 walk-forward predictions of the frozen V5 recipe (mean 0.5648, sd 0.0906). Outcomes are drawn from the truth. Baseline = a constant equal to the true mean. A perfect model's true edge over this baseline is only **0.0170** in log loss. Scored with `game_eval.py`; D51.1 = log loss below baseline and the 95% bootstrap range of the gap above 0; D51.2 = slope in [0.8, 1.2].

## Q1. Power: how often does a model with a true edge pass D51?

Edges 0.005 and 0.01, two ways. (a) **Full spread + noise**: the truth plus independent logit noise, sized so the true edge hits the target; the model keeps a realistic spread but part of it is noise (my main case). (b) **Truth shrunk**: the truth scaled toward the mean on the logit scale (factor s solved for the target); a quiet, efficient forecaster, so its small edge is easy to detect (a best case). A perfect model cannot reach 0.02 in this world, so for that row the world's logit spread is stretched by 1.090 until the truth's own edge is 0.02, and the model is its truth. Edge 0: truth plus independent noise (logit sd 0.381) whose expected log loss equals the baseline's: real per-game differences, no real edge.

| model | n | D51.1 | D51.2 | both |
|---|---|---|---|---|
| edge 0 (truth + noise) | 700 | 0.025 ± 0.004 | 0.019 ± 0.003 | 0.018 ± 0.003 |
| edge 0 (truth + noise) | 2000 | 0.028 ± 0.004 | 0.001 ± 0.000 | 0.001 ± 0.000 |
| edge 0 (truth + noise) | 2624 | 0.034 ± 0.004 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, full spread + noise (sd 0.320) | 700 | 0.088 ± 0.006 | 0.082 ± 0.006 | 0.075 ± 0.006 |
| edge 0.005, full spread + noise (sd 0.320) | 2000 | 0.163 ± 0.008 | 0.012 ± 0.002 | 0.012 ± 0.002 |
| edge 0.005, full spread + noise (sd 0.320) | 2624 | 0.192 ± 0.009 | 0.003 ± 0.001 | 0.003 ± 0.001 |
| edge 0.01, full spread + noise (sd 0.244) | 700 | 0.242 ± 0.010 | 0.295 ± 0.010 | 0.236 ± 0.010 |
| edge 0.01, full spread + noise (sd 0.244) | 2000 | 0.522 ± 0.011 | 0.172 ± 0.008 | 0.172 ± 0.008 |
| edge 0.01, full spread + noise (sd 0.244) | 2624 | 0.676 ± 0.010 | 0.139 ± 0.008 | 0.139 ± 0.008 |
| edge 0.005, truth shrunk (s=0.157), best case | 700 | 0.998 ± 0.001 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, truth shrunk (s=0.157), best case | 2000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.005, truth shrunk (s=0.157), best case | 2624 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 700 | 0.984 ± 0.003 | 0.001 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 2000 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.01, truth shrunk (s=0.352), best case | 2624 | 1.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 |
| edge 0.0170 (truth itself) | 700 | 0.694 ± 0.010 | 0.655 ± 0.011 | 0.515 ± 0.011 |
| edge 0.0170 (truth itself) | 2000 | 0.986 ± 0.003 | 0.892 ± 0.007 | 0.892 ± 0.007 |
| edge 0.0170 (truth itself) | 2624 | 0.996 ± 0.001 | 0.929 ± 0.006 | 0.929 ± 0.006 |
| edge 0.02 (world stretched, model = its truth) | 700 | 0.789 ± 0.009 | 0.720 ± 0.010 | 0.629 ± 0.011 |
| edge 0.02 (world stretched, model = its truth) | 2000 | 0.997 ± 0.001 | 0.922 ± 0.006 | 0.922 ± 0.006 |
| edge 0.02 (world stretched, model = its truth) | 2624 | 1.000 ± 0.000 | 0.953 ± 0.005 | 0.953 ± 0.005 |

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
