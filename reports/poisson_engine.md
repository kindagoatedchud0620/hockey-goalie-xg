# Poisson engine, walk-forward (W3-B3, D90 3b). RESEARCH ONLY: information, no promotion.

Seasons scored: 2024-25 and 2025-26, each fitted on the season before (2624 games). Baselines are the prior season's rates (constant). `gap_vs_constant` = baseline log loss minus engine log loss (positive = better than the constant), with a 95% paired bootstrap range (2,000, seed 42). `slope` = calibration slope (1 = calibrated).

## Scorecard

| market | games | mean_predicted | actual_rate | log_loss | baseline_log_loss | brier | slope | gap_vs_constant | gap_low | gap_high |
|---|---|---|---|---|---|---|---|---|---|---|
| moneyline (engine) | 2624 | 0.5479 | 0.5423 | 0.6762 | 0.6909 | 0.2418 | 1.1043 | 0.0146 | 0.009 | 0.0202 |
| moneyline (V5) | 2624 | 0.5522 | 0.5423 | 0.6772 | 0.6909 | 0.2423 | 0.7947 | 0.0136 | 0.0059 | 0.0213 |
| goes to overtime | 2624 | 0.2054 | 0.2275 | 0.5386 | 0.5376 | 0.1765 | -0.729 | -0.001 | -0.002 | 0.0 |
| home wins OT/SO (given OT) | 597 | 0.5443 | 0.5126 | 0.6934 | 0.6944 | 0.2501 | 0.6154 | 0.0009 | -0.0077 | 0.0091 |
| home -1.5 | 2624 | 0.2886 | 0.3274 | 0.6269 | 0.6341 | 0.2176 | 1.0001 | 0.0072 | 0.0004 | 0.0141 |
| away -1.5 | 2624 | 0.2226 | 0.2652 | 0.5745 | 0.5789 | 0.1935 | 1.0469 | 0.0043 | -0.0019 | 0.0107 |
| total over 4.5 | 2624 | 0.7538 | 0.7614 | 0.5478 | 0.5514 | 0.1812 | 0.6554 | 0.0037 | -0.0012 | 0.0083 |
| total over 5.5 | 2624 | 0.5608 | 0.5553 | 0.6883 | 0.689 | 0.2476 | 0.4188 | 0.0007 | -0.0049 | 0.0063 |
| total over 6.5 | 2624 | 0.4383 | 0.4181 | 0.682 | 0.6815 | 0.2444 | 0.3992 | -0.0004 | -0.0061 | 0.0054 |
| total over 7.5 | 2624 | 0.2647 | 0.2481 | 0.5669 | 0.5603 | 0.189 | 0.0728 | -0.0066 | -0.0116 | -0.0018 |

## Moneyline: engine vs V5 (information only)

Engine minus V5 in log loss, paired bootstrap: gap (V5 minus engine) +0.00102, 95% range -0.00135 to +0.00332 (positive = engine better). The engine does not replace V5.

## Totals

Mean predicted total 6.172 vs actual 6.093. Variance of the actual total 5.36; a plain Poisson total has variance about 6.05. If the actual variance is larger, the engine's tails are too thin (see the over 4.5 and over 7.5 rows).

## Fitted parameters per season (fit on the season before)

| season | par_a_away | par_home_gap | par_b | par_fallback_home | par_fallback_away | par_tie_scale | par_ot_alpha | par_ot_gamma | par_ot_home_rate | par_ended_ot_share | par_fit_games | par_fit_ot_games |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | -0.3599 | 0.0712 | 1.3774 | 2.8102 | 2.8117 | 1.2764 | 0.1183 | 0.5224 | 0.5515 | 0.6985 | 1312 | 272 |
| 2025 | 0.1992 | 0.1057 | 0.811 | 2.7603 | 2.7677 | 1.2422 | -0.1113 | 1.1047 | 0.5387 | 0.7159 | 1312 | 271 |

## Limits

Independent Poisson goals (no overdispersion, no goal-pair dependence). Regulation goals include empty-net goals. No betting price is used or compared here; the comparison with the market's no-vig over probability waits for `live/market_totals.csv` (end of 2027-28, information only).
